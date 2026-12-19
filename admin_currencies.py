import os
import re

from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP,
    localcontext
)

from datetime import datetime, timezone

from admin_products import (
    api,
    save_state,
    get_state,
    clear_state
)

ADMIN_ID = int(os.environ["ADMIN_ID"])


# BOTONES DE NAVEGACIÓN

BACK = [
    ("⬅️ Monedas", "c:menu"),
    ("🏠 Inicio", "home")
]

CANCEL = [
    ("❌ Cancelar", "c:menu")
]


# MENÚ ADMINISTRATIVO

def currencies_menu():
    return (
        "🐉 DRAKI ADMIN\n\n"
        "💱 GESTIÓN DE MONEDAS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "💵 Moneda base: USD\n"
        "⚙️ Conversión: Manual\n"
        "🔴 Frankfurter: Desactivada\n\n"
        "Selecciona una opción.",
        [
            ("➕ Agregar", "c:new"),
            ("✏️ Editar", "c:list:edit:0"),

            ("💱 Tasas", "c:list:rate:0"),
            ("📋 Monedas", "c:list:view:0"),

            ("🟢 Activar", "c:list:enable:0"),
            ("🔴 Desactivar", "c:list:disable:0"),

            ("⚙️ Admin", "admin"),
            ("🏠 Inicio", "home")
        ]
    )


# OBTENER MONEDAS

async def get_rates(session):
    rows = await api(
        session,
        "currencies",
        order="code.asc"
    )

    return {
        row["code"]: row
        for row in rows
    }


# CONVERSIÓN DE MONEDAS

def money(amount, source, target, rates):
    a = rates.get(source)
    b = rates.get(target)

    value = Decimal(str(amount))

    if not b or not b["active"] or not b["manual_rate"]:
        target = "USD"
        b = rates["USD"]

    if not a or not a["manual_rate"]:
        return f"{value:.2f} {source}"

    with localcontext() as ctx:
        ctx.prec = 50

        converted = (
            value
            * Decimal(str(b["manual_rate"]))
            / Decimal(str(a["manual_rate"]))
        )

        unit = Decimal(1).scaleb(
            -b["decimals"]
        )

        result = converted.quantize(
            unit,
            rounding=ROUND_HALF_UP
        )

        return f"{result:f} {target}"


# VALIDAR TASA

def validate_rate(text):
    try:
        value = Decimal(
            text.strip().replace(",", ".")
        )

        if not value.is_finite():
            return None

        if value <= 0:
            return None

        if value >= Decimal("1000000000000"):
            return None

        if value != value.quantize(
            Decimal("0.00000001")
        ):
            return None

        return format(value, "f")

    except (InvalidOperation, ValueError):
        return None


# LISTA ADMINISTRATIVA

async def currency_list(session, mode, page=0):
    rates = await get_rates(session)

    rows = list(rates.values())

    if mode != "view":
        rows = [
            row for row in rows
            if row["code"] != "USD"
        ]

    if mode == "enable":
        rows = [
            row for row in rows
            if not row["active"]
        ]

    if mode == "disable":
        rows = [
            row for row in rows
            if row["active"]
        ]

    if not rows:
        return "📭 No hay monedas disponibles.", BACK

    start = page * 8
    visible = rows[start:start + 8]

    buttons = []

    for row in visible:
        icon = "🟢" if row["active"] else "🔴"

        buttons.append(
            (
                f"{icon} {row['code']} · {row['symbol']}",
                f"c:pick:{mode}:{row['code']}"
            )
        )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"c:list:{mode}:{page-1}"
            )
        )

    if start + 8 < len(rows):
        buttons.append(
            (
                "Siguiente ➡️",
                f"c:list:{mode}:{page+1}"
            )
        )

    buttons += BACK

    return (
        "💱 MONEDAS REGISTRADAS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📄 Página {page+1}\n"
        f"📊 Total: {len(rows)}\n\n"
        "🟢 Activa\n"
        "🔴 Desactivada\n\n"
        "Selecciona una moneda.",
        buttons
    )


# FICHA DE MONEDA

async def currency_details(session, code):
    rates = await get_rates(session)

    row = rates.get(code)

    if not row:
        return "❌ Moneda no encontrada.", BACK

    rate = row["manual_rate"]

    status = (
        "🟢 Activa"
        if row["active"]
        else "🔴 Desactivada"
    )

    rate_text = (
        f"1 USD = {rate} {code}"
        if rate
        else "Sin configurar"
    )

    text = (
        "💱 INFORMACIÓN DE MONEDA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📌 Código: {code}\n"
        f"📝 Nombre: {row['name']}\n"
        f"💵 Símbolo: {row['symbol']}\n"
        f"📊 Estado: {status}\n"
        f"🔢 Decimales: {row['decimals']}\n\n"
        f"💱 Cambio: {rate_text}"
    )

    if code == "USD":
        return (
            text + "\n\n🔒 Moneda base protegida.",
            BACK
        )

    buttons = [
        ("✏️ Nombre", f"c:field:name:{code}"),
        ("💵 Símbolo", f"c:field:symbol:{code}"),

        ("💱 Tasa", f"c:field:manual_rate:{code}"),
        ("🔢 Decimales", f"c:field:decimals:{code}")
    ]

    if row["active"]:
        buttons.append(
            ("🔴 Desactivar", f"c:pick:disable:{code}")
        )
    else:
        buttons.append(
            ("🟢 Activar", f"c:pick:enable:{code}")
        )

    buttons.append(
        ("⬅️ Volver", "c:menu")
    )

    return text, buttons


# MENÚ DE MONEDAS DEL CLIENTE

async def customer_currency(
    session,
    profile,
    page=0
):
    rates = await get_rates(session)

    rows = [
        row for row in rates.values()
        if row["active"] and row["manual_rate"]
    ]

    lang = profile.get("language", "es")

    texts = {
        "es": (
            "💱 SELECCIONA TU MONEDA",
            "Moneda actual",
            "Inicio",
            "Anterior",
            "Siguiente"
        ),
        "en": (
            "💱 SELECT YOUR CURRENCY",
            "Current currency",
            "Home",
            "Previous",
            "Next"
        ),
        "pt": (
            "💱 ESCOLHA SUA MOEDA",
            "Moeda atual",
            "Início",
            "Anterior",
            "Próximo"
        )
    }

    t = texts.get(lang, texts["es"])

    current = profile.get(
        "display_currency",
        "USD"
    )

    if not rates.get(current, {}).get("active"):
        current = "USD"

    start = page * 8
    visible = rows[start:start+8]

    buttons = []

    for row in visible:
        code = row["code"]

        icon = "✅" if code == current else "💵"

        buttons.append(
            (
                f"{icon} {code} · {row['symbol']}",
                f"fx:set:{code}"
            )
        )

    if page > 0:
        buttons.append(
            (
                f"⬅️ {t[3]}",
                f"fx:page:{page-1}"
            )
        )

    if start + 8 < len(rows):
        buttons.append(
            (
                f"{t[4]} ➡️",
                f"fx:page:{page+1}"
            )
        )

    buttons.append(
        (f"🏠 {t[2]}", "home")
    )

    return (
        f"{t[0]}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📌 {t[1]}: {current}",
        buttons
    )


# GUARDAR PREFERENCIA DEL CLIENTE

async def select_currency(session, profile, code):
    rates = await get_rates(session)

    row = rates.get(code)

    if not row or not row["active"] or not row["manual_rate"]:
        return await customer_currency(
            session,
            profile
        )

    updated = await api(
        session,
        "profiles",
        "PATCH",
        {"display_currency": code},
        telegram_id=f"eq.{profile['telegram_id']}"
    )

    if not updated:
        return await customer_currency(
            session,
            profile
        )

    lang = profile.get("language", "es")

    messages = {
        "es": "✅ Moneda actualizada",
        "en": "✅ Currency updated",
        "pt": "✅ Moeda atualizada"
    }

    home = {
        "es": "Inicio",
        "en": "Home",
        "pt": "Início"
    }

    return (
        f"{messages.get(lang, messages['es'])}\n\n"
        f"💱 {code}",
        [
            (
                "🏠 " + home.get(lang, "Inicio"),
                "home"
            )
        ]
    )


# ACCIONES DEL ADMINISTRADOR

async def currencies_action(
    session,
    user,
    action
):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    if action in ["a:4", "c:menu"]:
        await clear_state(session)
        return currencies_menu()

    parts = action.split(":")
    command = parts[1]

    if command == "new":
        await save_state(
            session,
            "c_code",
            {}
        )

        return (
            "➕ AGREGAR MONEDA\n\n"
            "Escribe el código de tres letras.\n\n"
            "Ejemplo: GTQ",
            CANCEL
        )

    if command == "list":
        return await currency_list(
            session,
            parts[2],
            int(parts[3])
        )

    if command == "pick":
        mode = parts[2]
        code = parts[3]

        rates = await get_rates(session)
        row = rates.get(code)

        if not row:
            return "❌ Moneda inexistente.", BACK

        if mode in ["view", "edit"]:
            return await currency_details(
                session,
                code
            )

        if code == "USD":
            return "🔒 Moneda base protegida.", BACK

        if mode == "rate":
            await save_state(
                session,
                "c_edit",
                {
                    "code": code,
                    "field": "manual_rate"
                }
            )

            return (
                "💱 CONFIGURAR CAMBIO\n\n"
                f"¿Cuántos {code} equivalen a 1 USD?\n\n"
                "Escribe únicamente el número.",
                CANCEL
            )

        if mode in ["enable", "disable"]:
            active = mode == "enable"

            if active and not row["manual_rate"]:
                return (
                    "⚠️ Configura primero una tasa.",
                    [
                        (
                            "💱 Configurar tasa",
                            f"c:pick:rate:{code}"
                        ),
                        ("⬅️ Volver", "c:menu")
                    ]
                )

            await api(
                session,
                "currencies",
                "PATCH",
                {
                    "active": active,
                    "updated_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                },
                code=f"eq.{code}"
            )

            return await currency_details(
                session,
                code
            )

    if command == "field":
        field = parts[2]
        code = parts[3]

        if code == "USD":
            return "🔒 Moneda base protegida.", BACK

        labels = {
            "name": "el nuevo nombre",
            "symbol": "el nuevo símbolo",
            "manual_rate": (
                f"cuántos {code} equivalen a 1 USD"
            ),
            "decimals": (
                "los decimales, entre 0 y 4"
            )
        }

        if field not in labels:
            return "❌ Campo inválido.", BACK

        await save_state(
            session,
            "c_edit",
            {
                "field": field,
                "code": code
            }
        )

        return (
            f"✏️ Escribe {labels[field]}.",
            CANCEL
        )

    return currencies_menu()


# MENSAJES DEL ADMINISTRADOR

async def currencies_text(
    session,
    user,
    text
):
    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(session)

    if not state:
        return None

    action = state["action"]
    data = state["data"].copy()

    if not action.startswith("c_"):
        return None

    text = text.strip()

    if action == "c_code":
        code = text.upper()

        if not re.fullmatch(r"[A-Z]{3}", code):
            return (
                "❌ Usa exactamente tres letras.",
                CANCEL
            )

        rates = await get_rates(session)

        if code in rates:
            return (
                "⚠️ Esta moneda ya existe.",
                CANCEL
            )

        await save_state(
            session,
            "c_name",
            {"code": code}
        )

        return (
            "📝 Escribe el nombre de la moneda.",
            CANCEL
        )

    if action == "c_name":
        if not 1 <= len(text) <= 50:
            return "❌ Nombre inválido.", CANCEL

        data["name"] = text

        await save_state(
            session,
            "c_symbol",
            data
        )

        return (
            "💵 Escribe el símbolo de la moneda.",
            CANCEL
        )

    if action == "c_symbol":
        if not 1 <= len(text) <= 8:
            return "❌ Símbolo inválido.", CANCEL

        data["symbol"] = text

        await save_state(
            session,
            "c_rate",
            data
        )

        return (
            f"💱 ¿Cuántos {data['code']} "
            "equivalen a 1 USD?",
            CANCEL
        )

    if action == "c_rate":
        rate = validate_rate(text)

        if rate is None:
            return "❌ Tasa inválida.", CANCEL

        data["manual_rate"] = rate

        await save_state(
            session,
            "c_decimals",
            data
        )

        return (
            "🔢 Escribe el número de decimales.\n\n"
            "Ejemplo: 2\n"
            "Mínimo: 0\n"
            "Máximo: 4",
            CANCEL
        )

    if action == "c_decimals":
        if text not in ["0", "1", "2", "3", "4"]:
            return "❌ Valor inválido.", CANCEL

        data["decimals"] = int(text)
        data["active"] = True

        await api(
            session,
            "currencies",
            "POST",
            data
        )

        await clear_state(session)

        return (
            "✅ MONEDA AGREGADA\n\n"
            f"💵 {data['code']}\n"
            f"📝 {data['name']}\n"
            f"💱 1 USD = {data['manual_rate']} "
            f"{data['code']}",
            BACK
        )

    if action == "c_edit":
        code = data["code"]
        field = data["field"]

        if code == "USD":
            await clear_state(session)
            return "🔒 Moneda protegida.", BACK

        value = text

        if field == "manual_rate":
            value = validate_rate(text)

            if value is None:
                return "❌ Tasa inválida.", CANCEL

        elif field == "decimals":
            if text not in ["0", "1", "2", "3", "4"]:
                return "❌ Valor inválido.", CANCEL

            value = int(text)

        elif field == "name":
            if not 1 <= len(text) <= 50:
                return "❌ Nombre inválido.", CANCEL

        elif field == "symbol":
            if not 1 <= len(text) <= 8:
                return "❌ Símbolo inválido.", CANCEL

        else:
            return "❌ Campo inválido.", BACK

        await api(
            session,
            "currencies",
            "PATCH",
            {
                field: value,
                "updated_at": datetime.now(
                    timezone.utc
                ).isoformat()
            },
            code=f"eq.{code}"
        )

        await clear_state(session)

        return await currency_details(
            session,
            code
        )

    return None
