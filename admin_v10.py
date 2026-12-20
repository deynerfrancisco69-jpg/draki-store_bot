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
    T: "Pedidos anteriores",
    F: "Monedas",
    A: "Integraciones",
    S: "Tienda y soporte"
}

PAGE = "lab_requests"

pages[PAGE] = "📦 Pedidos y solicitudes"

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

    rows = [
        x for x in await records(s)
        if "product" in x
    ]

    nums = [
        sum(
            x["day"] == d
            for x in rows
        )
        for d in days
    ]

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
    body += "<h2>Últimos pedidos de prueba</h2>"

    body += "".join(
        "<article><pre>"
        + e(detail(x))
        + "</pre></article>"
        for x in rows[:5]
    )

    body += (
        '<a href="?p=lab_requests">'
        'Gestionar pedidos y solicitudes'
        '</a>'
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

    demo = await bank_html(s)

    lab = (
        '<article>'
        '<a href="?p=lab_requests">'
        '💰 Solicitudes de saldo'
        '</a>'
        '</article>'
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
        or request.query.get("p") not in (P, PAGE)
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

        _, data = await combined(s)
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

            if p == P:

                pid = str(r["id"])

                size, lo, hi, qs = data.get(
                    "rules", {}
                ).get(pid, [1, 1, 1, []])

                body += form(
                    P,
                    pid,
                    field(
                        "pack",
                        "Unidades por paquete",
                        size
                    )
                    + field(
                        "lo",
                        "Cantidad mínima",
                        lo
                    )
                    + field(
                        "hi",
                        "Cantidad máxima",
                        hi
                    )
                    + field(
                        "qs",
                        "Preguntas (una por línea)",
                        "\n".join(qs),
                        400,
                        True
                    ),
                    "Guardar opciones",
                    "rules"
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

            b += await user_card(s, uid)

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

    if p == P and op == "rules":

        check(digits(key), "Producto inválido.")

        size, lo, hi = [
            int(val(k, 9, True))
            for k in ("pack", "lo", "hi")
        ]

        check(
            0 < size <= lo <= hi
            and lo % size == hi % size == 0,
            "Revisa los múltiplos."
        )

        qs = [
            z.strip()
            for z in (val("qs", 400) or "").splitlines()
            if z.strip()
        ]

        check(
            len(qs) <= 4,
            "Máximo 4 preguntas."
        )

        rev, data = await read(s)

        data.setdefault(
            "rules", {}
        )[key] = [size, lo, hi, qs]

        await write(s, rev, data)

        return v.redirect(P)

    if p == P and op == "auto_text":
        check(digits(key), "Producto inválido.")
        rev, data = await read(s)
        data.setdefault("auto_text", {})[key] = val("message", 1500, True)
        await write(s, rev, data)
        return v.redirect(P)

    # CONFIGURACIÓN DE TIENDA

    if p == PAGE:

        response = await decide(
            s,
            key,
            op,
            d.get("delivery", "")
        )

        return response if response is not None else v.redirect(PAGE)

    if p == S and op in ("lab_yes", "lab_no"):

        raise ValueError(
            "Actualiza el panel y abre "
            "Solicitudes de saldo."
        )

    if p == S and op.startswith("bank_"):

        action = op[5:]

        value = (
            [
                d.get(k, "")
                for k, _, _ in BF
            ]
            if action == "edit"
            else d.get("note", "")
        )

        await bank_save(
            s,
            action,
            key,
            value,
            d.get("rev", "")
        )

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
        line.strip()
        for x in d.get("log", [])
        if x.get("delivery")
        and str(x.get("product")) == str(pid)
        for line in x["delivery"].splitlines()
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


async def private(s, user, action, ref=None):

    uid = user["id"]

    draft = flows.get(uid, {})

    rev, d = await combined(s)

    rates = await rates_fn(s)

    profiles = await api(
        s,
        "profiles",
        telegram_id=f"eq.{uid}",
        select="display_currency,username,language,blocked",
        limit="1"
    )

    profile = profiles[0] if profiles else {}

    check(
        profile and not profile.get("blocked"),
        "Revisá /start o tu usuario."
    )

    code = profile.get("display_currency")

    if not rates.get(code, {}).get("active"):
        code = "USD"

    check(
        not (await config(s))["maintenance"]
        or (
            isinstance(action, str)
            and action.startswith("lab:history")
        ),
        "En mantenimiento."
    )

    info = await api(
        s,
        "rpc/demo_bot",
        "POST",
        {
            "u": uid,
            "op": "balance",
            "a": {}
        }
    )

    balance = convert(
        info["balance"],
        "USD",
        code,
        rates
    )
    intro = (
        "➕ Solicitud de saldo\n"
        f"💰 Saldo: {balance} {code}\n"
    )

    log = [
        x for x in d["log"]
        if str(x["id"]).startswith("D")
        and x["uid"] == uid
    ]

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
        uid=uid,
        user=(
            profile.get("username")
            or user.get("first_name")
            or "Usuario"
        ),
        date=datetime.now(
            ZoneInfo("America/Costa_Rica")
        ).strftime("%d/%m/%Y %H:%M")
    )

    if isinstance(action, str):

        check(
            not action.startswith("lab:re"),
            "Usá el inventario del AP."
        )

    def tr(es, en, pt):
        return {
            "en": en,
            "pt": pt
        }.get(profile.get("language"), es)

    back = [
        (
            tr("❌ Cancelar", "❌ Cancel", "❌ Cancelar"),
            "lab:cancel"
        )
    ]

    menu = [
        (
            tr("📜 Historial", "📜 History", "📜 Histórico"),
            "lab:history"
        ),
        (
            tr("💰 Mi saldo", "💰 Balance", "💰 Saldo"),
            "wallet"
        )
    ]

    m = action if isinstance(action, dict) else {}
    a = "input" if m else action
    t = m.get("text", "").strip()

    if not (a == "input" or a.startswith("lab:ok:")):
        draft = {}

    if m or a.startswith("lab:ok:"):
        check(
            v.clock() < draft.get("until", 0),
            "Operación vencida."
        )

    if a == "lab:cancel":
        return "Operación cancelada.", menu

    # HISTORIAL

    if a.startswith("lab:history"):

        k = (
            int(a.split(":")[2])
            if re.fullmatch(r"lab:history:\d{1,6}", a)
            else 0
        )

        links = [
            ("💰 Mi saldo", "wallet")
        ]
        if k:
            links.append(
                ("⬅️ Anterior", f"lab:history:{k-1}")
            )

        if k + 1 < len(log):
            links.append(
                ("Siguiente ➡️", f"lab:history:{k+1}")
            )

        return (
            detail(log[k])
            if k < len(log)
            else "Sin movimientos."
        ), links

    # SOLICITAR SALDO

    if (
        a == "lab:view"
        or a.startswith(
            ("lab:bank:", "lab:set:")
        )
    ):

        if pending:
            return detail(pending), menu

        return bank_menu(
            d,
            a,
            uid,
            rates
        )

    if m and draft.get("step") in (
        "bank",
        "proof"
    ):

        b = banks(d)["items"].get(
            draft.get("bank")
        )

        check(
            b
            and b["on"]
            and b == draft.get("method"),
            "El método cambió. Volvé a /recargar."
        )

        code = b["currency"]

        base["code"] = code

        rate = rates.get(code, {})

        check(
            rate.get("active")
            and rate.get("manual_rate"),
            "Moneda no disponible."
        )

        file = bool(
            m.get("photo")
            or m.get("document")
        )

        raw = (
            m.get("caption", "")
            if file
            else t
        ).strip().replace(",", ".")

        if raw or draft["step"] == "bank":

            check(
                re.fullmatch(
                    r"[0-9]{1,10}(\.[0-9]+)?",
                    raw
                )
                and len(
                    raw.partition(".")[2]
                ) <= int(rate["decimals"]),
                "Escribí solo el monto. Ejemplo: 100"
            )

            check(
                Decimal(raw)
                >= Decimal(b["minimum"]),
                f"❌ Mínimo: {b['minimum']} "
                f"{code}. Intentá otra vez."
            )

            if file and draft.get("amount"):

                check(
                    Decimal(raw)
                    == Decimal(draft["amount"]),
                    "El monto no coincide. Volvé a /recargar."
                )

            draft.update(
                step="proof",
                amount=raw,
                code=code
            )

        if not file:

            return (
                WARNING
                + f"\n📎 {raw} {code}\n"
                + "Adjuntá la foto o PDF."
                + "\nMáximo 5 MB.",
                back
            )
    # RECIBIR COMPROBANTE

    if m and draft.get("step") == "proof":

        check(
            not pending and code == draft["code"],
            "Revisa tu solicitud."
        )

        photos = m.get("photo") or []

        f = (
            photos[-1]
            if photos
            else m.get("document", {})
        )

        kind = (
            "image/jpeg"
            if photos
            else f.get("mime_type")
        )

        if (
            kind not in TYPES
            or not 0 < f.get("file_size", 0) <= LIMIT
        ):
            return (
                "Usa una foto, JPG, PNG o PDF de hasta 5 MB.",
                back
            )

        fid = f["file_id"]

        check(
            not any(x.get("fid") == fid for x in log),
            "Archivo ya usado."
        )

        await receipt(s, fid, kind)

        x = dict(
            base,
            name="Solicitud",
            method=b.copy(),
            answers=(
                WARNING
                + "\n"
                + bank_info(b)
            ),
            amount=draft["amount"],
            status="Pendiente",
            fid=fid,
            mime=kind
        )

        x.update(
            photo=bool(photos),
            unique=f.get("file_unique_id") or fid
        )

        await register(
            s,
            x,
            ref,
            rates,
            rev
        )

        flows.pop(uid, None)

        return detail(x), menu

    # PRODUCTOS

    if a.startswith("lab:item:"):

        flows[uid] = draft = dict(
            pid=a[9:],
            answers=[],
            until=v.clock() + 300,
            rev=rev
        )

    b = draft

    check(
        b.get("pid") and b.get("rev") == rev,
        "Abre el producto de nuevo."
    )

    pid = b["pid"]

    check(
        re.fullmatch("[0-9]{1,19}", pid),
        "Producto inválido."
    )

    rows = await api(
        s,
        P,
        id="eq." + pid,
        active="eq.true",
        select=(
            "name_es,price,currency,stock,"
            "category_id,delivery_type"
        )
    )

    check(rows, "Producto no disponible.")

    p = rows[0]

    check(
        await api(
            s,
            C,
            id="eq." + str(p["category_id"]),
            active="eq.true",
            select="id"
        ),
        "Categoría no disponible."
    )

    stock = available(d, pid, p)

    check(stock > 0, "Agotado.")

    pack, low, high, qs = d.get(
        "rules", {}
    ).get(pid, [1, 1, 1, []])

    top = min(high, stock * pack)

    check(
        top >= low,
        "Stock inferior al mínimo."
    )

    # CANTIDADES

    if m and b.get("step") == "qty":

        if (
            not re.fullmatch("[0-9]{1,9}", t)
            or not low <= int(t) <= top
            or int(t) % pack
        ):
            return (
                f"Usa múltiplos de {pack} "
                f"entre {low} y {top}.",
                back
            )

        b["qty"] = int(t)

    elif m and b.get("step") == "answer":

        if not 1 <= len(t) <= 120:
            return "Escribe de 1 a 120 caracteres.", back

        b["answers"].append(t)

    if "qty" not in b and low != high:

        b["step"] = "qty"

        return (
            tr("Cantidad", "Quantity", "Quantidade")
            + f" ({low}–{top}, ×{pack})"
        ), back

    qty = b.get("qty", low)
    n = qty // pack

    check(qty <= top, "Stock insuficiente.")

    # PREGUNTAS

    answers = b["answers"]

    if len(answers) < len(qs):
        b["step"] = "answer"
        return qs[len(answers)], back

    # PRECIO TOTAL

    cost = convert(
        Decimal(str(p["price"])) * n,
        p["currency"],
        code,
        rates
    )

    check(cost > 0, "Precio inválido.")

    manual = p["delivery_type"] == "manual"

    x = dict(
        base,
        name=p["name_es"],
        product=pid,
        amount=str(cost),
        packs=n,
        qty=qty,
        answers="\n".join(
            f"{q} {r}"
            for q, r in zip(qs, answers)
        ),
        status=(
            "Por entregar"
            if manual
            else "Entregado"
        )
    )

    summary = (
        f"🛍️ {x['name']} × {qty}\n"
        f"{x['answers']}\n"
        f"📦 {n} × {p['price']} {p['currency']}\n"
        f"Stock: {stock}\n"
        f"🚚 {'Manual' if manual else 'Automática'}\n"
        f"💵 Total: {cost} {code}\n"
        f"💰 Saldo: {balance} {code}"
    )

    if cost > balance:

        draft = {}

        return (
            summary + "\n❌ Saldo insuficiente.",
            [
                ("➕ Solicitar saldo", "lab:view")
            ] + menu
        )

    # ENTREGA AUTOMÁTICA

    if not manual:

        queue = units(d, pid)

        msg = d.get(
            "auto_text", {}
        ).get(pid, "").strip()

        if queue is not None:
            msg = "\n".join(queue[:n])

        check(
            0 < len(msg) <= 1500,
            "Revisa la entrega o reduce la cantidad."
        )

        x["unique_mode"] = queue is not None
        x["delivery"] = msg

    # CONFIRMACIÓN

    token = "lab:ok:" + sha256(
        str(
            (pid, rev, summary, b["until"])
        ).encode()
    ).hexdigest()[:24]

    if not a.startswith("lab:ok:"):

        b["step"] = "confirm"

        return (
            summary
            + f"\n💰 Quedarán {balance-cost} {code}",
            [
                (
                    tr(
                        "✅ Confirmar",
                        "✅ Confirm",
                        "✅ Confirmar"
                    ),
                    token
                )
            ] + back
        )

    check(
        a == token
        and b["step"] == "confirm"
        and v.clock() < b["until"],
        "Confirmación vencida."
    )

    await register(
        s,
        x,
        ref,
        rates,
        rev,
        p
    )

    flows.pop(uid, None)

    if not manual:

        return (
            f"📦 {x['id']} · {x['status']}"
            f"\n💰 Saldo: {balance-cost} {code}"
            f"\n📦 Stock: {stock-n}"
        ), menu

    return (
        detail(x)
        + f"\n💰 Saldo: {balance-cost} {code}"
        + f"\n📦 Stock: {stock-n}"
    ), menu


# CONFIGURACIÓN DE COMPROBANTES

draft = {}

LIMIT = 5 * 1024 * 1024

TYPES = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "application/pdf": b"%PDF-"
}


def detail(x):

    return "\n".join(
        filter(
            None,
            [
                stamp(x),
                f"👤 Usuario: {x.get('user', '—')}",
                f"🆔 Telegram: {x.get('uid', '—')}",
                x["date"],
                (
                    x["name"] + " × "
                    + str(x.get("qty", 1))
                    if "product" in x
                    else "Solicitud"
                ),
                x.get("answers"),
                x.get("reason"),
                (
                    x.get("delivery")
                    if x["status"] == "Entregado"
                    else ""
                )
            ]
        )
    )


async def receipt(s, fid, kind):

    import os

    info = (
        await send(s, "getFile", file_id=fid)
    )["result"]

    path = info["file_path"]

    check(
        re.fullmatch(r"[\w./-]+", path)
        and ".." not in path,
        "Archivo inválido."
    )

    buf = bytearray()

    try:

        url = (
            "https://api.telegram.org/file/bot"
            + os.environ["BOT_TOKEN"]
            + "/"
            + path
        )

        async with s.get(
            url,
            allow_redirects=False,
            timeout=15
        ) as resp:

            check(
                resp.status == 200,
                "Archivo no disponible."
            )

            async for part in resp.content.iter_chunked(65536):

                buf.extend(part)

                check(
                    len(buf) <= LIMIT,
                    "Archivo demasiado grande."
                )

    except Exception:
        raise ValueError(
            "No se pudo abrir el comprobante."
        ) from None

    check(
        kind in TYPES and buf.startswith(TYPES[kind]),
        "Formato inválido."
    )

    return web.Response(
        body=bytes(buf),
        content_type=kind,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
            "Content-Disposition": "inline"
        }
    )


# PANEL DE PEDIDOS Y SOLICITUDES

async def panel(s, form, n):

    _, d = await combined(s)

    q = _product_query.get() or {}

    term = q.get("q", "")[:80].casefold()
    state = q.get("state", "")

    rows = [
        x for x in d["log"]
        if (not state or x["status"] == state)
        and term in detail(x).casefold()
    ]

    html = (
        f'<form><input type="hidden" '
        f'name="p" value="{PAGE}">'
    )

    html += field(
        "q",
        "Buscar pedido o solicitud",
        term
    )

    opts = [
        ("", "Todos")
    ] + [
        (z, z)
        for z in sorted(
            {x["status"] for x in d["log"]}
        )
    ]

    html += choose(
        "state",
        "Estado",
        opts,
        state
    )

    html += "<button>Buscar</button></form>"

    for x in rows[n*12:n*12+12]:

        def btn(title, op, content=""):
            return form(
                PAGE,
                x["id"],
                content,
                title,
                op
            )

        html += (
            "<article>"
            "<pre style='white-space:pre-wrap'>"
            + e(detail(x))
            + "</pre>"
        )

        if x.get("envio") in (
            "Pendiente de envío",
            "Error de envío"
        ):

            html += btn(
                "🔄 Reintentar envío",
                "retry"
            )

        if x.get("fid"):
            html += btn(
                "📎 Ver comprobante",
                "proof"
            )

        if x["status"] == "Pendiente":

            if x.get("fid"):
                html += btn(
                    "✅ Aprobar",
                    "yes"
                )

            html += btn(
                "❌ Rechazar",
                "no",
                field(
                    "delivery",
                    "Motivo",
                    "",
                    200
                )
            )

        if x["status"] == "Por entregar":

            html += btn(
                "📦 Entregar",
                "deliver",
                field(
                    "delivery",
                    "Mensaje",
                    "",
                    1500,
                    True
                )
            )

            html += btn(
                "Cancelar y devolver saldo",
                "refund",
                field(
                    "delivery",
                    "Motivo",
                    "",
                    200
                )
            )

        html += "</article>"

    for j, label in [
        (n-1, "Anterior"),
        (n+1, "Siguiente")
    ]:

        if 0 <= j*12 < len(rows):

            url = urlencode(
                dict(
                    p=PAGE,
                    n=j,
                    q=term,
                    state=state
                )
            )

            html += (
                f'<a href="?{e(url)}">'
                f'{label}</a> '
            )

    return html if rows else html + "Sin resultados."



async def decide(s, key, op, message=""):

    if key.startswith("D") and op == "retry":

        await enviar_pedido(s, key)

        return

    if key.startswith("D"):

        return await resolve(
            s,
            key,
            op,
            message
        )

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
# =====================================
# DRAKI STORE - AP SINCRONIZADO
# =====================================

flows = {}


async def rpc2(s, u, op, **a):

    r = await api(
        s,
        "rpc/ap_v2",
        "POST",
        {
            "u": u,
            "op": op,
            "a": a
        }
    )

    check(
        "error" not in r,
        r.get("error", "Error")
    )

    return r


async def records(s, uid=0):

    out = []

    result = await rpc2(
        s,
        uid,
        "rows"
    )

    for row in result["rows"] or []:

        x = dict(row["meta"] or {})

        amount, code = row["label"].split()

        state = {
            "pendiente": (
                "Por entregar"
                if row["pid"]
                else "Pendiente"
            ),
            "completado": "Entregado",
            "cancelado": "Cancelado",
            "aprobada": "Aprobada",
            "rechazada": "Rechazada"
        }[row["state"]]

        x.update(
            id="D" + str(row["id"]),
            uid=row["uid"],
            status=state,
            amount=amount,
            code=code,
            name=row["title"]
        )

        if row["pid"] and x.get("envio"):
            x["status"] = x["envio"]

        x.setdefault(
            "date",
            row["created"][:16]
        )

        if row["pid"]:
            x["product"] = str(row["pid"])

        x["day"] = datetime.fromisoformat(
            row["created"]
        ).astimezone(
            ZoneInfo("America/Costa_Rica")
        ).date()

        out.append(x)

    return out


# INVENTARIO COMPARTIDO

async def combined(s):

    rev, d = await read(s)

    rows = await records(s)

    for x in rows:

        if (
            "product" in x
            and x["status"] != "Cancelado"
        ):

            k = x["product"]

            d["used"][k] = (
                d["used"].get(k, 0)
                + x.get("packs", 1)
            )

    d["log"] = rows + d["log"]

    return rev, d


# NOTIFICACIONES

async def notify(s, dest, text, keys=None):

    from admin_settings import keyboard

    try:

        await send(
            s,
            "sendMessage",
            chat_id=dest,
            text=text[:4000],
            reply_markup=keyboard(
                keys or [
                    ("🏠 Inicio", "home")
                ]
            )
        )

    except RuntimeError:

        print(
            "Aviso fallido. Revisar historial.",
            flush=True
        )


# REGISTRAR PEDIDOS Y RECARGAS

async def register(s, x, ref, rates, rev, p=None):

    amount = Decimal(x["amount"])
    code = x["code"]

    extra = {}

    if p:

        x["kind"] = p["delivery_type"]

        extra = dict(
            price=str(p["price"]),
            code=p["currency"]
        )

        if x["kind"] == "automatic":
        
            x["envio"] = "Pendiente de envío"
            
            x["codes"] = (
                x["delivery"].splitlines()
                if x.get("unique_mode")
                else []
            )

    usd = (
        amount
        * Decimal(str(rates["USD"]["manual_rate"]))
        / Decimal(str(rates[code]["manual_rate"]))
    )

    r = await rpc2(
        s,
        x["uid"],
        "order" if p else "top",
        ref=str(ref),
        rev=rev,
        label=f"{amount} {code}",
        usd=str(usd),
        meta=x,
        **extra
    )

    x["id"] = "D" + str(r["id"])
    if p and x.get("envio"):

        x["status"] = await enviar_pedido(
            s,
            x["id"]
        )

    await notify(
        s,
        ADMIN_ID,
        detail(x),
        [
            ("📋 Gestionar", "pr:queue")
        ]
    )


# APROBAR, RECHAZAR Y ENTREGAR

async def resolve(s, key, op, message=""):

    x = next(
        (
            z for z in await records(s)
            if z["id"] == key
        ),
        None
    )

    check(
        x,
        "Registro inexistente."
    )

    if op == "proof" and x.get("fid"):

        return await receipt(
            s,
            x["fid"],
            x["mime"]
        )

    sale = "product" in x

    check(
        op in (
            ("deliver", "refund")
            if sale
            else ("yes", "no")
        ),
        "Acción inválida."
    )

    ok = op in ("deliver", "yes")

    note = message.strip()

    if op == "yes":

        check(
            x.get("fid"),
            "Falta comprobante. Rechazá la solicitud antigua y pedí otra."
        )

    else:

        check(
            0 < len(note) <= (
                1500 if ok else 200
            ),
            "Revisá el mensaje o motivo."
        )

    meta = (
        {"delivery": note}
        if ok
        else {"reason": note}
    )

    await rpc2(
        if op == "deliver":
        meta["envio"] = "Pendiente de envío"
        s,
        ADMIN_ID,
        "yes" if ok else "no",
        id=int(key[1:]),
        meta=meta
    )

    x.update(meta)

    x["status"] = {
        "yes": "Aprobada",
        "no": "Rechazada",
        "deliver": "Entregado",
        "refund": "Cancelado"
    }[op]

    if op == "deliver":

        x["status"] = await enviar_pedido(
            s,
            key
        )

    else:

        await notify(
            s,
            x["uid"],
            detail(x)
        )
    if x["uid"] != ADMIN_ID:

        await notify(
            s,
            ADMIN_ID,
            detail(x),
            [
                ("📋 Pendientes", "pr:queue")
            ]
        )


# SALDO EN PERFIL WEB

async def user_card(s, uid):

    b = await api(
        s,
        "rpc/demo_bot",
        "POST",
        {
            "u": uid,
            "op": "balance",
            "a": {}
        }
    )

    return (
        f'<p>🧪 Saldo base {e(b["balance"])} USD</p>'
        f'<a href="?p=lab_requests&q={int(uid)}">'
        'Movimientos</a>'
    )

# =====================================
# DRAKI STORE - MÉTODOS DE PRUEBA
# =====================================

WARNING = (
    "🧪 no envies comprobantes falsos "
    "ni datos personales."
)

BF = [
    ("name", "Método", 32),
    ("account", "Cuenta ficticia", 40),
    ("holder", "Titular ficticio", 48),
    ("ref", "Referencia", 35),
    ("minimum", "Mínimo", 16),
    ("currency", "Moneda", 6)
]


def banks(d):

    return d.setdefault(
        "demo_banks",
        {
            "note": (
                "Seleccioná tu método de recarga."
            ),

            "items": {

                "1": dict(
                    name="🟡 Binance",
                    account="DEMO-BIN",
                    holder="Usuario Demo",
                    ref="DEMO-B01",
                    minimum="10",
                    currency="MXN",
                    on=True
                ),

                "2": dict(
                    name="🏦 Transferencia SPEI",
                    account="DEMO-SPEI",
                    holder="Usuario Demo",
                    ref="DEMO-S01",
                    minimum="50",
                    currency="MXN",
                    on=True
                )
            }
        }
    )


def bank_info(b):

    return (
        f"{b['name']}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"💳 Cuenta: {b['account']}\n"
        f"👤 Titular: {b['holder']}\n"
        f"📝 Referencia: {b['ref']}\n"
        f"💰 Mínimo: {b['minimum']} "
        f"{b['currency']}"
    )


# GUARDAR MÉTODOS

async def bank_save(
    s,
    op,
    k,
    value,
    revision=None
):

    rev, d = await read(s)

    check(
        revision is None
        or revision == str(rev),
        "Actualizá el panel y volvé a intentar."
    )

    cfg = banks(d)

    items = cfg["items"]

    if op == "note":

        check(
            len(value) <= 400,
            "Máximo 400 caracteres."
        )

        cfg["note"] = value

    elif op == "edit":

        check(
            k == "0" or k in items,
            "Método inexistente."
        )

        check(
            len(value) == len(BF),
            "Completá los seis campos separados por |."
        )

        b = {}

        for (key, label, size), val in zip(
            BF, value
        ):

            val = val.strip()

            check(
                0 < len(val) <= size
                and "\n" not in val
                and "|" not in val,
                f"Revisá {label}. Máximo {size} caracteres."
            )

            b[key] = val

        code = b["currency"].upper()

        rate = (
            await rates_fn(s)
        ).get(code, {})

        check(
            rate.get("active")
            and rate.get("manual_rate"),
            "Activá la moneda y su tasa."
        )

        low = b["minimum"].replace(",", ".")

        check(
            re.fullmatch(
                r"[0-9]{1,10}(\.[0-9]+)?",
                low
            )
            and len(low.partition(".")[2])
            <= int(rate["decimals"])
            and Decimal(low) > 0,
            "Mínimo inválido."
        )

        b.update(
            minimum=low,
            currency=code,
            on=items.get(k, {}).get("on", True)
        )

        if k == "0":

            k = str(
                max(
                    [int(i) for i in items]
                    + [2, rev]
                ) + 1
            )

        items[k] = b

    else:

        check(
            k in items
            and op in ("on", "off", "delete"),
            "Método inválido."
        )

        if op == "delete":

            check(
                not items[k]["on"],
                "Primero desactivalo."
            )

            del items[k]

        else:

            items[k]["on"] = op == "on"

    await write(s, rev, d)


# EDITOR WEB

async def bank_html(s):

    rev, d = await read(s)

    cfg = banks(d)

    def button(k, op, label, body=""):

        return form(
            S,
            k,
            (
                f'<input type="hidden" '
                f'name="rev" value="{rev}">'
                + body
            ),
            label,
            "bank_" + op
        )

    html = button(
        "0",
        "note",
        "Guardar aviso",
        field(
            "note",
            "Aviso personalizable",
            cfg["note"],
            400,
            True
        )
    )

    for k, b in (
        list(cfg["items"].items())
        + [("0", {})]
    ):

        fields = "".join(
            field(
                key,
                label,
                b.get(key, ""),
                size
            )
            for key, label, size in BF
        )

        body = button(
            k,
            "edit",
            "Guardar cambios"
            if b else "Agregar método",
            fields
        )

        if b:

            if b["on"]:

                body += button(
                    k,
                    "off",
                    "Desactivar"
                )

            else:

                body += button(
                    k,
                    "on",
                    "Activar"
                )

                body += button(
                    k,
                    "delete",
                    "Eliminar método inactivo"
                )

        html += box(
            b.get("name", "➕ Agregar banco"),
            (
                "🟢 Activo"
                if b.get("on")
                else "🔴 Inactivo"
            ) if b else "Cuenta DEMO-...",
            body
        )

    return box(
        "💰 Solicitar saldo",
        WARNING,
        html
    )


# ADMINISTRACIÓN DESDE TELEGRAM

async def bank_admin(s, cmd, arg):

    ops = {
        "/activar": "on",
        "/pausar": "off",
        "/eliminar": "delete"
    }

    if cmd == "/aviso":

        await bank_save(
            s,
            "note",
            "0",
            arg.strip()
        )

    elif cmd == "/banco":

        k, *vals = arg.split("|")

        await bank_save(
            s,
            "edit",
            k.strip(),
            vals
        )

    elif cmd in ops:

        await bank_save(
            s,
            ops[cmd],
            arg.strip(),
            ""
        )

    cfg = banks((await read(s))[1])

    helptext = (
        "🏦 MÉTODOS DE RECARGA\n\n"
        + WARNING
        + "\n\n"
        + cfg["note"]
        + "\n\n/aviso Tu mensaje"
        + "\n/banco 0 | Banco Demo | DEMO-ABC | Nombre Demo | REF | 20 | MXN"
        + "\n\n0 agrega un método."
        + "\nUsá el ID para editar."
        + "\n/activar 1"
        + "\n/pausar 1"
        + "\n/eliminar 1"
    )

    await notify(
        s,
        ADMIN_ID,
        helptext
    )

    for k, b in cfg["items"].items():

        data = " | ".join(
            b[key]
            for key, _, _ in BF
        )

        await notify(
            s,
            ADMIN_ID,
            (
                "🟢 "
                if b["on"]
                else "🔴 "
            )
            + f"ID {k}\n/banco {k} | {data}"
        )


# IDENTIFICAR CAMBIOS EN MÉTODOS

def bank_tag(b):

    return sha256(
        str(
            [(k, b[k]) for k, _, _ in BF]
        ).encode()
    ).hexdigest()[:12]


# MENÚ DEL CLIENTE

def bank_menu(d, a, uid, rates):

    cfg = banks(d)

    items = cfg["items"]

    back = [
        ("⬅️ Métodos", "lab:view"),
        ("❌ Cancelar", "lab:cancel")
    ]

    if not a.startswith("lab:bank:"):

        keys = [
            (
                b["name"],
                f"lab:bank:show:{k}:{bank_tag(b)}"
            )
            for k, b in items.items()
            if b["on"]
        ]

        msg = (
            cfg["note"]
            if keys
            else "Sin métodos activos."
        )

        return (
            WARNING + "\n\n" + msg,
            keys + [
                ("⬅️ Mi saldo", "wallet")
            ]
        )

    parts = a.split(":")

    check(
        len(parts) == 5,
        "Volvé a elegir el método."
    )

    op, k, tag = parts[2:]

    b = items.get(k)

    check(
        b
        and b["on"]
        and tag == bank_tag(b),
        "Método actualizado. Usá /recargar."
    )

    check(
        rates.get(
            b["currency"], {}
        ).get("active"),
        "Moneda inactiva."
    )

    if op == "show":

        return (
            WARNING
            + "\n\n"
            + bank_info(b),
            [
                (
                    "YA TRANSFERÍ",
                    f"lab:bank:go:{k}:{tag}"
                )
            ] + back
        )

    check(
        op == "go",
        "Acción inválida."
    )

    flows[uid] = dict(
        step="bank",
        bank=k,
        method=b.copy(),
        until=v.clock() + 300
    )

    return (
        WARNING
        + f"\n\n{b['name']} · {b['currency']}\n"
        + "📎 Adjuntá una foto o PDF."
        + "\nMáximo 5 MB."
        + "\n\n💰 Escribí únicamente el monto "
        + "exacto en el pie del archivo."
        + "\n\nTambién podés enviar primero "
        + "el monto y después el archivo.",
        back
    )

# ==========================================
# DRAKI STORE - ENTREGAS Y PRIVACIDAD
# ==========================================

PRIVADO = (
    "🔒 PRIVACIDAD · DRAKI STORE\n\n"
    "Recopilamos tu ID, nombre, usuario e idioma "
    "de Telegram para gestionar tu cuenta.\n\n"
    "Guardamos tu moneda, movimientos, pedidos, "
    "respuestas, entregas y referencias a "
    "comprobantes en XXXXXXXX.\n\n"
    "Telegram procesa los mensajes y archivos. "
    "El bot funciona en XXXXXX.\n\n"
    "La administración puede consultar estos "
    "datos para atender tus solicitudes.\n\n"
    "No compartas contraseñas, documentos reales "
    "ni información bancaria sensible.\n\n"
    "Podés solicitar acceso o corrección de tus "
    "datos mediante Soporte y solicitar su "
    "eliminación mediante /borrar.\n\n"
    "La administración revisará tu solicitud "
    "y eliminará los datos innecesarios, salvo "
    "obligaciones de conservación.\n\n"
    "Esto no elimina automáticamente tu chat "
    "de Telegram."
)


async def control(s, i, accion, marca=""):

    r = await api(
        s,
        "rpc/draki_control",
        "POST",
        dict(
            p_id=i,
            accion=accion,
            marca=marca
        )
    )

    check(
        "error" not in r,
        r.get("error", "Error")
    )

    return r


async def enviar_pedido(s, k):

    import secrets

    check(
        re.fullmatch(r"D[0-9]+", k),
        "ID de pedido inválido."
    )

    i = int(k[1:])

    marca = secrets.token_hex(12)

    r = await control(
        s,
        i,
        "tomar",
        marca
    )

    estado = "Revisar envío"

    try:

        msg = await send(
            s,
            "sendMessage",
            chat_id=r["uid"],
            text=(
                f"📦 Entrega #{k}\n\n"
                + r["texto"]
            )
        )

        if (
            msg.get("ok")
            and (msg.get("result") or {}).get(
                "message_id"
            )
        ):
            estado = "Entregado"

    except RuntimeError as err:

        if re.fullmatch(
            r"sendMessage HTTP (400|403|429)",
            str(err)
        ):
            estado = "Error de envío"

    try:

        await control(
            s,
            i,
            estado,
            marca
        )

    except (RuntimeError, ValueError):

        estado = "Revisar envío"

    if estado != "Entregado":

        await notify(
            s,
            ADMIN_ID,
            f"⚠️ {k} · {estado}\n"
            "Consultá /envios."
        )

    return estado


async def ayuda(s, uid, cmd, arg):

    if cmd in ("/privacy", "/privacidad"):

        return await notify(
            s,
            uid,
            PRIVADO,
            [
                ("🎧 Soporte", "support"),
                ("🗑 Solicitar eliminación", "priv:ask"),
                ("🏠 Inicio", "home")
            ]
        )

    if cmd == "/borrar":

        return await notify(
            s,
            uid,
            "🗑 ¿Deseás solicitar la eliminación "
            "de tus datos?\n\n"
            "La administración revisará tu solicitud.",
            [
                ("✅ Confirmar", "priv:yes"),
                ("❌ Cancelar", "home")
            ]
        )

    if cmd == "priv:yes":

        r = await control(
            s,
            uid,
            "privacidad"
        )

        if r["nuevo"]:

            await notify(
                s,
                ADMIN_ID,
                "🔒 NUEVA SOLICITUD DE ELIMINACIÓN\n\n"
                f"🆔 Usuario: {uid}\n"
                "📋 Consultar: /borrados"
            )

        return await notify(
            s,
            uid,
            "✅ Solicitud registrada.\n\n"
            "Está pendiente de revisión. "
            "Tus datos todavía no fueron eliminados."
        )

    check(
        uid == ADMIN_ID,
        "Solo administrador."
    )

    if cmd == "/borrados":

        ids = (
            await control(s, 0, "solicitudes")
        )["lista"] or []

        return await notify(
            s,
            uid,
            "🔒 SOLICITUDES DE ELIMINACIÓN\n\n"
            + (
                "\n".join(map(str, ids))
                or "Sin solicitudes."
            )
        )

    if cmd == "/envios":

        rows = [
            x["id"] + " · " + x["status"]
            for x in await records(s)
            if x.get("envio")
            and x["envio"] != "Entregado"
        ]

        return await notify(
            s,
            uid,
            "📦 ENTREGAS POR REVISAR\n\n"
            + (
                "\n".join(rows[:50])
                or "✅ Sin incidencias."
            )
        )

    k = arg.strip().upper()

    check(
        re.fullmatch(r"D[0-9]+", k),
        "Ejemplo: /reintentar D12"
    )

    if cmd == "/reintentar":

        estado = await enviar_pedido(s, k)

    else:

        accion = (
            "confirmado"
            if cmd == "/recibido"
            else "reenviar"
        )

        await control(
            s,
            int(k[1:]),
            accion
        )

        estado = (
            "Confirmado"
            if accion == "confirmado"
            else "Habilitado para /reintentar " + k
        )

    await notify(
        s,
        uid,
        f"📦 {k} · {estado}"
    )
