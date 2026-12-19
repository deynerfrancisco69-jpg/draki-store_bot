import os
import time
import secrets
import hmac
import asyncio

from html import escape
from aiohttp import web

from admin_products import (
    api,
    ADMIN_ID
)

from admin_users import count_rows

from admin_settings import (
    config,
    save
)


# CONFIGURACIÓN

BASE = os.environ[
    "RENDER_EXTERNAL_URL"
].strip().rstrip("/")

USER = os.getenv(
    "PANEL_USER",
    "Admin S"
).strip()

PASS = os.getenv(
    "PANEL_PASSWORD",
    ""
)

COOKIE = "__Host-draki"

sessions = {}
failures = []

otp = ("", 0)

clock = time.monotonic


# SECCIONES

pages = {
    "home": "📊 Resumen",
    "products": "🛍️ Productos",
    "categories": "📂 Categorías",
    "profiles": "👥 Usuarios",
    "test_orders": "📦 Pedidos",
    "api_integrations": "🔌 APIs",
    "shop": "⚙️ Tienda"
}


# PROTECCIÓN HTML

def esc(x):
    return escape(
        str(x if x is not None else "—")
    )


def same(a, b):
    return hmac.compare_digest(
        a.encode(),
        b.encode()
    )


# ACCESO MEDIANTE TELEGRAM

async def issue(s, tg):
    global otp

    code = secrets.token_hex(6)

    otp = (
        code,
        clock() + 180
    )

    await tg(
        s,
        "sendMessage",
        chat_id=ADMIN_ID,
        text=(
            "🐉 DRAKI STORE\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "🔐 ACCESO ADMINISTRATIVO\n\n"
            f"🌐 {BASE}/admin\n\n"
            f"🔑 Código: {code}\n\n"
            "⏳ Válido durante 3 minutos.\n"
            "⚠️ No compartas este código."
        ),
        disable_web_page_preview=True
    )


# DISEÑO WEB

CSS = """
*{
    box-sizing:border-box;
}

body{
    margin:0;
    background:
    radial-gradient(
        ellipse at top right,
        #0c2743,
        transparent 60%
    ),
    #080d18;

    color:#eef6ff;
    font:15px system-ui;
    min-height:100vh;
}

main{
    max-width:1200px;
    margin:auto;
    padding:24px;
}

header,.row{
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:10px;
}

header{
    margin-bottom:26px;
    letter-spacing:2px;
}

header b{
    font-size:20px;
    text-shadow:0 0 20px #38bdf855;
}

b,small{
    color:#62dcff;
}

nav a,button,.link{
    display:block;
    text-decoration:none;
    padding:12px 15px;
    color:#c2d3ed;
    border:0;
    border-radius:11px;
    background:#162439;
    font:inherit;
    cursor:pointer;
    transition:0.2s;
}

nav a{
    margin-bottom:6px;
    background:transparent;
}

.active,nav a:hover,button:hover{
    background:#174361;
    color:#8eeaff;
}

.layout{
    display:grid;
    grid-template-columns:210px 1fr;
    gap:26px;
}

section{
    min-width:0;
}

article,nav,.row{
    background:#101b2ef5;
    border:1px solid #223752;
    padding:18px;
    border-radius:16px;
}

nav{
    align-self:start;
    padding:10px;
}

.row{
    margin:9px 0;
    overflow-wrap:anywhere;
}

.row>div{
    min-width:0;
}

.row button{
    font-size:13px;
}

.cards{
    display:grid;
    grid-template-columns:repeat(2,1fr);
    gap:12px;
}

.cards article{
    background:
    linear-gradient(
        145deg,
        #14283f,
        #101827
    );
    transition:.2s;
}

.cards article:hover{
    border-color:#38bdf8;
    transform:translateY(-2px);
}

strong{
    display:block;
    font-size:34px;
    margin-top:8px;
    color:#7dd3fc;
}

h1{
    margin:0 0 22px;
    font-size:26px;
}

h2{
    font-size:17px;
    margin-top:25px;
}

small{
    display:block;
    margin-top:6px;
    letter-spacing:.5px;
}

input,textarea{
    color:white;
    background:#080f1c;
    border:1px solid #334b66;
    border-radius:10px;
    padding:13px;
    font:inherit;
    width:100%;
    margin:7px 0 15px;
}

input:focus,textarea:focus{
    outline:2px solid #38bdf8;
}

.primary{
    background:#5ddaff;
    color:#041826;
    font-weight:700;
    width:100%;
}

.primary:hover{
    background:#94e7ff;
    color:#041826;
}

.login{
    max-width:430px;
    margin:5vh auto;
    padding:26px;
    box-shadow:0 0 50px #0284c71a;
}

.login b{
    font-size:24px;
    letter-spacing:2px;
}

p{
    color:#b6c8e2;
    line-height:1.6;
}

details{
    margin-top:24px;
}

summary{
    cursor:pointer;
    color:#6fdfff;
    margin-bottom:15px;
}

@media(max-width:740px){

    main{
        padding:14px;
    }

    .layout{
        display:block;
    }

    nav{
        display:grid;
        grid-template-columns:1fr 1fr;
        margin-bottom:22px;
    }

    nav a{
        padding:9px;
        margin:0;
    }

    .row{
        padding:12px;
    }

    header{
        font-size:13px;
    }

    header b{
        font-size:16px;
    }

    article{
        padding:14px;
    }

    strong{
        font-size:28px;
    }

    h1{
        font-size:23px;
    }
}
"""


# ESTRUCTURA HTML

def page(body):
    doc = f"""
    <!doctype html>
    <html lang="es">

    <head>

        <meta charset="utf-8">

        <meta
        name="viewport"
        content="width=device-width,initial-scale=1">

        <title>
            Draki Store | Admin
        </title>

        <style>
            {CSS}
        </style>

    </head>

    <body>

        <main>
            {body}
        </main>

    </body>

    </html>
    """

    return web.Response(
        text=doc,
        content_type="text/html",
        headers={
            "Cache-Control": "no-store",

            "Referrer-Policy":
                "same-origin",

            "Content-Security-Policy": (
                "default-src 'none'; "
                "style-src 'unsafe-inline'; "
                "form-action 'self'; "
                "base-uri 'none'; "
                "frame-ancestors 'none'"
            ),

            "X-Content-Type-Options":
                "nosniff"
        }
    )


# PÁGINA DE INICIO DE SESIÓN

def login(msg=""):
    return page(f"""

    <article class="login">

        <b>🐉 DRAKI STORE</b>

        <h2>
            Panel de administración
        </h2>

        <p>{esc(msg)}</p>

        <form method="post" action="/admin">

            <label>
                Usuario

                <input
                    name="user"
                    autocomplete="username"
                    placeholder="Usuario administrativo"
                    required>
            </label>

            <label>
                Contraseña

                <input
                    type="password"
                    name="pw"
                    autocomplete="current-password"
                    placeholder="Tu contraseña"
                    required>
            </label>

            <button
                class="primary"
                name="act"
                value="password">

                Iniciar sesión

            </button>

        </form>

        <details>

            <summary>
                ✈️ Entrar con Telegram
            </summary>

            <p>
                Envía /panel al bot en privado
                y pega el código aquí.
            </p>

            <form method="post" action="/admin">

                <input
                    name="otp"
                    aria-label="Código"
                    autocomplete="one-time-code"
                    placeholder="Código de acceso"
                    required
                    maxlength="12">

                <button
                    class="primary"
                    name="act"
                    value="telegram">

                    Validar código

                </button>

            </form>

        </details>

    </article>

    """)


# BOTONES

def button(action, label):
    return (
        '<form method="post" action="/admin">'
        f'<button name="act" value="{esc(action)}">'
        f'{esc(label)}</button></form>'
    )


def redirect(p="home"):
    return web.HTTPSeeOther(
        location="/admin?p=" + p
    )


# AUTENTICACIÓN

def authenticate(d):
    global otp

    now = clock()

    failures[:] = [
        x for x in failures
        if now - x < 60
    ]

    if len(failures) >= 8:
        return login(
            "Demasiados intentos. "
            "Espera un minuto."
        )

    if d["act"] == "telegram":

        ok = (
            now < otp[1]
            and same(
                d.get("otp", "").strip(),
                otp[0]
            )
        )

        if ok:
            otp = ("", 0)

    else:
        ok = (
            len(PASS) >= 16
            and same(
                d.get("user", ""),
                USER
            )
            and same(
                d.get("pw", ""),
                PASS
            )
        )

    if not ok:
        failures.append(now)

        return login(
            "Acceso rechazado. "
            "Revisa tus datos o pide otro código."
        )

    sid = secrets.token_urlsafe(32)

    sessions.clear()

    sessions[sid] = now + 1800

    response = redirect()

    response.set_cookie(
        COOKIE,
        sid,
        secure=True,
        httponly=True,
        samesite="Strict",
        path="/",
        max_age=1800
    )

    return response


# COLUMNAS VISIBLES

FIELDS = {
    "products": (
        "id,name_es,price,currency,stock,active"
    ),

    "categories": (
        "id,name_es,active"
    ),

    "profiles": (
        "id,username,telegram_id,blocked"
    ),

    "test_orders": (
        "id,product_name,status"
    ),

    "api_integrations": (
        "code,name,enabled,last_result"
    )
}


# MOSTRAR REGISTROS

def item(p, r):

    action = ""

    if p in ["products", "categories"]:

        name = r["name_es"]

        detail = (
            "🟢 Visible"
            if r["active"]
            else "🔴 Oculto"
        )

        if p == "products":
            detail += (
                f" · {r['price']} "
                f"{r['currency']}"
                f" · Stock {r['stock']}"
            )

        action = button(
            f"{p}:{r['id']}:{int(not r['active'])}",
            "Ocultar" if r["active"] else "Mostrar"
        )

    elif p == "profiles":

        name = (
            "@" + r["username"]
            if r["username"]
            else "Sin usuario"
        )

        detail = (
            str(r["telegram_id"])
            + (
                " · 🚫 Bloqueado"
                if r["blocked"]
                else " · 🟢 Habilitado"
            )
        )

    elif p == "test_orders":

        name = (
            f"#{r['id']} · "
            f"{r['product_name']}"
        )

        statuses = {
            "pending": "🕐 Pendiente",
            "delivered": "✅ Entregado",
            "cancelled": "❌ Cancelado"
        }

        detail = statuses.get(
            r["status"],
            r["status"]
        )

    else:

        name = r["name"]

        detail = (
            (
                "🟢 ON"
                if r["enabled"]
                else "⚪ OFF"
            )
            + " · "
            + (
                r["last_result"]
                or "Sin prueba"
            )
        )

    return (
        '<div class="row">'
        '<div>'
        f'{esc(name)}'
        f'<small>{esc(detail)}</small>'
        '</div>'
        f'{action}'
        '</div>'
    )


# DASHBOARD PRINCIPAL

async def dashboard(s, p, n):

    if p == "home":

        values = await asyncio.gather(
            *(
                count_rows(s, k)
                for k in (
                    "profiles",
                    "products",
                    "categories",
                    "test_orders"
                )
            )
        )

        titles = [
            "👥 Usuarios",
            "🛍️ Productos",
            "📂 Categorías",
            "📦 Pedidos de prueba"
        ]

        body = '<div class="cards">'

        for title, value in zip(
            titles,
            values
        ):
            body += (
                '<article>'
                f'{title}'
                f'<strong>{value}</strong>'
                '</article>'
            )

        body += '</div>'

        orders = await api(
            s,
            "test_orders",
            select=FIELDS["test_orders"],
            order="id.desc",
            limit="5"
        )

        body += (
            "<h2>Últimos pedidos de prueba</h2>"
        )

        body += (
            "".join(
                item("test_orders", r)
                for r in orders
            )
            or "<p>Sin pedidos.</p>"
        )


    # CONFIGURACIÓN GENERAL

    elif p == "shop":

        c = await config(s)

        state = (
            "🔴 Activo"
            if c["maintenance"]
            else "🟢 Apagado"
        )

        body = f"""

        <article>

            <form method="post" action="/admin">

                Nombre de la tienda

                <input
                    name="name"
                    maxlength="45"
                    required
                    value="{esc(c['store_name'])}">

                Bienvenida en español

                <textarea
                    name="welcome"
                    rows="4"
                    maxlength="1500"
                    required>{esc(c['welcome_es'] or '')}</textarea>

                <button
                    class="primary"
                    name="act"
                    value="save">

                    Guardar cambios

                </button>

            </form>

            <h2>
                Mantenimiento · {state}
            </h2>

        """

        body += button(
            "maint:"
            + str(int(not c["maintenance"])),
            (
                "Apagar mantenimiento"
                if c["maintenance"]
                else "Activar mantenimiento"
            )
        )

        body += "</article>"


    # RESTO DE SECCIONES

    else:

        order = (
            "code.asc"
            if p == "api_integrations"
            else "id.desc"
        )

        rows = await api(
            s,
            p,
            select=FIELDS[p],
            order=order,
            limit="13",
            offset=str(12 * n)
        )

        body = (
            "".join(
                item(p, x)
                for x in rows[:12]
            )
            or "<p>Sin registros.</p>"
        )

        if n:
            body += (
                f'<a class="link" '
                f'href="?p={p}&n={n-1}">'
                '← Anterior</a>'
            )

        if len(rows) > 12:
            body += (
                f'<a class="link" '
                f'href="?p={p}&n={n+1}">'
                'Siguiente →</a>'
            )


    # NAVEGACIÓN

    links = ""

    for k, v in pages.items():

        active = (
            "active"
            if k == p
            else ""
        )

        links += (
            f'<a class="{active}" '
            f'href="?p={k}">{v}</a>'
        )

    return page(f"""

    <header>

        <b>🐉 DRAKI STORE</b>

        {button("logout", "Salir")}

    </header>

    <div class="layout">

        <nav>

            {links}

        </nav>

        <section>

            <small>
                👑 {esc(USER)}
            </small>

            <h1>
                {pages[p]}
            </h1>

            {body}

        </section>

    </div>

    """)


# PROCESAMIENTO DE SOLICITUDES

async def process(req, s):

    sid = req.cookies.get(
        COOKIE,
        ""
    )

    if req.method == "POST":

        if (
            req.headers.get("Origin") != BASE
            or req.content_type
            != "application/x-www-form-urlencoded"
        ):
            raise web.HTTPForbidden()

        d = await req.post()

        act = d.get("act", "")

        if act in [
            "password",
            "telegram"
        ]:
            return authenticate(d)


    # COMPROBAR SESIÓN

    if sessions.get(sid, 0) <= clock():
        return login()


    # ACCIONES PRIVADAS

    if req.method == "POST":

        # CERRAR SESIÓN

        if act == "logout":

            sessions.pop(sid, None)

            response = redirect()

            response.set_cookie(
                COOKIE,
                "",
                max_age=0,
                path="/",
                secure=True,
                httponly=True,
                samesite="Strict"
            )

            return response


        # GUARDAR CONFIGURACIÓN

        if act == "save":

            name = d.get(
                "name",
                ""
            ).strip()

            welcome = d.get(
                "welcome",
                ""
            ).strip()

            if not (
                1 <= len(name) <= 45
                and 1 <= len(welcome) <= 1500
            ):
                raise web.HTTPBadRequest()

            await save(
                s,
                {
                    "store_name": name,
                    "welcome_es": welcome
                }
            )

            return redirect("shop")


        # MANTENIMIENTO

        if act in [
            "maint:0",
            "maint:1"
        ]:

            await save(
                s,
                {
                    "maintenance":
                    act == "maint:1"
                }
            )

            return redirect("shop")


        # ACTIVAR Y DESACTIVAR PRODUCTOS

        parts = act.split(":")

        if (
            len(parts) == 3
            and parts[0] in (
                "products",
                "categories"
            )
            and parts[1].isdigit()
            and parts[2] in ("0", "1")
        ):

            rows = await api(
                s,
                parts[0],
                "PATCH",
                {
                    "active": parts[2] == "1"
                },
                id="eq." + parts[1]
            )

            if not rows:
                raise web.HTTPNotFound()

            return redirect(parts[0])

        raise web.HTTPBadRequest()


    # PÁGINAS PERMITIDAS

    p = req.query.get(
        "p",
        "home"
    )

    num = req.query.get(
        "n",
        "0"
    )

    if (
        p not in pages
        or not num.isascii()
        or not num.isdigit()
        or len(num) > 5
    ):
        raise web.HTTPBadRequest()

    return await dashboard(
        s,
        p,
        int(num)
    )


# INSTALAR PANEL WEB

def install(app, key):

    async def handler(req):

        try:
            return await process(
                req,
                req.app[key]
            )

        except RuntimeError:

            return web.Response(
                status=503,
                text=(
                    "No se pudo consultar Supabase. "
                    "Vuelve a cargar el panel."
                )
            )

    app.router.add_get(
        "/admin",
        handler
    )

    app.router.add_post(
        "/admin",
        handler
    )
