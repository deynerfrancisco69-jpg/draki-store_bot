import os
import re
import time

from decimal import Decimal
from aiohttp import BasicAuth

from admin_products import (
    api,
    ADMIN_ID
)

from admin_users import (
    now_utc,
    format_date
)


# INTEGRACIONES

NAMES = {
    "tg": "Telegram",
    "db": "Supabase",
    "cloud": "Cloudinary",
    "fx": "Frankfurter",
    "cf": "Turnstile",
    "lt": "LibreTranslate",
    "dc": "Discord",
    "mail": "Resend"
}


# VARIABLES PRIVADAS DE RENDER

KEYS = {
    "tg": "BOT_TOKEN",

    "db": "SUPABASE_URL SUPABASE_KEY",

    "cloud": (
        "CLOUDINARY_CLOUD_NAME "
        "CLOUDINARY_API_KEY "
        "CLOUDINARY_API_SECRET"
    ),

    "fx": "",

    "cf": (
        "TURNSTILE_SITE_KEY "
        "TURNSTILE_SECRET_KEY"
    ),

    "lt": "LIBRETRANSLATE_URL",

    "dc": "DISCORD_WEBHOOK_URL",

    "mail": "RESEND_API_KEY"
}


# DESCRIPCIONES

SCOPE = {
    "tg": (
        "Identidad y conexión del bot."
    ),

    "db": (
        "Conexión con la base de datos."
    ),

    "cloud": (
        "Prueba autenticada de Cloudinary. "
        "Sin subir imágenes."
    ),

    "fx": (
        "ON utiliza tasas automáticas en pantalla.\n"
        "OFF recupera tus tasas manuales."
    ),

    "cf": (
        "Verifica las variables configuradas. "
        "La validación real requiere el panel web."
    ),

    "lt": (
        "Consulta los idiomas disponibles. "
        "No verifica traducciones ni claves."
    ),

    "dc": (
        "Comprueba el webhook "
        "sin enviar mensajes."
    ),

    "mail": (
        "Consulta dominios de Resend. "
        "Una clave de solo envío puede dar 403."
    )
}


ESSENTIAL = {"tg", "db"}

BACK = [
    ("⬅️ APIs", "api:menu"),
    ("⚙️ Admin", "admin")
]


# MEMORIA TEMPORAL DE CAMBIOS

cache = {}
until = 0


# LEER VARIABLES

def env(k):
    return os.getenv(k, "").strip()


def missing(k):
    return [
        x
        for x in KEYS[k].split()
        if not env(x)
    ]


# LEER CONFIGURACIÓN

async def read(s, k):
    rows = await api(
        s,
        "api_integrations",
        code="eq." + k,
        limit="1"
    )

    return rows[0]


# SOLICITUDES EXTERNAS

async def fetch(s, url, **kw):
    async with s.get(
        url,
        timeout=5,
        allow_redirects=False,
        **kw
    ) as r:

        if r.status != 200:
            raise ValueError(
                "HTTP " + str(r.status)
            )

        return await r.json()


# FRANKFURTER

async def rates(s, force=False):
    global cache, until

    if (
        not force
        and time.monotonic() < until
    ):
        return cache

    try:
        data = await fetch(
            s,
            "https://api.frankfurter.dev/v2/rates?base=USD"
        )

        fresh = {}

        for row in data:
            value = Decimal(
                str(row["rate"])
            )

            if (
                row["base"].upper() == "USD"
                and value.is_finite()
                and value > 0
            ):
                fresh[
                    row["quote"].upper()
                ] = str(value)

        if not fresh:
            raise ValueError()

        cache = fresh

        # CONSULTAR COMO MÁXIMO CADA HORA
        until = time.monotonic() + 3600

    except Exception:
        cache = {}

        # REINTENTAR DESPUÉS DE DOS MINUTOS
        until = time.monotonic() + 120

    return cache


# TASAS AUTOMÁTICAS Y MANUALES

async def display_rates(s, original):
    rows = await original(s)

    try:
        settings = await read(s, "fx")

        if not settings["enabled"]:
            return rows

        live = await rates(s)

        return {
            code: (
                dict(
                    row,
                    manual_rate=live[code]
                )
                if (
                    code != "USD"
                    and code in live
                    and row["active"]
                )
                else row
            )
            for code, row in rows.items()
        }

    except Exception:
        return rows


# PRUEBAS DE CONEXIÓN

async def probe(s, k):

    if missing(k):
        return "⚠️ Faltan variables"

    try:

        # TELEGRAM

        if k == "tg":
            data = await fetch(
                s,
                "https://api.telegram.org/bot"
                + env("BOT_TOKEN")
                + "/getMe"
            )

            ok = (
                data.get("ok")
                and data["result"]["is_bot"]
            )


        # SUPABASE

        elif k == "db":
            await api(
                s,
                "profiles",
                select="id",
                limit="1"
            )

            ok = True


        # FRANKFURTER

        elif k == "fx":
            data = await rates(
                s,
                True
            )

            if data:
                return (
                    f"✅ {len(data)} tasas recibidas"
                )

            return "❌ Sin tasas disponibles"


        # CLOUDFLARE TURNSTILE

        elif k == "cf":
            return (
                "🟡 Variables presentes. "
                "Pendiente de validación web."
            )


        # CLOUDINARY

        elif k == "cloud":
            name = env(
                "CLOUDINARY_CLOUD_NAME"
            )

            if not re.fullmatch(
                r"[A-Za-z0-9_-]+",
                name
            ):
                return "Nombre de nube inválido"

            auth = BasicAuth(
                env("CLOUDINARY_API_KEY"),
                env("CLOUDINARY_API_SECRET")
            )

            data = await fetch(
                s,
                "https://api.cloudinary.com/v1_1/"
                + name
                + "/ping",
                auth=auth
            )

            ok = data.get("status") == "ok"


        # DISCORD

        elif k == "dc":
            url = env("DISCORD_WEBHOOK_URL")

            if not re.fullmatch(
                r"https://discord\.com/api/webhooks/[0-9]+/[A-Za-z0-9._-]+",
                url
            ):
                return "URL de webhook inválida"

            data = await fetch(s, url)

            ok = bool(
                data.get("id")
            )


        # LIBRETRANSLATE

        elif k == "lt":
            url = env(
                "LIBRETRANSLATE_URL"
            ).rstrip("/")

            if not re.fullmatch(
                r"https://[a-zA-Z0-9.-]+",
                url
            ):
                return "URL HTTPS inválida"

            data = await fetch(
                s,
                url + "/languages"
            )

            ok = (
                isinstance(data, list)
                and bool(data)
                and "code" in data[0]
            )


        # RESEND

        elif k == "mail":
            data = await fetch(
                s,
                "https://api.resend.com/domains?limit=1",
                headers={
                    "Authorization": (
                        "Bearer "
                        + env("RESEND_API_KEY")
                    )
                }
            )

            ok = isinstance(
                data.get("data"),
                list
            )

        else:
            return "No disponible"

        if ok:
            return "✅ Prueba correcta"

        return "⚠️ Respuesta inesperada"

    except Exception as e:

        if re.fullmatch(
            r"HTTP [0-9]{3}",
            str(e)
        ):
            return "⚠️ " + str(e)

        return "❌ Error de conexión o formato"


# PANEL DE ADMINISTRACIÓN

async def panel(s, user, action):

    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []


    # MENÚ PRINCIPAL

    if action in [
        "a:8",
        "api:menu"
    ]:
        rows = await api(
            s,
            "api_integrations"
        )

        enabled = {
            row["code"]
            for row in rows
            if row["enabled"]
        }

        buttons = []

        for k, name in NAMES.items():

            if k in ESSENTIAL:
                icon = "🔒"

            elif k in enabled:
                icon = "🟢"

            else:
                icon = "⚪"

            buttons.append(
                (
                    icon + " " + name,
                    "api:view:" + k
                )
            )

        text = (
            "🐉 DRAKI ADMIN\n\n"
            "🔌 CENTRO DE INTEGRACIONES\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"📦 APIs registradas: {len(rows)}\n"
            f"🟢 Habilitadas: {len(enabled)}\n"
            f"⚪ Desactivadas: "
            f"{len(rows)-len(enabled)}\n\n"
            "🔒 Esencial\n"
            "🟢 Habilitada\n"
            "⚪ Desactivada\n\n"
            "Selecciona una integración."
        )

        return (
            text,
            buttons + [
                ("⚙️ Admin", "admin"),
                ("🏠 Inicio", "home")
            ]
        )


    # ACCIONES DE API

    _, cmd, k = action.split(":")

    if k not in NAMES:
        return "❌ API desconocida.", BACK

    back = [
        ("⬅️ Ficha", "api:view:" + k),
        ("🔌 APIs", "api:menu")
    ]


    # HISTORIAL

    if cmd == "log":
        rows = await api(
            s,
            "api_activity_logs",
            code="eq." + k,
            order="id.desc",
            limit="10"
        )

        lines = [
            format_date(row["created_at"])
            + " · "
            + row["event"]
            for row in rows
        ]

        return (
            "📜 HISTORIAL DE API\n"
            "━━━━━━━━━━━━━━━━\n\n"
            + NAMES[k]
            + "\n\n"
            + (
                "\n\n".join(lines)
                or "Sin actividad."
            ),
            back
        )


    row = await read(s, k)

    patch = {}


    # ENCENDER Y APAGAR

    if (
        cmd in ["on", "off"]
        and k not in ESSENTIAL
    ):

        if cmd == "on" and missing(k):
            return (
                "⚠️ CONFIGURACIÓN PENDIENTE\n\n"
                "Falta agregar en Render:\n\n"
                + "\n".join(missing(k)),
                back
            )

        if cmd == "on" and k == "fx":
            if not await rates(s, True):
                return (
                    "❌ No se recibieron tasas.\n\n"
                    "Se mantiene el modo anterior.",
                    back
                )

        patch["enabled"] = cmd == "on"


    # PROBAR API

    if cmd == "test":
        patch.update(
            last_result=await probe(s, k),
            checked_at=now_utc()
        )


    # GUARDAR CAMBIOS

    if patch:
        rows = await api(
            s,
            "api_integrations",
            "PATCH",
            patch,
            code="eq." + k
        )

        row = rows[0]


    # FICHA DE API

    state = (
        "🟢 ON"
        if row["enabled"]
        else "⚪ OFF"
    )

    info = (
        "🔌 " + NAMES[k]
        + "\n━━━━━━━━━━━━━━━━\n\n"
        + "📌 Estado: " + state
        + "\n\n"
        + SCOPE[k]
    )

    info += (
        "\n\n🔐 Variables en Render\n\n"
        + (
            "\n".join(
                (
                    "✅ "
                    if env(x)
                    else "⚪ "
                ) + x
                for x in KEYS[k].split()
            )
            or "No requiere clave."
        )
    )

    info += (
        "\n\n🕐 Última prueba:\n"
        + format_date(row["checked_at"])
    )

    info += (
        "\n\n📊 Resultado:\n"
        + (
            row["last_result"]
            or "Sin probar"
        )
    )

    buttons = [
        ("🧪 Probar", "api:test:" + k),
        ("📜 Historial", "api:log:" + k)
    ]

    if k not in ESSENTIAL:

        if row["enabled"]:
            buttons.append(
                (
                    "🔴 Apagar",
                    "api:off:" + k
                )
            )

        else:
            buttons.append(
                (
                    "🟢 Encender",
                    "api:on:" + k
                )
            )

    return info, buttons + BACK
