import asyncio
import re
from contextvars import ContextVar
from urllib.parse import urlencode

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiohttp import (
    web,
    BasicAuth,
    FormData
)

import admin_web as v
import admin_apis as ext

from admin_products import (
    api,
    ADMIN_ID,
    valid_price
)

from admin_users import (
    count_rows,
    now_utc,
    format_date
)

from admin_settings import config, save
from admin_currencies import validate_rate


# CONFIGURACIÓN GENERAL

issue = v.issue
e = v.esc

P = "products"
C = "categories"
U = "profiles"
F = "currencies"
A = "api_integrations"
T = "test_orders"
S = "shop"

pages = {
    "home": "Resumen",
    P: "Productos",
    C: "Categorías",
    U: "Usuarios",
    T: "Pedidos de",
    F: "Monedas",
    A: "Integraciones",
    S: "Tienda y soporte"
}

PAGE = "lab_requests"

pages[PAGE] = "💰 Solicitudes de saldo"

v.pages = pages


# DISEÑO V10

v.CSS += """
.catalog-search{
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(min(100%,165px),1fr));
    align-items:end;
    gap:12px;
}

.catalog-search label,
.catalog-search input,
.catalog-search select{
    min-width:0;
    width:100%;
    margin:0;
    box-sizing:border-box;
}

.catalog-search a{
    align-self:center;
    text-align:center;
}

@media(max-width:580px){
    .catalog-search{
        grid-template-columns:1fr 1fr;
    }

    .catalog-search label:first-of-type{
        grid-column:1/-1;
    }
}
body{
    background:
    radial-gradient(
        ellipse at 85% 0,
        #10314a,
        transparent 52%
    ),
    #080e19;

    color:#f1f7ff;
}

main{
    max-width:1420px;
    padding:28px 4%;
}

header{
    border-bottom:1px solid #203047;
    padding-bottom:20px;
}

header b{
    font-size:19px;
    letter-spacing:3px;
}

.layout{
    grid-template-columns:220px minmax(0,1fr);
    gap:32px;
}

nav{
    position:sticky;
    top:18px;
    padding:14px;
    display:block;
}

nav a{
    display:flex;
    gap:14px;
    align-items:center;
    padding:14px 10px;
}

nav i{
    font-style:normal;
    color:#6c90b5;
    font-size:12px;
}

nav a.active{
    box-shadow:inset 3px 0 #50d6ff;
    background:#14354e;
}

.cards{
    grid-template-columns:repeat(4,1fr);
}

.cards article{
    background:linear-gradient(
        135deg,
        #162b43,
        #0c1729
    );

    color:#bad0e7;
}

article,nav,.row{
    background:#101b2b;
    border-color:#213149;
}

article{
    margin:10px 0;
}

strong{
    font-size:32px;
    color:#effaff;
}

a{
    color:#69daff;
    text-decoration:none;
}

h1{
    font-size:clamp(24px,3vw,35px);
    letter-spacing:-1px;
    margin:6px 0 18px;
}

h2{
    margin:12px 0;
}

summary{
    margin:0;
    font-weight:600;
}

details{
    margin:0;
}

details[open] summary{
    margin-bottom:16px;
}

summary small{
    font-weight:400;
    color:#a4b9d2;
}

select{
    width:100%;
    padding:12px;
    background:#091220;
    color:white;
    border:1px solid #354861;
    border-radius:9px;
    margin:6px 0 15px;
}

button{
    color:#89deff;
}

button.danger{
    color:#ff9eaf;
    background:#3a1c2b;
}

label{
    display:block;
    color:#c2d1e5;
    font-size:14px;
}

article,summary{
    overflow-wrap:anywhere;
}

form+form{
    margin-top:14px;
}

.bars{
    display:flex;
    align-items:end;
    gap:8px;
    margin-top:20px;
}

.bars div{
    flex:1;
    text-align:center;
    font-size:12px;
    color:#96abc5;
}

.bars span{
    display:block;
    margin:6px auto;
    width:65%;
    background:linear-gradient(
        #5be6ff,
        #1672db
    );
    border-radius:5px;
}

#drawer{
    display:none;
}

#drawer:checked~.layout nav{
    display:none;
}

#drawer:checked~.layout{
    grid-template-columns:1fr;
}

.toggle{
    display:inline-block;
    cursor:pointer;
    color:#60dbff;
    font-size:22px;
}

@media(max-width:950px){

    .cards{
        grid-template-columns:repeat(2,1fr);
    }

}

@media(max-width:740px){

    main{
        padding:18px 14px;
    }

    header b{
        font-size:15px;
    }

    nav{
        display:none;
        position:static;
        margin-bottom:20px;
        padding:8px;
    }

    #drawer:checked~.layout nav{
        display:grid;
        grid-template-columns:1fr 1fr;
    }

    nav a{
        gap:6px;
        font-size:13px;
    }

    .cards article{
        margin:0;
        padding:14px;
        font-size:13px;
    }

    .cards{
        margin-bottom:18px;
    }

    input,textarea,select{
        font-size:16px;
    }

    button{
        min-height:44px;
    }

}
"""


# GENERADOR DE CAMPOS

def field(
    name,
    label,
    value="",
    limit=100,
    multi=False
):
    attrs = (
        f'name="{name}" '
        f'maxlength="{limit}"'
    )

    val = e(
        value if value is not None else ""
    )

    if multi:
        element = (
            f'<textarea {attrs} rows="3">'
            f'{val}</textarea>'
        )

    else:
        element = (
            f'<input {attrs} value="{val}">'
        )

    return (
        f"<label>{label}"
        f"{element}</label>"
    )


# GENERADOR DE FORMULARIOS

def form(
    p,
    key,
    body,
    title="Guardar cambios",
    op="save",
    upload=False
):
    enc = (
        'enctype="multipart/form-data"'
        if upload
        else ""
    )

    style = (
        "danger"
        if op == "delete"
        else "primary"
    )

    return f"""
    <form method="post"
          action="/admin/change"
          {enc}>

        <input type="hidden"
               name="p"
               value="{p}">

        <input type="hidden"
               name="key"
               value="{e(key)}">

        {body}

        <button class="{style}"
                name="op"
                value="{op}">

            {title}

        </button>

    </form>
    """


# SELECTORES

def choose(name, label, values, current):
    options = ""

    for key, value in values:

        selected = (
            "selected"
            if str(key) == str(current)
            else ""
        )

        options += (
            f'<option value="{e(key)}" '
            f'{selected}>'
            f'{e(value)}</option>'
        )

    return (
        f'<label>{label}'
        f'<select name="{name}">'
        f'{options}</select></label>'
    )


# TARJETAS DESPLEGABLES

def box(title, detail, body):
    return (
        '<article>'
        '<details>'
        f'<summary>{e(title)}'
        f'<small>{e(detail)}</small>'
        '</summary>'
        f'{body}'
        '</details>'
        '</article>'
    )


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


# DASHBOARD

async def summary(s):

    counts = await asyncio.gather(
        *(
            count_rows(s, k)
            for k in (U, P, C, T)
        )
    )

    body = '<div class="cards">'

    for k, n in zip(
        (U, P, C, T),
        counts
    ):
        body += (
            '<article>'
            f'{pages[k]}'
            f'<strong>{n}</strong>'
            '</article>'
        )

    body += '</div>'

    today = datetime.now(
        ZoneInfo("America/Costa_Rica")
    ).date()

    days = [
        today - timedelta(days=i)
        for i in range(6, -1, -1)
    ]


    # ESTADÍSTICAS DIARIAS

    async def daily(d):
        end = d + timedelta(days=1)

        return await count_rows(
            s,
            T,
            **{
                "and": (
                    f"(created_at.gte.{d}T00:00:00-06:00,"
                    f"created_at.lt.{end}T00:00:00-06:00)"
                )
            }
        )

    nums = await asyncio.gather(
        *(daily(d) for d in days)
    )

    peak = max(1, max(nums))

    body += """
    <article>

        <small>
            ÚLTIMOS 7 DÍAS · COSTA RICA
        </small>

        <h2>Pedidos de prueba</h2>

        <div class="bars">
    """

    for d, n in zip(days, nums):

        height = max(
            2,
            112 * n // peak
        )

        body += (
            f'<div>{n}'
            f'<span style="height:{height}px">'
            '</span>'
            f'{d:%d/%m}</div>'
        )

    body += "</div></article>"

    rows = await api(
        s,
        T,
        select=v.FIELDS[T],
        order="id.desc",
        limit="5"
    )

    body += "<h2>Últimos pedidos</h2>"

    body += (
        "".join(
            v.item(T, r)
            for r in rows
        )
        or "<p>Aún no hay pedidos.</p>"
    )

    return body


# CONFIGURACIÓN DE LA TIENDA

texts = {
    "welcome": "Bienvenida",
    "about": "Sobre nosotros",
    "terms": "Términos",
    "support": "Mensaje de soporte",
    "schedule": "Horario",
    "maintenance": "Aviso de mantenimiento"
}


async def store(s):

    c = await config(s)

    body = field(
        "store_name",
        "Nombre de la tienda",
        c["store_name"],
        45
    )

    body += field(
        "whatsapp",
        "WhatsApp con código de país",
        c["whatsapp"],
        20
    )

    body += field(
        "telegram_support",
        "Telegram",
        c["telegram_support"],
        33
    )

    body += choose(
        "maintenance",
        "Modo mantenimiento",
        [
            ("0", "🟢 Apagado"),
            ("1", "🔴 Activo")
        ],
        int(c["maintenance"])
    )

    for lang, label in [
        ("es", "🇪🇸 Español"),
        ("en", "🇺🇸 English"),
        ("pt", "🇧🇷 Português")
    ]:

        body += (
            f"<details>"
            f"<summary>{label}</summary>"
        )

        for k, title in texts.items():

            key = k + "_" + lang

            body += field(
                key,
                title,
                c.get(key),
                120 if k == "support" else 1500,
                True
            )

        body += "</details><br>"

    methods = c.get("demo_methods") or []

    fields = field(
        "demo_note",
        "Aviso personalizado",
        c.get("demo_note"),
        240,
        True
    )

    for i in range(2):

        m = methods[i] if i < len(methods) else {}
        k = f"demo{i}_"

        fields += f"<h3>Método {i + 1}</h3>"

        fields += field(
            k+"name",
            "Nombre",
            m.get("name"),
            30
        )

        fields += field(
            k+"logo",
            "Logo de Cloudinary (opcional)",
            m.get("logo"),
            400
        )

        fields += field(
            k+"ref",
            "Referencia",
            m.get("ref"),
            40
        )

        fields += field(
            k+"info",
            "Instrucciones para recargar",
            m.get("info"),
            600,
            True
        )

        fields += choose(
            k+"on",
            "Estado",
            [
                ("1", "Activo"),
                ("0", "Inactivo")
            ],
            int(m.get("on", False))
        )

        fields += choose(
            k+"pos",
            "Posición",
            [
                (1, "Primero"),
                (2, "Segundo")
            ],
            m.get("pos", i+1)
        )

    lab = (
        '<article>'
        '<a href="?p=lab_requests">'
        '💰 Solicitudes de saldo · Saldo'
        '</a>'
        '</article>'
    )
    demo = box(
        "Solicitar saldo",
        "Dos métodos ",
        form(
            S,
            1,
            fields,
            "Guardar métodos",
            "demo"
        )
    )

    return (
        lab + demo + "<article>"
        + form(S, 1, body)
        + "</article>"
    )


# EDITOR DE PRODUCTOS Y MONEDAS

def editor(p, r, cats, coins):

    key = r.get(
        "code" if p == F else "id",
        ""
    )

    if p == F:

        if key == "USD":
            return (
                "<article>"
                "🔒 USD · Base protegida · 1"
                "</article>"
            )

        b = (
            ""
            if key
            else field(
                "code",
                "Código de tres letras",
                "",
                3
            )
        )

        b += field(
            "name",
            "Nombre",
            r.get("name"),
            50
        )

        b += field(
            "symbol",
            "Símbolo",
            r.get("symbol"),
            8
        )

        b += field(
            "manual_rate",
            "Unidades por 1 USD",
            r.get("manual_rate"),
            22
        )

        b += field(
            "decimals",
            "Decimales de 0 a 4",
            r.get("decimals", 2),
            1
        )

        title = key or "＋ Nueva moneda"

        detail = r.get(
            "name",
            "Conversión manual"
        )

    else:

        title = (
            r.get("name_es")
            or (
                "＋ Nuevo producto"
                if p == P
                else "＋ Nueva categoría"
            )
        )

        detail = (
            "Editar datos"
            if key
            else "Abrir formulario"
        )

        b = field(
            "name_es",
            "Nombre ES",
            r.get("name_es")
        )

        if p == P:

            if key:
                detail = (
                    f"{r['price']} "
                    f"{r['currency']}"
                    f" · Disponibles {r['available']} · Base {r['stock']}"
                )

            b += choose(
                "category_id",
                "Categoría",
                cats,
                r.get("category_id")
            )

            b += field(
                "price",
                "Precio",
                r.get("price"),
                15
            )

            b += choose(
                "currency",
                "Moneda del precio",
                coins,
                r.get("currency", "USD")
            )

            b += field(
                "stock",
                "Existencias",
                r.get("stock", 0),
                9
            )

            b += choose(
                "delivery_type",
                "Entrega",
                [
                    ("manual", "Manual"),
                    ("automatic", "Automática")
                ],
                r.get("delivery_type")
            )

            b += field(
                "description_es",
                "Descripción ES",
                r.get("description_es"),
                1500,
                True
            )

            b += field(
                "image_url",
                "URL HTTPS de imagen",
                r.get("image_url"),
                1000
            )


        # TRADUCCIONES

        for lang in ("en", "pt"):

            b += field(
                "name_" + lang,
                "Nombre " + lang.upper(),
                r.get("name_" + lang)
            )

            if p == P:

                b += field(
                    "description_" + lang,
                    "Descripción " + lang.upper(),
                    r.get("description_" + lang),
                    1500,
                    True
                )

    b += choose(
        "active",
        "Estado",
        [
            ("1", "Activo"),
            ("0", "Inactivo")
        ],
        int(r.get("active", True))
    )

    body = form(p, key, b)


    # SUBIDA DE IMÁGENES

    if key and p == P:

        body += form(
            p,
            key,
            """
            <label>
                Imagen pública · JPG o PNG,
                máximo 800 KB

                <input
                    type="file"
                    name="photo"
                    accept="image/jpeg,image/png"
                    required>
            </label>
            """,
            "Subir a Cloudinary",
            "upload",
            True
        )


    # ELIMINACIÓN CON CONFIRMACIÓN

    if key and p in (P, C):

        body += form(
            p,
            key,
            field(
                "confirm",
                "Escribe BORRAR para eliminar"
            ),
            "Eliminar",
            "delete"
        )

    return box(
        title,
        (
            "🟢 "
            if r.get("active")
            else "⚪ "
        ) + detail,
        body
    )


# LISTADOS

# BUSCADOR Y FILTROS DE PRODUCTOS

_product_query = ContextVar(
    "product_query",
    default=None
)


@web.middleware
async def product_query(request, handler):

    if (
        request.method != "GET"
        or request.path != "/admin"
        or request.query.get("p") != P
    ):
        return await handler(request)

    token = _product_query.set(request.query)

    try:
        return await handler(request)
    finally:
        _product_query.reset(token)


def product_filters(query):

    q = query.get("q", "").strip()[:80]
    cat = query.get("cat", "")
    stock = query.get("stock", "")

    params = {}

    if q:

        if (
            any(c in q for c in "*%_\\")
            or not q.isprintable()
        ):
            raise web.HTTPBadRequest(
                text="Busca sin caracteres especiales (* % _ o barra invertida)."
            )

        params["name_es"] = "ilike.*" + q + "*"

    if re.fullmatch(r"[0-9]{1,18}", cat):
        params["category_id"] = "eq." + cat
    else:
        cat = ""

    if stock in ("yes", "no"):

        params["stock"] = (
            "gt.0"
            if stock == "yes"
            else "eq.0"
        )

    else:
        stock = ""

    values = {
        "q": q,
        "cat": cat,
        "stock": stock
    }

    suffix = "".join(
        "&amp;" + urlencode({k: v})
        for k, v in values.items()
        if v
    )

    return values, params, suffix


def search_form(values, cats):

    categories = choose(
        "cat",
        "Categoría",
        [("", "Todas")] + cats,
        values["cat"]
    )

    stock = choose(
        "stock",
        "Existencias",
        [
            ("", "Todas"),
            ("yes", "Con stock"),
            ("no", "Agotados")
        ],
        values["stock"]
    )

    return f"""
    <article>

        <form method="get"
              action="/admin"
              class="catalog-search">

            <input type="hidden"
                   name="p"
                   value="products">

            <label>
                Nombre en español

                <input type="search"
                       name="q"
                       maxlength="80"
                       placeholder="Buscar producto"
                       value="{e(values['q'])}">
            </label>

            {categories}
            {stock}

            <button type="submit">
                🔍 Buscar
            </button>

            <a href="?p=products">
                Limpiar
            </a>

        </form>

    </article>
    """



async def listing(s, p, n):

    # INTEGRACIONES

    if p == A:

        rows = await api(
            s,
            A,
            order="code.asc"
        )

        body = (
            "<p>ON permite utilizar la integración. "
            "La última prueba indica su conexión.</p>"
        )

        for r in rows:

            k = r["code"]

            if k not in ext.NAMES:
                continue

            b = (
                "<p>"
                + e(ext.SCOPE[k])
                + "</p>"
            )

            b += form(
                A,
                k,
                "",
                "Probar conexión",
                "test"
            )

            if k not in ext.ESSENTIAL:

                b += form(
                    A,
                    k,
                    "",
                    (
                        "Apagar"
                        if r["enabled"]
                        else "Encender"
                    ),
                    (
                        "off"
                        if r["enabled"]
                        else "on"
                    )
                )

            body += box(
                r["name"],
                (
                    "🟢 ON"
                    if r["enabled"]
                    else "⚪ OFF"
                )
                + " · "
                + (
                    r["last_result"]
                    or "Sin probar"
                ),
                b
            )

        return body


    # CAMPOS PERMITIDOS

    fields = {

        P: (
            "id,category_id,name_es,name_en,name_pt,"
            "description_es,description_en,"
            "description_pt,price,currency,stock,"
            "delivery_type,image_url,active"
        ),

        C: (
            "id,name_es,name_en,name_pt,active"
        ),

        F: (
            "code,name,symbol,manual_rate,"
            "decimals,active"
        ),

        U: (
            "id,username,telegram_id,blocked,"
            "language,created_at"
        ),

        T: v.FIELDS[T]
    }

    params, suffix = {}, ""

    if p == P:

        values, params, suffix = product_filters(
            _product_query.get() or {}
        )

        _, data = await read(s)
        used = data["used"]

    mode = params.pop("stock", None)
    offset = 0 if mode else 12 * n
    skip = 12 * n if mode else 0
    rows = []

    while len(rows) < 13:
        batch = await api(
            s, p, **params, select=fields[p],
            order="code.asc" if p == F else "id.desc",
            offset=str(offset), limit="100" if mode else "13"
        )
        if not batch:
            break
        if p != P:
            rows = batch
            break
        for r in batch:
            left = available(data, r["id"], r)
            if mode and (left > 0) != (mode == "gt.0"):
                continue
            if skip:
                skip -= 1
                continue
            rows.append(dict(r, available=left))
            if len(rows) == 13:
                break
        if not mode:
            break
        offset += len(batch)
    cats = []
    coins = []

    if p == P:

        categories = await api(
            s,
            C,
            select="id,name_es",
            order="name_es.asc"
        )

        cats = [
            (x["id"], x["name_es"])
            for x in categories
        ]

        currencies = await api(
            s,
            F,
            select="code",
            order="code.asc"
        )

        coins = [
            (x["code"], x["code"])
            for x in currencies
        ]

    body = (
        editor(p, {}, cats, coins)
        if p in (P, C, F)
        else ""
    )

    if p == P:
        body = search_form(values, cats) + body

    for r in rows[:12]:

        if p in (P, C, F):

            body += editor(
                p,
                r,
                cats,
                coins
            )

            if p == P and r["delivery_type"] == "automatic":
                pid = str(r["id"])
                saved = data.get("auto_text", {}).get(pid, "")
                body += form(
                    P, pid,
                    field("message", "Entrega automática · " + e(r["name_es"]), saved, 1500, True),
                    "Guardar mensaje", "auto_text"
                )

        elif p == U:

            uid = r["telegram_id"]

            action = (
                "unblock"
                if r["blocked"]
                else "block"
            )

            b = (
                "<p>Registro · "
                + e(format_date(r["created_at"]))
                + " · "
                + e(r["language"])
                + "</p>"
            )

            if uid != ADMIN_ID:

                b += form(
                    U,
                    uid,
                    field(
                        "reason",
                        "Motivo obligatorio",
                        limit=200
                    ),
                    (
                        "Desbloquear"
                        if r["blocked"]
                        else "Bloquear"
                    ),
                    action
                )

            body += box(
                "@" + (r["username"] or "—"),
                str(uid)
                + (
                    " · 🚫 Bloqueado"
                    if r["blocked"]
                    else " · 🟢 Habilitado"
                ),
                b
            )

        else:
            body += v.item(T, r)

    if not rows:

        body += (
            "<p>🔍 Sin coincidencias. Prueba otros filtros.</p>"
            if suffix
            else "<p>Sin registros.</p>"
        )

    if n:
        body += (
            f'<a href="?p={p}&amp;n={n-1}{suffix}">'
            '← Anterior</a> '
        )

    if len(rows) > 12:
        body += (
            f'<a href="?p={p}&amp;n={n+1}{suffix}">'
            'Siguiente →</a>'
        )

    return body


# PÁGINA PRINCIPAL

async def dashboard(s, p, n):

    if p == "home":
        body = await summary(s)

    elif p == S:
        body = await store(s)

    elif p == PAGE:
        body = await panel(s, form, n)

    else:
        body = await listing(s, p, n)

    links = ""

    for i, (k, name) in enumerate(
        pages.items(),
        1
    ):

        active = (
            "active"
            if p == k
            else ""
        )

        links += (
            f'<a class="{active}" '
            f'href="?p={k}">'
            f'<i>{i:02}</i>'
            f'{name}</a>'
        )

    return v.page(f"""

    <input hidden
           type="checkbox"
           id="drawer">

    <header>

        <label
            class="toggle"
            for="drawer">

            ☰

        </label>

        <b>🐉 DRAKI STORE</b>

        {v.button("logout", "Salir")}

    </header>

    <div class="layout">

        <nav>

            {links}

        </nav>

        <section>

            <small>
                👑 {e(v.USER)} · PANEL
            </small>

            <h1>
                {pages[p]}
            </h1>

            {body}

        </section>

    </div>

    """)


# CLOUDINARY

async def upload(s, d):

    check(
        (await ext.read(s, "cloud"))["enabled"]
        and not ext.missing("cloud"),
        "Configura y activa Cloudinary primero."
    )

    f = d.get("photo")

    check(
        hasattr(f, "file"),
        "Selecciona una foto."
    )

    raw = f.file.read(800001)

    check(
        len(raw) <= 800000
        and raw.startswith(
            (
                b"\xff\xd8\xff",
                b"\x89PNG\r\n\x1a\n"
            )
        ),
        "Usa JPG o PNG de hasta 800 KB."
    )

    name = ext.env(
        "CLOUDINARY_CLOUD_NAME"
    )

    check(
        re.fullmatch(
            r"[A-Za-z0-9_-]+",
            name
        ),
        "Revisa el nombre de Cloudinary."
    )

    auth = BasicAuth(
        ext.env("CLOUDINARY_API_KEY"),
        ext.env("CLOUDINARY_API_SECRET")
    )

    formdata = FormData()

    formdata.add_field(
        "file",
        raw,
        filename=(
            "product.png"
            if raw[0] == 137
            else "product.jpg"
        )
    )

    formdata.add_field(
        "allowed_formats",
        "jpg,png"
    )

    try:

        async with s.post(
            "https://api.cloudinary.com/v1_1/"
            + name
            + "/image/upload",
            auth=auth,
            data=formdata,
            allow_redirects=False
        ) as resp:

            data = await resp.json()

            url = data["secure_url"]

            if (
                resp.status == 200
                and url.startswith(
                    "https://res.cloudinary.com/"
                )
            ):
                return url

    except Exception:
        pass

    raise ValueError(
        "Cloudinary no confirmó la carga. "
        "Revisa tu galería antes de repetir."
    )


# PROCESAR CAMBIOS

async def change(req, s):

    if (
        req.headers.get("Origin") != v.BASE
        or req.content_type not in (
            "application/x-www-form-urlencoded",
            "multipart/form-data"
        )
    ):
        raise web.HTTPForbidden()

    if v.sessions.get(
        req.cookies.get(v.COOKIE, ""),
        0
    ) <= v.clock():

        return v.login(
            "Sesión vencida. Entra de nuevo."
        )

    d = await req.post()

    p, key, op = [
        d.get(k, "")
        for k in ("p", "key", "op")
    ]


    # VALIDAR CAMPOS

    def val(k, limit=100, required=False):

        t = d.get(k, "").strip()

        check(
            len(t) <= limit
            and (not required or t),
            "Revisa el campo " + k
        )

        return t or None


    def digits(t):
        return bool(
            re.fullmatch(
                r"[0-9]{1,18}",
                t
            )
        )


    # GESTIÓN DE APIS

    if p == A:

        check(
            key in ext.NAMES
            and op in ("on", "off", "test"),
            "API inválida"
        )

        msg, _ = await ext.panel(
            s,
            {"id": ADMIN_ID},
            f"api:{op}:{key}"
        )

        return v.page(
            "<article>"
            "<h2>Integraciones</h2>"
            '<p style="white-space:pre-wrap">'
            + e(msg)
            + "</p>"
            '<a href="/admin?p=api_integrations">'
            "Volver</a></article>"
        )

    if p == P and op == "auto_text":
        check(digits(key), "Producto inválido.")
        rev, data = await read(s)
        data.setdefault("auto_text", {})[key] = val("message", 1500, True)
        await write(s, rev, data)
        return v.redirect(P)

    # CONFIGURACIÓN DE TIENDA

    if p == PAGE:

        await decide(
            s,
            key,
            op,
            d.get("delivery", "")
        )

        return v.redirect(PAGE)

    if p == S and op in ("lab_yes", "lab_no"):

        raise ValueError(
            "Actualiza el panel y abre "
            "Solicitudes de saldo."
        )

    if p == S and op == "demo":

        methods = []

        for i in range(2):

            k = f"demo{i}_"

            logo = val(k+"logo", 400) or ""

            check(
                not logo or re.fullmatch(
                    r"https://res\.cloudinary\.com/[\w-]+/image/upload/[\w./,-]+",
                    logo
                ),
                "Usa un logo de Cloudinary válido."
            )

            pos = d.get(k+"pos")

            check(
                pos in ("1", "2"),
                "Revisa la posición."
            )

            methods.append({
                "name": val(k+"name", 30, True),
                "logo": logo,
                "ref": val(k+"ref", 40, True),
                "info": val(k+"info", 600, True),
                "on": d.get(k+"on") == "1",
                "pos": int(pos)
            })

        check(
            methods[0]["pos"] != methods[1]["pos"],
            "Elige un método primero y el otro segundo."
        )

        await save(s, {
            "demo_methods": methods,
            "demo_note": val("demo_note", 240) or ""
        })

        return v.redirect(S)

    if p == S and op == "save":

        wa = re.sub(
            r"[ +()-]",
            "",
            val("whatsapp", 20) or ""
        )

        tg = (
            val("telegram_support", 33)
            or ""
        ).lstrip("@")

        check(
            not wa
            or re.fullmatch(
                r"[1-9][0-9]{6,14}",
                wa
            ),
            "WhatsApp incorrecto"
        )

        check(
            not tg
            or re.fullmatch(
                r"[A-Za-z][A-Za-z0-9_]{4,31}",
                tg
            ),
            "Telegram incorrecto"
        )

        data = {
            "store_name": val(
                "store_name",
                45,
                True
            ),
            "whatsapp": wa or None,
            "telegram_support": tg or None,
            "maintenance": d["maintenance"] == "1"
        }

        for k in texts:

            for lang in ("es", "en", "pt"):

                name = k + "_" + lang

                data[name] = val(
                    name,
                    120 if k == "support" else 1500
                )

        await save(s, data)

        return v.redirect(S)


    # GESTIÓN DE USUARIOS

    if p == U and op in (
        "block",
        "unblock"
    ):

        check(
            digits(key)
            and int(key) != ADMIN_ID,
            "Administrador protegido"
        )

        reason = val(
            "reason",
            200,
            True
        )

        check(
            len(reason) >= 3,
            "Motivo demasiado corto"
        )

        block = op == "block"

        rows = await api(
            s,
            U,
            "PATCH",
            {
                "blocked": block,
                "blocked_at": (
                    now_utc()
                    if block
                    else None
                ),
                "block_reason": (
                    reason
                    if block
                    else None
                )
            },
            telegram_id="eq." + key,
            blocked=(
                "eq.false"
                if block
                else "eq.true"
            )
        )

        check(
            rows,
            "El estado ya cambió."
        )

        await api(
            s,
            "admin_logs",
            "POST",
            {
                "admin_id": ADMIN_ID,
                "target_id": int(key),
                "action": op,
                "details": {
                    "reason": reason,
                    "source": "web"
                }
            }
        )

        return v.redirect(U)


    # VALIDACIÓN DE SECCIÓN

    check(
        p in (P, C, F),
        "Sección no válida"
    )

    if p == F:

        check(
            not key
            or re.fullmatch(
                "[A-Z]{3}",
                key
            ),
            "Código inválido"
        )

        where = {
            "code": "eq." + key
        }

    else:

        check(
            not key or digits(key),
            "ID inválido"
        )

        where = {
            "id": "eq." + key
        }


    # ELIMINAR PRODUCTOS O CATEGORÍAS

    if op == "delete":

        check(
            key
            and p in (P, C)
            and d.get("confirm") == "BORRAR",
            "Escribe BORRAR para confirmar."
        )

        if p == C:

            used = await api(
                s,
                P,
                category_id="eq." + key,
                select="id",
                limit="1"
            )

        else:

            used = await api(
                s,
                "orders",
                product_id="eq." + key,
                select="id",
                limit="1"
            )

            if not used:

                used = await api(
                    s,
                    T,
                    product_id="eq." + key,
                    select="id",
                    limit="1"
                )

        check(
            not used,
            "Hay productos o pedidos vinculados. "
            "Desactiva el registro."
        )

        check(
            await api(
                s,
                p,
                "DELETE",
                **where
            ),
            "Registro inexistente"
        )

        return v.redirect(p)


    # SUBIR IMAGEN

    if (
        op == "upload"
        and p == P
        and key
    ):

        data = {
            "image_url": await upload(s, d)
        }

    else:

        check(
            op == "save",
            "Acción inválida"
        )

        data = {
            "active": d["active"] == "1"
        }


        # GUARDAR MONEDA

        if p == F:

            code = (
                key
                or val(
                    "code",
                    3,
                    True
                ).upper()
            )

            rate = validate_rate(
                val("manual_rate", 22)
                or ""
            )

            check(
                code != "USD"
                and re.fullmatch(
                    "[A-Z]{3}",
                    code
                ),
                "Código inválido o protegido"
            )

            check(
                rate
                and d["decimals"] in (
                    "0", "1", "2", "3", "4"
                ),
                "Revisa tasa y decimales."
            )

            data.update(
                code=code,
                name=val("name", 50, True),
                symbol=val("symbol", 8, True),
                manual_rate=rate,
                decimals=int(d["decimals"]),
                updated_at=now_utc()
            )


        # GUARDAR CATEGORÍA O PRODUCTO

        else:

            for lang in ("es", "en", "pt"):

                data["name_" + lang] = val(
                    "name_" + lang,
                    100,
                    lang == "es"
                )

                if p == P:

                    data["description_" + lang] = val(
                        "description_" + lang,
                        1500
                    )

            if p == P:

                price = valid_price(
                    val("price", 15, True)
                )

                check(
                    price is not None
                    and re.fullmatch(
                        "[0-9]{1,9}",
                        d["stock"]
                    ),
                    "Precio o stock inválido."
                )

                check(
                    digits(
                        d.get("category_id", "")
                    )
                    and d["delivery_type"] in (
                        "manual",
                        "automatic"
                    ),
                    "Selecciona categoría y entrega."
                )

                code = val(
                    "currency",
                    3,
                    True
                )

                check(
                    re.fullmatch(
                        "[A-Z]{3}",
                        code
                    )
                    and await api(
                        s,
                        F,
                        code="eq." + code,
                        select="code"
                    ),
                    "Moneda no registrada"
                )

                url = val(
                    "image_url",
                    1000
                )

                check(
                    not url
                    or url.startswith("https://"),
                    "Usa una imagen HTTPS."
                )

                data.update(
                    category_id=int(
                        d["category_id"]
                    ),
                    price=price,
                    currency=code,
                    stock=int(d["stock"]),
                    delivery_type=d["delivery_type"],
                    image_url=url
                )


    # EJECUTAR CAMBIOS EN SUPABASE

    if key:

        rows = await api(
            s,
            p,
            "PATCH",
            data,
            **where
        )

    else:

        rows = await api(
            s,
            p,
            "POST",
            data
        )

    check(
        rows,
        "Registro no encontrado."
    )

    return v.redirect(p)


# INSTALAR V10

def install(app, key):

    app.middlewares.append(product_query)

    v.dashboard = dashboard

    v.install(app, key)

    async def handler(req):

        try:

            return await change(
                req,
                req.app[key]
            )

        except (
            ValueError,
            RuntimeError,
            KeyError
        ) as err:

            return v.page(
                "<article>"
                "<h2>Revisa el cambio</h2>"
                "<p>"
                + e(err)
                + "</p>"
                '<a href="/admin">'
                "Volver al panel"
                "</a></article>"
            )

    app.router.add_post(
        "/admin/change",
        handler
    )


# ==========================================
# DRAKI STORE V11.3 - PRUEBAS PRIVADAS
# ==========================================

from decimal import Decimal
from html import escape
from hashlib import sha256
from admin_currencies import money

TABLE = "draki_lab_v113"

HOME = [
    ("🔄 Actualizar", "lab:view"),
    ("⬅️ Mi saldo", "wallet")
]

send = None
rates_fn = None


def units(d, pid):
    raw = d.get("auto_text", {}).get(str(pid), "")
    lines = raw.strip().splitlines()
    if not lines or lines[0].strip() != "#unicos":
        return None

    sent = {
        x["delivery"].strip() for x in d.get("log", [])
        if x.get("delivery") and str(x.get("product")) == str(pid)
    }

    return list(dict.fromkeys(
        v for line in lines[1:]
        if (v := line.strip()) and v not in sent
    ))


def available(d, pid, p):
    used = d["used"].get(str(pid), 0)
    left = max(0, int(p["stock"] or 0) - used)

    if p["delivery_type"] == "automatic":
        queue = units(d, pid)
        if queue is not None:
            return min(left, len(queue))

    return left


async def read(s):

    rows = await api(
        s,
        TABLE,
        id="eq.1"
    )

    if not rows:
        raise RuntimeError(
            "Falta la fila inicial"
        )

    d = rows[0]["data"]

    d.setdefault("log", [])
    d.setdefault("used", {})

    return rows[0]["rev"], d


async def write(s, rev, d):

    rows = await api(
        s,
        TABLE,
        "PATCH",
        {
            "rev": rev + 1,
            "data": d
        },
        id="eq.1",
        rev=f"eq.{rev}"
    )

    if not rows:
        raise ValueError(
            "El estado cambió. Actualiza."
        )


def convert(amount, source, target, rates):

    if not all(
        rates.get(k, {}).get("manual_rate")
        for k in (source, target)
    ):
        raise ValueError(
            "Falta una tasa. Revisa Monedas."
        )

    value, code = money(
        amount,
        source,
        target,
        rates
    ).split()

    if code != target:
        raise ValueError(
            "Revisa la moneda seleccionada."
        )

    return Decimal(value)


def funds(d, code, rates):

    return convert(
        d.get("balance", "0"),
        d.get("currency", code),
        code,
        rates
    )


def stamp(x):

    return (
        f"#{x['id']} · "
        f"{x['amount']} {x['code']} · "
        f"{x['status']}"
    )


async def screen(s, user, action):

    if user.get("id") != ADMIN_ID:
        return (
            "Acceso privado.",
            [("Inicio", "home")]
        )

    try:
        return await private(
            s,
            user,
            action
        )

    except ValueError as err:
        return "🧪 " + str(err), HOME

    except RuntimeError as err:

        print(
            "Práctica:",
            err,
            flush=True
        )

        return (
            "🧪 No se pudo confirmar la operación. "
            "Actualiza y revisa el historial.",
            HOME
        )


async def private(s, user, action):

    rev, d = await read(s)

    rates = await rates_fn(s)

    profiles = await api(
        s,
        "profiles",
        telegram_id=f"eq.{ADMIN_ID}",
        select="display_currency,username",
        limit="1"
    )

    profile = profiles[0] if profiles else {}

    code = profile.get("display_currency")

    if not rates.get(code, {}).get("active"):
        code = "USD"

    balance = funds(d, code, rates)

    intro = (
        "➕ Solicitud de saldo\n"
        f"💰 Saldo: {balance} {code}\n"
    )

    log = d["log"]

    pending = next(
        (
            x for x in log
            if x["status"] == "Pendiente"
        ),
        None
    )

    base = dict(
        id=rev + 1,
        code=code,
        uid=ADMIN_ID,
        user=(
            profile.get("username")
            or user.get("first_name")
            or "Admin"
        ),
        date=datetime.now(
            ZoneInfo("America/Costa_Rica")
        ).strftime("%d/%m/%Y %H:%M")
    )

    # RESTAURAR EXISTENCIAS

    if action == "lab:resetstock":

        return (
            "¿Restaurar las existencias? "
            "Se conserva el historial.",
            [
                (
                    "Sí, restaurar",
                    "lab:restore:" + str(rev)
                ),
                ("Cancelar", "lab:view")
            ]
        )

    if action == "lab:restore:" + str(rev):

        d["used"] = {}

        await write(s, rev, d)

        return (
            "🧪 Existencias restauradas.",
            HOME
        )

    # HISTORIAL

    if action == "lab:history":

        lines = [
            x["name"][:32] + " · " + stamp(x)
            for x in log[:15]
        ]

        return (
            intro + "\n".join(
                lines or ["Sin movimientos."]
            ),
            HOME + [
                (
                    "Restaurar stock",
                    "lab:resetstock"
                )
            ]
        )

    # SOLICITAR IMPORTE PERSONALIZADO

    if action.startswith("lab:set:") and not pending:

        raw = action[8:].strip().replace(",", ".")

        places = int(rates[code]["decimals"])

        if (
            not re.fullmatch(
                r"[0-9]{1,10}(\.[0-9]+)?",
                raw
            )
            or len(raw.partition(".")[2]) > places
            or Decimal(raw) <= 0
        ):
            raise ValueError(
                f"Usa un monto positivo en {code}, "
                f"hasta {places} decimales."
            )

        pending = dict(
            base,
            name="Solicitud",
            status="Pendiente",
            amount=f"{Decimal(raw):.{places}f}"
        )

        log.insert(0, pending)

        await write(s, rev, d)

    # PRODUCTOS DEL CATÁLOGO

    if action.startswith(
        ("lab:item:", "lab:ok:")
    ):

        parts = action.split(":")

        if (
            len(parts) not in (3, 4)
            or not re.fullmatch(
                "[0-9]{1,19}",
                parts[2]
            )
        ):
            raise ValueError(
                "Abre el producto de nuevo."
            )

        pid = parts[2]

        rows = await api(
            s,
            "products",
            id="eq." + pid,
            active="eq.true",
            select=(
                "name_es,price,currency,stock,"
                "category_id,delivery_type"
            )
        )

        if not rows:
            raise ValueError(
                "Producto no disponible."
            )

        p = rows[0]

        categories = await api(
            s,
            "categories",
            id="eq." + str(p["category_id"]),
            active="eq.true",
            select="id"
        )

        if not categories:
            raise ValueError(
                "Categoría no disponible."
            )

        used = d["used"].get(pid, 0)

        stock = available(d, pid, p)

        if stock <= 0:
            raise ValueError(
                "Agotado."
            )

        cost = convert(
            p["price"],
            p["currency"],
            code,
            rates
        )

        if cost <= 0:
            raise ValueError(
                "Revisa el precio del producto."
            )

        name = p["name_es"][:100]

        mode = p["delivery_type"]

        quote = (
            rev,
            pid,
            name,
            mode,
            stock,
            code,
            cost,
            balance
        )

        token = sha256(
            str(quote).encode()
        ).hexdigest()[:16]

        msg = (
            "🧪 Compra\n\n"
            f"🛍️ {name}\n"
            f"💵 Precio: {cost} {code}\n"
            f"📦 Stock: {stock}\n"
            f"💰 Saldo: {balance} {code}"
        )

        if balance < cost:

            return (
                msg + "\n\n❌ Saldo insuficiente.",
                [
                    (
                        "➕ Solicitar saldo",
                        "lab:view"
                    ),
                    ("⬅️ Volver", "item:" + pid)
                ]
            )

        if parts[1] != "ok" or parts[-1] != token:

            if parts[1] == "ok":
                msg += (
                    "\nConfirmación vencida. "
                    "Revisa el historial antes "
                    "de repetir."
                )

            return (
                msg,
                [
                    (
                        "✅ Confirmar",
                        f"lab:ok:{pid}:{token}"
                    ),
                    (
                        "❌ Cancelar",
                        "item:" + pid
                    )
                ]
            )

        remaining = balance - cost

        d.update(
            balance=str(remaining),
            currency=code
        )

        d["used"][pid] = used + 1

        manual = mode == "manual"

        order = dict(
            base,
            name=name,
            amount=str(cost),
            product=pid,
            status=(
                "Por entregar"
                if manual
                else "Entregado"
            )
        )

        if not manual:
            msg = d.get("auto_text", {}).get(pid, "").strip()
            if not msg:
                raise ValueError("Falta configurar la entrega automática.")
            queue = units(d, pid)
            order["delivery"] = msg if queue is None else queue[0]

        log.insert(0, order)

        await write(s, rev, d)

        result = (
            "Entrega manual pendiente"
            if manual
            else "Entrega automática\n" + order["delivery"]
        )

        return (
            f"🧪 Pedido #{rev+1}\n"
            f"🛍️ {name}\n"
            f"💰 Saldo restante: "
            f"{remaining} {code}\n"
            f"📦 Stock: {stock-1}\n"
            f"🚚 {result}",
            HOME
        )

    # SOLICITUD DE SALDO

    if pending:

        intro += (
            "\n⏳ " + stamp(pending)
            + "\nPanel web → Solicitudes de saldo."
        )

    else:

        last = next(
            (
                x for x in log
                if "product" not in x
            ),
            None
        )

        if last:
            intro += (
                "Última: " + stamp(last) + "\n"
            )

        from time import monotonic
        global amount_until
        amount_until = monotonic() + 180

        intro += (
            f"\n💵 Escribe el importe en {code}.\n"
            "Ejemplo: 150\n\n"
            "⏳ Tienes 3 minutos.\n"
            "No envies comprobantes falsos."
        )

    return (
        intro,
        [
            (
                "📜 Historial",
                "lab:history"
            ),
            ("🛍️ Catálogo", "shop")
        ] + HOME
    )

    # PANEL DE SOLICITUDES V11.3

async def panel(s, form, n):

    _, d = await read(s)

    page, section = divmod(n, 4)

    filters = [
        "Historial",
        "Pendiente",
        "Aprobada",
        "Rechazada"
    ]

    items = sorted(
        d["log"],
        key=lambda x: x["status"] not in (
            "Pendiente",
            "Por entregar"
        )
    )

    body = (
        "<p>🧪 seccion privada · "
        "Hora de Costa Rica</p>"
    )

    body += " · ".join(
        f'<a href="?p={PAGE}&amp;n={i}">'
        f'{label}</a>'
        for i, label in enumerate([
            "Historial",
            "Pendientes",
            "Aprobadas",
            "Rechazadas"
        ])
    )

    if section:

        items = [
            x for x in items
            if x["status"] == filters[section]
        ]

    body += (
        f"<h2>{filters[section]} "
        f"({len(items)})</h2>"
    )

    for x in items[page*12:page*12+12]:

        who = f"{x['user']} · ID {x['uid']}"

        body += (
            "<article>"
            f"<b>{escape(x['name'])} · "
            f"{escape(stamp(x))}</b>"
            f"<p>👤 {escape(who)}</p>"
            f"<small>📅 {escape(x['date'])}</small>"
        )

        if x["status"] == "Pendiente":

            body += form(
                PAGE,
                x["id"],
                "",
                "✅ Aprobar",
                "yes"
            )

            body += form(
                PAGE,
                x["id"],
                "",
                "❌ Rechazar",
                "no"
            )

        elif x["status"] == "Por entregar":

            body += form(
                PAGE,
                x["id"],
                field(
                    "delivery",
                    "Mensaje",
                    x.get("delivery", ""),
                    1500,
                    True
                ),
                "📦 Enviar por Telegram",
                "deliver"
            )

        elif x["status"] == "Entregado":

            content = (
                x.get("delivery")
                or f"DEMO-{x['id']}"
            )

            body += (
                '<p style="white-space:pre-wrap">'
                f'{escape(content)}</p>'
            )

        
        body += "</article>"

    if not items:
        body += "<p>Sin solicitudes.</p>"

    if page:

        body += (
            f'<a href="?p={PAGE}&amp;n={n-4}">'
            '← Anterior</a> '
        )

    if len(items) > (page+1)*12:

        body += (
            f'<a href="?p={PAGE}&amp;n={n+4}">'
            'Siguiente →</a>'
        )

    return body


async def decide(s, key, op, message=""):

    rev, d = await read(s)

    x = next(
        (
            i for i in d["log"]
            if str(i["id"]) == key
        ),
        None
    )

    if op == "proof" and x.get("fid"):
        return await receipt(s, x["fid"], x["mime"])

    if op == "yes":
        check(x.get("fid"), "Falta comprobante.")

    if op in ("no", "refund"):
        check(
            0 < len(message.strip()) <= 200,
            "Indica el motivo."
        )
        x["reason"] = message.strip()

    if op == "refund":
        check(
            x["status"] == "Por entregar",
            "Pedido ya procesado."
        )

        pid = str(x["product"])
        code = x["code"]

        old = funds(d, code, await rates_fn(s))

        d.update(
            currency=code,
            balance=str(old + Decimal(x["amount"]))
        )

        d["used"][pid] = max(
            0,
            d["used"].get(pid, 0) - x.get("packs", 1)
        )

        x["status"] = "Cancelado"

        await write(s, rev, d)

        await send(
            s,
            "sendMessage",
            chat_id=ADMIN_ID,
            text="Reembolso registrado\n" + detail(x)
        )

        return


    if not x:
        raise ValueError(
            "Registro desconocido."
        )

    if (
        op == "deliver"
        and x["status"] == "Por entregar"
    ):

        message = message.strip()

        if not message or len(message) > 1500:
            raise ValueError(
                "Escribe entre 1 y 1500 caracteres."
            )

        x["delivery"] = message
        x["status"] = "Enviando"

        await write(s, rev, d)

        try:

            await send(
                s,
                "sendMessage",
                chat_id=ADMIN_ID,
                text=(
                    f"📦 Entrega #{key}"
                    f" · {x['name']}\n\n"
                    f"{message}"
                )
            )

            x["status"] = "Entregado"

        except RuntimeError:

            x["status"] = "Por entregar"

        await write(s, rev + 1, d)

        if x["status"] == "Por entregar":
            raise ValueError(
                "Revisa Telegram antes de reintentar el envío."
            )

        return
    elif (
        op in ("yes", "no")
        and x["status"] == "Pendiente"
    ):

        if op == "yes":

            code = x["code"]

            old = funds(
                d,
                code,
                await rates_fn(s)
            )

            d.update(
                currency=code,
                balance=str(
                    old + Decimal(x["amount"])
                )
            )

        x["status"] = (
            "Aprobada"
            if op == "yes"
            else "Rechazada"
        )

        text = detail(x)

    else:

        raise ValueError(
            "Ya se procesó. Actualiza el panel."
        )

    await write(s, rev, d)

    try:

        await send(
            s,
            "sendMessage",
            chat_id=ADMIN_ID,
            text="➕ " + text
        )

    except RuntimeError:

        print(
            "Aviso no enviado. "
            "Consulta el historial.",
            flush=True
        )
