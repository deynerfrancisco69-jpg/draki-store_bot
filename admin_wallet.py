import os
import re
import uuid

from decimal import Decimal

from admin_products import (
    api,
    save_state,
    get_state,
    clear_state
)

from admin_users import (
    get_profile,
    format_date,
    count_rows
)

ADMIN_ID = int(os.environ["ADMIN_ID"])


# NAVEGACIÓN

BACK = [
    ("⬅️ Cartera", "u:w:menu"),
    ("🏠 Inicio", "home")
]

CANCEL = [
    ("❌ Cancelar", "u:w:menu")
]


MODES = {
    "add": "➕ Agregar saldo",
    "sub": "➖ Quitar saldo",
    "set": "✏️ Editar saldo",
    "zero": "🗑️ Restablecer saldo",
    "view": "👥 Consultar saldo"
}


# MENÚ PRINCIPAL

def wallet_menu():
    return (
        "🐉 DRAKI ADMIN\n\n"
        "💰 GESTIÓN DE CARTERA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "Selecciona una operación.",
        [
            ("➕ Agregar", "u:w:list:add:0"),
            ("➖ Quitar", "u:w:list:sub:0"),

            ("✏️ Editar", "u:w:list:set:0"),
            ("🗑️ Restablecer", "u:w:list:zero:0"),

            ("👥 Usuarios", "u:w:list:view:0"),
            ("🔍 Buscar", "u:w:search"),

            ("📜 Movimientos", "u:w:logs:0"),
            ("📊 Estadísticas", "u:w:stats"),

            ("⚙️ Admin", "admin"),
            ("🏠 Inicio", "home")
        ]
    )


# LISTA DE USUARIOS

async def wallet_list(
    session,
    mode,
    page=0
):
    if mode not in MODES:
        return wallet_menu()

    rows = await api(
        session,
        "profiles",
        select=(
            "telegram_id,username,"
            "full_name,balance,currency"
        ),
        order="id.desc",
        limit="9",
        offset=str(page * 8)
    )

    if not rows:
        return "📭 No hay usuarios.", BACK

    buttons = []

    for row in rows[:8]:
        uid = row["telegram_id"]

        name = (
            "@" + row["username"]
            if row.get("username")
            else row.get("full_name")
            or str(uid)
        )

        icon = (
            "👑"
            if uid == ADMIN_ID
            else "👤"
        )

        buttons.append(
            (
                f"{icon} {name[:22]}",
                f"u:w:pick:{mode}:{uid}"
            )
        )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"u:w:list:{mode}:{page-1}"
            )
        )

    if len(rows) > 8:
        buttons.append(
            (
                "Siguiente ➡️",
                f"u:w:list:{mode}:{page+1}"
            )
        )

    buttons += BACK

    return (
        f"{MODES[mode]}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📄 Página {page+1}\n\n"
        "Selecciona un usuario.",
        buttons
    )


# PERFIL DE CARTERA

async def wallet_profile(session, uid):
    profile = await get_profile(
        session,
        uid
    )

    if not profile:
        return "❌ Usuario no encontrado.", BACK

    username = (
        "@" + profile["username"]
        if profile.get("username")
        else "Sin usuario"
    )

    status = (
        "🚫 Bloqueado"
        if profile.get("blocked")
        else "🟢 Activo"
    )

    return (
        "💰 CARTERA DE USUARIO\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"🆔 ID: {uid}\n"
        f"👤 Usuario: {username}\n"
        f"📌 Estado: {status}\n\n"
        f"💵 Saldo: {profile['balance']:.2f} "
        f"{profile['currency']}\n"
        f"💱 Moneda contable: {profile['currency']}\n"
        f"🌐 Moneda visual: "
        f"{profile.get('display_currency', 'USD')}\n\n"
        f"📊 Total recargado: "
        f"{profile['total_recharged']:.2f} "
        f"{profile['currency']}",
        [
            ("➕ Agregar", f"u:w:pick:add:{uid}"),
            ("➖ Quitar", f"u:w:pick:sub:{uid}"),

            ("✏️ Editar", f"u:w:pick:set:{uid}"),
            ("🗑️ Restablecer", f"u:w:pick:zero:{uid}"),

            ("📜 Historial", f"u:w:userlogs:{uid}:0"),
            ("👤 Perfil", f"u:profile:{uid}"),

            ("⬅️ Cartera", "u:w:menu"),
            ("🏠 Inicio", "home")
        ]
    )


# CALCULAR NUEVO SALDO

def calculate(data):
    old = Decimal(data["old"])
    amount = Decimal(data["amount"])

    operations = {
        "add": old + amount,
        "sub": old - amount,
        "set": amount,
        "zero": Decimal("0.00")
    }

    return operations[data["mode"]]


# VALIDAR CANTIDADES

def parse_amount(text):
    text = text.strip().replace(",", ".")

    if not re.fullmatch(
        r"[0-9]{1,10}(\.[0-9]{1,2})?",
        text
    ):
        return None

    value = Decimal(text)

    if value > Decimal("9999999999.99"):
        return None

    return format(
        value.quantize(Decimal("0.01")),
        "f"
    )


# INICIAR MODIFICACIÓN

async def wallet_start(
    session,
    uid,
    mode
):
    if mode not in MODES:
        return wallet_menu()

    if mode == "view":
        return await wallet_profile(
            session,
            uid
        )

    profile = await get_profile(
        session,
        uid
    )

    if not profile:
        return "❌ Usuario inexistente.", BACK

    data = {
        "uid": uid,
        "mode": mode,
        "currency": profile["currency"],
        "old": str(profile["balance"]),
        "operation": str(uuid.uuid4())
    }

    name = (
        "@" + profile["username"]
        if profile.get("username")
        else str(uid)
    )

    data["name"] = name

    if mode == "zero":
        if Decimal(data["old"]) == 0:
            return (
                "⚠️ Este usuario ya tiene saldo cero.",
                BACK
            )

        data["amount"] = "0.00"

        await save_state(
            session,
            "w_reason",
            data
        )

        return (
            "🗑️ RESTABLECER SALDO\n\n"
            f"👤 {name}\n"
            f"💰 Saldo: {data['old']} "
            f"{data['currency']}\n\n"
            "Escribe el motivo de esta operación.",
            CANCEL
        )

    await save_state(
        session,
        "w_amount",
        data
    )

    instruction = (
        "Escribe el nuevo saldo total."
        if mode == "set"
        else "Escribe la cantidad."
    )

    return (
        f"{MODES[mode]}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"👤 {name}\n"
        f"🆔 {uid}\n"
        f"💰 Saldo actual: "
        f"{data['old']} {data['currency']}\n\n"
        f"💱 Moneda: {data['currency']}\n\n"
        f"{instruction}",
        CANCEL
    )


# HISTORIAL ADMINISTRATIVO

async def wallet_logs(
    session,
    page=0,
    uid=None
):
    params = {
        "order": "id.desc",
        "limit": "7",
        "offset": str(page * 6)
    }

    if uid is not None:
        params["telegram_id"] = f"eq.{uid}"

    rows = await api(
        session,
        "balance_history",
        **params
    )

    if not rows:
        return (
            "📭 No hay movimientos registrados.",
            BACK
        )

    text = (
        "📜 MOVIMIENTOS DE CARTERA\n"
        "━━━━━━━━━━━━━━━━\n\n"
    )

    for row in rows[:6]:
        amount = Decimal(str(row["amount"]))

        icon = "🟢" if amount >= 0 else "🔴"

        text += (
            f"{icon} Movimiento #{row['id']}\n"
            f"👤 ID: {row['telegram_id']}\n"
            f"💵 {amount:+.2f} {row['currency']}\n"
            f"📊 Antes: {row.get('previous_balance')}\n"
            f"💰 Después: {row.get('new_balance')}\n"
            f"📝 {str(row.get('reason') or 'Sin motivo')[:100]}\n"
            f"📅 {format_date(row['created_at'])}\n\n"
        )

    buttons = []

    prefix = (
        f"u:w:userlogs:{uid}"
        if uid is not None
        else "u:w:logs"
    )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"{prefix}:{page-1}"
            )
        )

    if len(rows) > 6:
        buttons.append(
            (
                "Siguiente ➡️",
                f"{prefix}:{page+1}"
            )
        )

    if uid is not None:
        buttons.append(
            (
                "👤 Usuario",
                f"u:w:pick:view:{uid}"
            )
        )

    return text, buttons + BACK


# ESTADÍSTICAS

async def wallet_stats(session):
    users = await count_rows(
        session,
        "profiles"
    )

    positive = await count_rows(
        session,
        "profiles",
        balance="gt.0"
    )

    zero = await count_rows(
        session,
        "profiles",
        balance="eq.0"
    )

    movements = await count_rows(
        session,
        "balance_history"
    )

    return (
        "📊 ESTADÍSTICAS DE CARTERA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"👥 Usuarios: {users}\n"
        f"🟢 Con saldo: {positive}\n"
        f"⚪ Sin saldo: {zero}\n"
        f"📜 Movimientos: {movements}",
        [
            ("🔄 Actualizar", "u:w:stats"),
            ("⬅️ Volver", "u:w:menu")
        ]
    )


# CONFIRMAR OPERACIÓN

async def confirm_wallet(session, operation):
    state = await get_state(session)

    if (
        not state
        or state["action"] != "w_confirm"
        or state["data"].get("operation") != operation
    ):
        return (
            "⚠️ Esta confirmación ya no es válida.",
            BACK
        )

    data = state["data"]

    result = await api(
        session,
        "rpc/draki_wallet_update",
        "POST",
        {
            "p_admin": ADMIN_ID,
            "p_user": data["uid"],
            "p_mode": data["mode"],
            "p_amount": data["amount"],
            "p_expected": data["old"],
            "p_currency": data["currency"],
            "p_reason": data["reason"],
            "p_operation": data["operation"]
        }
    )

    status = result.get("status")

    messages = {
        "duplicate": "⚠️ Operación ya procesada.",
        "negative": "❌ Saldo insuficiente.",
        "changed": "⚠️ El saldo cambió. Intenta nuevamente.",
        "limit": "❌ Cantidad demasiado grande.",
        "invalid": "❌ Operación inválida.",
        "not_found": "❌ Usuario inexistente.",
        "unauthorized": "⛔ Acceso denegado.",
        "unchanged": "⚠️ El saldo no cambió."
    }

    await clear_state(session)

    if status != "ok":
        return (
            messages.get(
                status,
                "❌ No se pudo procesar la operación."
            ),
            BACK
        )

    uid = data["uid"]

    return (
        "✅ OPERACIÓN COMPLETADA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"👤 {data['name']}\n"
        f"🆔 {uid}\n\n"
        f"📊 Saldo anterior: "
        f"{result['previous']:.2f} "
        f"{result['currency']}\n"
        f"💰 Saldo actual: "
        f"{result['balance']:.2f} "
        f"{result['currency']}\n\n"
        f"📝 Motivo: {data['reason']}\n"
        f"🔖 ID: {operation}",
        [
            ("👤 Usuario", f"u:w:pick:view:{uid}"),
            ("📜 Historial", f"u:w:userlogs:{uid}:0"),
            ("⬅️ Cartera", "u:w:menu"),
            ("🏠 Inicio", "home")
        ]
    )


# PROCESAR BOTONES

async def wallet_action(session, user, action):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    if action in ["a:1", "u:w:menu"]:
        await clear_state(session)
        return wallet_menu()

    parts = action.split(":")
    command = parts[2]

    if command == "list":
        await clear_state(session)

        return await wallet_list(
            session,
            parts[3],
            int(parts[4])
        )

    if command == "pick":
        await clear_state(session)

        return await wallet_start(
            session,
            int(parts[4]),
            parts[3]
        )

    if command == "search":
        await save_state(
            session,
            "w_search",
            {}
        )

        return (
            "🔍 BUSCAR USUARIO\n\n"
            "Escribe su ID de Telegram "
            "o su @usuario.",
            CANCEL
        )

    if command == "stats":
        return await wallet_stats(session)

    if command == "logs":
        return await wallet_logs(
            session,
            int(parts[3])
        )

    if command == "userlogs":
        return await wallet_logs(
            session,
            int(parts[4]),
            int(parts[3])
        )

    if command == "confirm":
        return await confirm_wallet(
            session,
            parts[3]
        )

    return wallet_menu()


# PROCESAR TEXTOS DEL ADMINISTRADOR

async def wallet_text(session, user, text):
    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(session)

    if not state:
        return None

    action = state["action"]

    if not action.startswith("w_"):
        return None

    data = state["data"].copy()
    text = text.strip()

    if action == "w_search":
        if re.fullmatch(r"[0-9]{1,16}", text):
            profile = await get_profile(
                session,
                int(text)
            )

        else:
            username = text.lstrip("@")

            if not re.fullmatch(
                r"[A-Za-z0-9_]{1,32}",
                username
            ):
                return "❌ Usuario inválido.", CANCEL

            rows = await api(
                session,
                "profiles",
                username="ilike." + username.replace(
                    "_",
                    "\\_"
                ),
                limit="10"
            )

            profile = next(
                (
                    row for row in rows
                    if (
                        row.get("username") or ""
                    ).lower() == username.lower()
                ),
                None
            )

        if not profile:
            return (
                "❌ Usuario no encontrado.",
                CANCEL
            )

        await clear_state(session)

        return await wallet_profile(
            session,
            profile["telegram_id"]
        )

    if action == "w_amount":
        amount = parse_amount(text)

        if amount is None:
            return (
                "❌ Cantidad inválida.\n\n"
                "Ejemplo: 10.50",
                CANCEL
            )

        data["amount"] = amount

        final = calculate(data)

        if final < 0:
            return (
                "❌ El usuario no tiene "
                "suficiente saldo.",
                CANCEL
            )

        if final > Decimal("9999999999.99"):
            return (
                "❌ Cantidad demasiado grande.",
                CANCEL
            )

        if final == Decimal(data["old"]):
            return (
                "⚠️ El saldo quedaría igual.",
                CANCEL
            )

        await save_state(
            session,
            "w_reason",
            data
        )

        return (
            "📝 MOTIVO DE LA OPERACIÓN\n\n"
            "Escribe el motivo de la modificación.\n\n"
            "Ejemplo: Corrección administrativa.",
            CANCEL
        )

    if action == "w_reason":
        if not 3 <= len(text) <= 200:
            return (
                "⚠️ Escribe entre 3 y 200 caracteres.",
                CANCEL
            )

        data["reason"] = text

        final = calculate(data)
        operation = data["operation"]

        await save_state(
            session,
            "w_confirm",
            data
        )

        return (
            "⚠️ CONFIRMAR OPERACIÓN\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"👤 {data['name']}\n"
            f"🆔 {data['uid']}\n"
            f"⚙️ {MODES[data['mode']]}\n\n"
            f"💰 Saldo anterior: "
            f"{data['old']} {data['currency']}\n"
            f"💵 Nuevo saldo: "
            f"{final:.2f} {data['currency']}\n\n"
            f"📝 Motivo: {text}\n\n"
            "¿Confirmas esta modificación?",
            [
                (
                    "✅ Confirmar",
                    f"u:w:confirm:{operation}"
                ),
                ("❌ Cancelar", "u:w:menu")
            ]
        )

    if action == "w_confirm":
        return (
            "⚠️ Utiliza los botones para confirmar.",
            CANCEL
        )

    return None


# HISTORIAL DEL CLIENTE

async def customer_movements(
    session,
    profile,
    page=0
):
    uid = profile["telegram_id"]

    rows = await api(
        session,
        "balance_history",
        telegram_id=f"eq.{uid}",
        select=(
            "id,amount,currency,"
            "created_at,new_balance"
        ),
        order="id.desc",
        limit="7",
        offset=str(page * 6)
    )

    translations = {
        "es": (
            "Movimientos",
            "Sin movimientos",
            "Saldo",
            "Anterior",
            "Siguiente",
            "Inicio"
        ),
        "en": (
            "Transactions",
            "No transactions",
            "Balance",
            "Previous",
            "Next",
            "Home"
        ),
        "pt": (
            "Movimentações",
            "Sem movimentações",
            "Saldo",
            "Anterior",
            "Próximo",
            "Início"
        )
    }

    t = translations.get(
        profile.get("language"),
        translations["es"]
    )

    text = (
        f"📜 {t[0]}\n"
        "━━━━━━━━━━━━━━━━\n\n"
    )

    if not rows:
        text += f"📭 {t[1]}"

    for row in rows[:6]:
        amount = Decimal(str(row["amount"]))

        icon = "🟢" if amount >= 0 else "🔴"

        text += (
            f"{icon} #{row['id']}\n"
            f"💵 {amount:+.2f} "
            f"{row['currency']}\n"
            f"💰 {t[2]}: "
            f"{row.get('new_balance')} "
            f"{row['currency']}\n"
            f"📅 {format_date(row['created_at'])}\n\n"
        )

    buttons = []

    if page > 0:
        buttons.append(
            (
                "⬅️ " + t[3],
                f"mov:{page-1}"
            )
        )

    if len(rows) > 6:
        buttons.append(
            (
                t[4] + " ➡️",
                f"mov:{page+1}"
            )
        )

    buttons.append(
        ("🏠 " + t[5], "home")
    )

    return text, buttons
