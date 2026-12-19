import re

from urllib.parse import quote

from admin_products import (
    api,
    save_state,
    get_state,
    clear_state,
    ADMIN_ID
)

from admin_users import now_utc


# CAMPOS EDITABLES

FIELDS = {
    "store_name": "Nombre",
    "whatsapp": "WhatsApp",
    "telegram_support": "Telegram",
    "welcome": "Bienvenida",
    "about": "Sobre nosotros",
    "terms": "Términos",
    "support": "Mensaje de soporte",
    "schedule": "Horario",
    "maintenance": "Aviso de mantenimiento"
}

SIMPLE = {
    "store_name",
    "whatsapp",
    "telegram_support"
}


# IDIOMAS

LANGS = {
    "es": "🇪🇸 Español",
    "en": "🇺🇸 English",
    "pt": "🇧🇷 Português"
}

LABELS = {
    "es": (
        "Inicio",
        "Soporte",
        "Sobre nosotros",
        "Términos",
        "Horario",
        "Sin configurar",
        "Idioma",
        "El enlace incluye tu usuario e ID. "
        "Revisa el borrador antes de enviarlo."
    ),

    "en": (
        "Home",
        "Support",
        "About us",
        "Terms",
        "Hours",
        "Not configured",
        "Language",
        "The link includes your username and ID. "
        "Review the draft before sending."
    ),

    "pt": (
        "Início",
        "Suporte",
        "Sobre nós",
        "Termos",
        "Horário",
        "Não configurado",
        "Idioma",
        "O link inclui seu usuário e ID. "
        "Confira o rascunho antes de enviar."
    )
}


# BOTONES DE NAVEGACIÓN

BACK = [
    ("⚙️ Configuración", "s:menu"),
    ("🏠 Inicio", "home")
]


# OBTENER CONFIGURACIÓN

async def config(s):
    rows = await api(
        s,
        "store_config",
        id="eq.1"
    )

    if not rows:
        raise RuntimeError(
            "Falta store_config id 1"
        )

    return rows[0]


# GUARDAR CONFIGURACIÓN

async def save(s, changes):
    rows = await api(
        s,
        "store_config",
        "PATCH",
        dict(
            changes,
            updated_at=now_utc()
        ),
        id="eq.1"
    )

    if not rows:
        raise RuntimeError(
            "No se guardó la configuración"
        )

    return rows[0]


# BOTONES CON ENLACES EXTERNOS

def keyboard(items):
    buttons = []

    for label, value in items:

        if value.startswith(
            (
                "https://wa.me/",
                "https://t.me/"
            )
        ):
            key = "url"

        else:
            key = "callback_data"

        buttons.append(
            {
                "text": label,
                key: value
            }
        )

    return {
        "inline_keyboard": [
            buttons[i:i+2]
            for i in range(
                0,
                len(buttons),
                2
            )
        ]
    }


# MENÚ ADMINISTRATIVO

def menu(c):
    status = (
        "🔴 Activo"
        if c["maintenance"]
        else "🟢 Inactivo"
    )

    return (
        "🐉 DRAKI ADMIN\n\n"
        "⚙️ CONFIGURACIÓN GENERAL\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"🏪 Tienda: {c['store_name']}\n"
        f"🛠 Mantenimiento: {status}\n\n"
        "Selecciona una opción.",
        [
            ("🏪 Nombre", "s:edit:store_name"),
            ("👋 Bienvenida", "s:edit:welcome"),

            ("📖 Sobre nosotros", "s:edit:about"),
            ("📄 Términos", "s:edit:terms"),

            ("🕐 Horario", "s:edit:schedule"),
            ("🎧 Soporte", "s:contacts"),

            ("📝 Aviso mantenimiento", "s:edit:maintenance"),
            ("🛠 Mantenimiento", "s:ask"),

            ("⚙️ Admin", "admin"),
            ("🏠 Inicio", "home")
        ]
    )


# PANTALLAS DE CLIENTES

def public(c, user, lang, action):
    t = LABELS[lang]

    def read(key):
        return (
            c.get(key + "_" + lang)
            or c.get(key + "_es")
            or t[5]
        )

    home = (
        "🏠 " + t[0],
        "home"
    )


    # MANTENIMIENTO

    if action == "closed":
        return (
            "🛠 " + c["store_name"]
            + "\n\n"
            + read("maintenance"),
            [
                ("🌐 " + t[6], "lang"),
                ("🎧 " + t[1], "support")
            ]
        )


    # SOBRE NOSOTROS

    if action == "about":
        return (
            "🏪 " + c["store_name"]
            + "\n━━━━━━━━━━━━━━━━\n\n"
            + read("about"),
            [
                ("📄 " + t[3], "terms"),
                ("🕐 " + t[4], "hours"),

                ("🎧 " + t[1], "support"),
                home
            ]
        )


    # TÉRMINOS Y HORARIOS

    if action in ["terms", "hours"]:

        if action == "terms":
            key = "terms"
            title = t[3]

        else:
            key = "schedule"
            title = t[4]

        return (
            title
            + "\n━━━━━━━━━━━━━━━━\n\n"
            + read(key),
            [
                ("🏪 " + t[2], "about"),
                home
            ]
        )


    # SOPORTE

    username = (
        "@" + user["username"]
        if user.get("username")
        else "—"
    )

    draft = (
        read("support")
        + "\n\n"
        + username
        + " · ID "
        + str(user["id"])
    )

    encoded = quote(
        draft,
        safe=""
    )

    buttons = []

    wa = c.get("whatsapp") or ""

    tg = c.get("telegram_support") or ""


    # WHATSAPP

    if re.fullmatch(
        r"[1-9][0-9]{6,14}",
        wa
    ):
        buttons.append(
            (
                "🟢 WhatsApp",
                "https://wa.me/"
                + wa
                + "?text="
                + encoded
            )
        )


    # TELEGRAM

    if re.fullmatch(
        r"[A-Za-z][A-Za-z0-9_]{4,31}",
        tg
    ):
        buttons.append(
            (
                "🔵 Telegram",
                "https://t.me/"
                + tg
                + "?text="
                + encoded
            )
        )

    info = (
        t[7] + "\n\n" + draft
        if buttons
        else t[5]
    )

    return (
        "🎧 " + t[1]
        + "\n━━━━━━━━━━━━━━━━\n\n"
        + info,
        buttons + [home]
    )


# ADMINISTRACIÓN

async def admin(s, user, c, action, lang):

    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    await clear_state(s)


    # GESTIÓN DE SOPORTE

    if action in [
        "a:5",
        "s:contacts"
    ]:
        return (
            "🎧 GESTIÓN DE SOPORTE\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"🟢 WhatsApp: "
            f"{c['whatsapp'] or 'Sin configurar'}\n\n"
            f"🔵 Telegram: "
            f"{c['telegram_support'] or 'Sin configurar'}",
            [
                ("🟢 WhatsApp", "s:edit:whatsapp"),
                ("🔵 Telegram", "s:edit:telegram_support"),

                ("📝 Mensaje", "s:edit:support"),
                ("👁 Vista previa", "s:preview"),

                *BACK
            ]
        )


    # VISTA PREVIA

    if action == "s:preview":
        text, buttons = public(
            c,
            user,
            lang,
            "support"
        )

        return (
            text,
            buttons + [
                ("⬅️ Volver", "s:contacts")
            ]
        )


    # CONFIRMAR MANTENIMIENTO

    if action == "s:ask":

        flag = (
            "0"
            if c["maintenance"]
            else "1"
        )

        verb = (
            "Apagar"
            if flag == "0"
            else "Encender"
        )

        return (
            "🛠 MODO MANTENIMIENTO\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"¿{verb} el mantenimiento?\n\n"
            "El administrador conservará "
            "el acceso a la tienda.",
            [
                ("✅ Confirmar", "s:apply:" + flag),
                ("❌ Cancelar", "s:menu")
            ]
        )


    # APLICAR MANTENIMIENTO

    if action in [
        "s:apply:0",
        "s:apply:1"
    ]:
        updated = await save(
            s,
            {
                "maintenance": action.endswith("1")
            }
        )

        return menu(updated)


    # EDITAR CAMPOS

    if action.startswith("s:edit:"):
        parts = action.split(":")

        key = parts[2]

        if key not in FIELDS:
            return menu(c)

        field = key


        # SELECCIÓN DE IDIOMA

        if key not in SIMPLE:

            if (
                len(parts) != 4
                or parts[3] not in LANGS
            ):
                return (
                    FIELDS[key]
                    + "\n\n"
                    + "🌐 Selecciona el idioma:",
                    [
                        (
                            value,
                            "s:edit:"
                            + key
                            + ":"
                            + code
                        )
                        for code, value in LANGS.items()
                    ] + BACK
                )

            field += "_" + parts[3]

        hints = {
            "whatsapp": (
                "Escribe el número con código de país "
                "o un enlace wa.me.\n\n"
                "Escribe - para eliminarlo."
            ),

            "telegram_support": (
                "Escribe el @usuario "
                "o un enlace t.me.\n\n"
                "Escribe - para eliminarlo."
            )
        }

        await save_state(
            s,
            "s_edit",
            {"field": field}
        )

        return (
            "✏️ "
            + FIELDS[key]
            + "\n━━━━━━━━━━━━━━━━\n\n"
            + "📌 Valor actual:\n"
            + str(c.get(field) or "Sin configurar")
            + "\n\n"
            + hints.get(
                key,
                "Escribe el nuevo texto."
            ),
            [
                ("❌ Cancelar", "s:menu")
            ]
        )

    return menu(c)


# PROCESAR MENSAJES DEL ADMIN

async def edit(s, user, text):

    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(s)

    if (
        not state
        or state["action"] != "s_edit"
    ):
        return None

    field = state["data"]["field"]

    allowed = SIMPLE | {
        key + "_" + lang
        for key in FIELDS
        if key not in SIMPLE
        for lang in LANGS
    }

    if field not in allowed:
        await clear_state(s)

        return "❌ Campo inválido.", BACK

    value = text.strip()

    cancel = [
        ("❌ Cancelar", "s:menu")
    ]


    # ELIMINAR CONTACTOS

    if (
        field in [
            "whatsapp",
            "telegram_support"
        ]
        and value == "-"
    ):
        value = None


    # VALIDAR WHATSAPP

    elif field == "whatsapp":

        value = re.sub(
            r"^(?:https?://)?wa\.me/",
            "",
            value
        )

        value = re.sub(
            r"[ ()-]",
            "",
            value
        ).lstrip("+")

        if not re.fullmatch(
            r"[1-9][0-9]{6,14}",
            value
        ):
            return (
                "❌ Revisa el número "
                "y el código de país.",
                cancel
            )


    # VALIDAR TELEGRAM

    elif field == "telegram_support":

        value = re.sub(
            r"^(?:https?://)?t\.me/",
            "",
            value
        ).lstrip("@")

        if not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]{4,31}",
            value
        ):
            return (
                "❌ Escribe un @usuario válido.",
                cancel
            )


    # VALIDAR TEXTOS

    else:
        if field == "store_name":
            limit = 45

        elif field.startswith("support_"):
            limit = 120

        else:
            limit = 1500

        if not 1 <= len(value) <= limit:
            return (
                f"⚠️ Máximo {limit} caracteres.",
                cancel
            )


    # GUARDAR CAMBIOS

    await save(
        s,
        {field: value}
    )

    await clear_state(s)

    return (
        "✅ CONFIGURACIÓN GUARDADA\n\n"
        "Los cambios ya están disponibles.",
        [
            ("🎧 Soporte", "s:contacts"),
            *BACK
        ]
    )
