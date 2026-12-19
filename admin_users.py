import os
import re
import secrets

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from admin_products import (
    api,
    save_state,
    get_state,
    clear_state
)

ADMIN_ID = int(os.environ["ADMIN_ID"])

TIMEZONE = ZoneInfo("America/Costa_Rica")


# FECHAS

def now_utc():
    return datetime.now(timezone.utc).isoformat()


def format_date(value):
    if not value:
        return "Sin registros"

    try:
        dt = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        return dt.astimezone(
            TIMEZONE
        ).strftime("%d/%m/%Y %H:%M")

    except ValueError:
        return "Fecha desconocida"


# MENÚ DE USUARIOS

def users_menu():
    return (
        "🐉 DRAKI ADMIN\n\n"
        "👥 GESTIÓN DE USUARIOS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "Selecciona una opción.",
        [
            ("👥 Todos", "u:list:all:0"),
            ("🔍 Buscar", "u:search"),

            ("📊 Estadísticas", "u:stats"),
            ("🆕 Recientes", "u:list:recent:0"),

            ("🚫 Bloqueados", "u:list:blocked:0"),
            ("✅ Activos", "u:list:active:0"),

            ("📋 Registros", "u:logs:0"),
            ("⚙️ Admin", "admin"),

            ("🏠 Inicio", "home")
        ]
    )


BACK = [
    ("⬅️ Usuarios", "u:menu"),
    ("🏠 Inicio", "home")
]

CANCEL = [
    ("❌ Cancelar", "u:menu")
]


# OBTENER PERFIL

async def get_profile(session, telegram_id):
    rows = await api(
        session,
        "profiles",
        telegram_id=f"eq.{telegram_id}",
        limit="1"
    )

    return rows[0] if rows else None


# CONTAR REGISTROS

async def count_rows(session, table, **filters):
    from admin_products import HEADERS, URL

    headers = HEADERS.copy()
    headers["Prefer"] = "count=exact"
    headers["Range"] = "0-0"

    params = {
        "select": "id",
        **filters
    }

    async with session.get(
        URL + "/rest/v1/" + table,
        headers=headers,
        params=params,
        allow_redirects=False
    ) as response:

        if not 200 <= response.status < 300:
            raise RuntimeError(
                f"Conteo {table} HTTP {response.status}"
            )

        content_range = response.headers.get(
            "Content-Range",
            ""
        )

        total = content_range.split("/")[-1]

        if not total.isdigit():
            raise RuntimeError(
                "No se pudo obtener el conteo"
            )

        return int(total)


# REGISTRO DE ACCIONES ADMINISTRATIVAS

async def log_action(
    session,
    target_id,
    action,
    details=None
):
    await api(
        session,
        "admin_logs",
        "POST",
        {
            "admin_id": ADMIN_ID,
            "target_id": target_id,
            "action": action,
            "details": details or {}
        }
    )


# ACTUALIZAR ACTIVIDAD Y VERIFICAR BLOQUEOS

async def check_access(session, user):
    uid = user["id"]

    if uid == ADMIN_ID:
        return None

    profile = await get_profile(
        session,
        uid
    )

    if not profile:
        return None

    if profile.get("blocked"):
        language = profile.get("language", "es")

        messages = {
            "es": (
                "🚫 CUENTA BLOQUEADA\n\n"
                "Tu acceso a Draki Store "
                "ha sido suspendido.\n\n"
                "Contacta con soporte."
            ),
            "en": (
                "🚫 ACCOUNT BLOCKED\n\n"
                "Your access to Draki Store "
                "has been suspended.\n\n"
                "Contact support."
            ),
            "pt": (
                "🚫 CONTA BLOQUEADA\n\n"
                "Seu acesso à Draki Store "
                "foi suspenso.\n\n"
                "Entre em contato com o suporte."
            )
        }

        return messages.get(
            language,
            messages["es"]
        )

    last = profile.get("last_activity")

    update_needed = True

    if last:
        try:
            previous = datetime.fromisoformat(
                last.replace("Z", "+00:00")
            )

            elapsed = (
                datetime.now(timezone.utc)
                - previous
            ).total_seconds()

            update_needed = elapsed >= 300

        except ValueError:
            update_needed = True

    if update_needed:
        await api(
            session,
            "profiles",
            "PATCH",
            {
                "last_activity": now_utc(),
                "username": user.get("username"),
                "full_name": " ".join(
                    user.get(k, "")
                    for k in (
                        "first_name",
                        "last_name"
                    )
                ).strip()
            },
            telegram_id=f"eq.{uid}"
        )

    return None


# LISTA DE USUARIOS

async def users_list(session, mode, page=0):
    params = {
        "select": (
            "telegram_id,username,"
            "full_name,blocked,created_at"
        ),
        "order": "created_at.desc",
        "limit": "9",
        "offset": str(page * 8)
    }

    titles = {
        "all": "👥 TODOS LOS USUARIOS",
        "recent": "🆕 USUARIOS RECIENTES",
        "blocked": "🚫 USUARIOS BLOQUEADOS",
        "active": "✅ USUARIOS ACTIVOS"
    }

    if mode not in titles:
        return users_menu()

    if mode == "blocked":
        params["blocked"] = "eq.true"

    elif mode == "active":
        params["blocked"] = "eq.false"

    elif mode == "recent":
        since = (
            datetime.now(timezone.utc)
            - timedelta(days=7)
        ).isoformat()

        params["created_at"] = f"gte.{since}"

    rows = await api(
        session,
        "profiles",
        **params
    )

    if not rows:
        return (
            "📭 No hay usuarios en esta sección.",
            BACK
        )

    buttons = []

    for profile in rows[:8]:
        uid = profile["telegram_id"]

        if uid == ADMIN_ID:
            icon = "👑"

        elif profile["blocked"]:
            icon = "🚫"

        else:
            icon = "🟢"

        name = (
            "@" + profile["username"]
            if profile.get("username")
            else profile.get("full_name")
            or str(uid)
        )

        buttons.append(
            (
                f"{icon} {name[:25]}",
                f"u:profile:{uid}"
            )
        )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"u:list:{mode}:{page-1}"
            )
        )

    if len(rows) > 8:
        buttons.append(
            (
                "Siguiente ➡️",
                f"u:list:{mode}:{page+1}"
            )
        )

    buttons += BACK

    return (
        f"{titles[mode]}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📄 Página {page + 1}\n\n"
        "Selecciona un usuario para ver su perfil.",
        buttons
    )


# PERFIL ADMINISTRATIVO

async def user_details(session, uid):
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
        if profile["blocked"]
        else "🟢 Activo"
    )

    if uid == ADMIN_ID:
        status = "👑 Administrador"

    languages = {
        "es": "🇪🇸 Español",
        "en": "🇺🇸 English",
        "pt": "🇧🇷 Português"
    }

    language = languages.get(
        profile["language"],
        profile["language"]
    )

    orders_count = await count_rows(
        session,
        "orders",
        telegram_id=f"eq.{uid}"
    )

    topups_count = await count_rows(
        session,
        "topups",
        telegram_id=f"eq.{uid}"
    )

    text = (
        "🐉 PERFIL DE USUARIO\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"🆔 ID: {uid}\n"
        f"👤 Usuario: {username}\n"
        f"📛 Nombre: {profile.get('full_name') or 'Sin nombre'}\n"
        f"📌 Estado: {status}\n\n"
        f"💰 Saldo: {profile['balance']:.2f} "
        f"{profile['currency']}\n"
        f"💱 Moneda: {profile['currency']}\n"
        f"🌐 Idioma: {language}\n\n"
        f"📦 Pedidos: {orders_count}\n"
        f"📥 Solicitudes de recarga: {topups_count}\n"
        f"📊 Total recargado: "
        f"{profile['total_recharged']:.2f} "
        f"{profile['currency']}\n\n"
        f"📅 Registro: "
        f"{format_date(profile['created_at'])}\n"
        f"🕐 Última actividad: "
        f"{format_date(profile.get('last_activity'))}"
    )

    if profile["blocked"]:
        text += (
            "\n\n🚫 BLOQUEO\n"
            f"📅 {format_date(profile.get('blocked_at'))}\n"
            f"📝 Motivo: "
            f"{profile.get('block_reason') or 'Sin motivo'}"
        )

    buttons = [
        ("📦 Pedidos", f"u:history:orders:{uid}:0"),
        ("📜 Recargas", f"u:history:topups:{uid}:0")
    ]

    if uid != ADMIN_ID:
        if profile["blocked"]:
            buttons.append(
                (
                    "🔓 Desbloquear",
                    f"u:unblock:{uid}"
                )
            )

        else:
            buttons.append(
                (
                    "🚫 Bloquear",
                    f"u:block:{uid}"
                )
            )

    buttons.append(
        ("🔄 Actualizar", f"u:profile:{uid}")
    )

    buttons += BACK

    return text, buttons


# ESTADÍSTICAS

async def statistics(session):
    total = await count_rows(
        session,
        "profiles"
    )

    blocked = await count_rows(
        session,
        "profiles",
        blocked="eq.true"
    )

    active = total - blocked

    last_day = (
        datetime.now(timezone.utc)
        - timedelta(hours=24)
    ).isoformat()

    last_week = (
        datetime.now(timezone.utc)
        - timedelta(days=7)
    ).isoformat()

    new_today = await count_rows(
        session,
        "profiles",
        created_at=f"gte.{last_day}"
    )

    new_week = await count_rows(
        session,
        "profiles",
        created_at=f"gte.{last_week}"
    )

    activity = await count_rows(
        session,
        "profiles",
        last_activity=f"gte.{last_day}"
    )

    return (
        "📊 ESTADÍSTICAS DE USUARIOS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"👥 Registrados: {total}\n"
        f"🟢 Habilitados: {active}\n"
        f"🚫 Bloqueados: {blocked}\n\n"
        f"🆕 Nuevos en 24 horas: {new_today}\n"
        f"📅 Nuevos en 7 días: {new_week}\n"
        f"🔥 Con actividad en 24 horas: {activity}\n\n"
        f"🕐 {format_date(now_utc())}",
        [
            ("🔄 Actualizar", "u:stats"),
            ("⬅️ Volver", "u:menu")
        ]
    )


# HISTORIAL DE UN USUARIO

async def user_history(
    session,
    table,
    uid,
    page=0
):
    if table not in ["orders", "topups"]:
        return users_menu()

    if table == "orders":
        title = "📦 PEDIDOS"
        fields = "id,total,currency,status,created_at"

    else:
        title = "📜 RECARGAS"
        fields = (
            "id,claimed_amount,credited_amount,"
            "currency,status,created_at"
        )

    rows = await api(
        session,
        table,
        telegram_id=f"eq.{uid}",
        select=fields,
        order="id.desc",
        limit="7",
        offset=str(page * 6)
    )

    text = (
        f"{title}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"👤 Usuario: {uid}\n\n"
    )

    if not rows:
        text += "📭 Sin registros."

    for row in rows[:6]:
        text += (
            f"🆔 #{row['id']}\n"
            f"📌 Estado: {row['status']}\n"
        )

        if table == "orders":
            text += (
                f"💵 Total: {row['total']} "
                f"{row['currency']}\n"
            )

        else:
            credited = row.get("credited_amount")

            text += (
                f"📥 Declarado: "
                f"{row['claimed_amount']} "
                f"{row['currency']}\n"
                f"📊 Acreditado: "
                f"{credited if credited is not None else 'Pendiente'}\n"
            )

        text += (
            f"📅 {format_date(row['created_at'])}\n\n"
        )

    buttons = []

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"u:history:{table}:{uid}:{page-1}"
            )
        )

    if len(rows) > 6:
        buttons.append(
            (
                "Siguiente ➡️",
                f"u:history:{table}:{uid}:{page+1}"
            )
        )

    buttons += [
        ("👤 Perfil", f"u:profile:{uid}"),
        ("👥 Usuarios", "u:menu")
    ]

    return text, buttons


# REGISTROS ADMINISTRATIVOS

async def admin_logs(session, page=0):
    rows = await api(
        session,
        "admin_logs",
        order="id.desc",
        limit="7",
        offset=str(page * 6)
    )

    if not rows:
        return (
            "📭 Todavía no hay acciones registradas.",
            BACK
        )

    text = (
        "📋 REGISTRO ADMINISTRATIVO\n"
        "━━━━━━━━━━━━━━━━\n\n"
    )

    for row in rows[:6]:
        text += (
            f"🆔 Registro #{row['id']}\n"
            f"⚙️ Acción: {row['action']}\n"
            f"👑 Admin: {row['admin_id']}\n"
            f"👤 Usuario: {row.get('target_id')}\n"
            f"📅 {format_date(row['created_at'])}\n\n"
        )

    buttons = []

    if page > 0:
        buttons.append(
            ("⬅️ Anterior", f"u:logs:{page-1}")
        )

    if len(rows) > 6:
        buttons.append(
            ("Siguiente ➡️", f"u:logs:{page+1}")
        )

    return text, buttons + BACK


# ACCIONES ADMINISTRATIVAS

async def users_action(session, user, action):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    if action in ["a:2", "u:menu"]:
        await clear_state(session)
        return users_menu()

    parts = action.split(":")

    if len(parts) < 2:
        return users_menu()

    command = parts[1]

    if command == "list":
        await clear_state(session)

        return await users_list(
            session,
            parts[2],
            int(parts[3])
        )

    if command == "profile":
        await clear_state(session)

        return await user_details(
            session,
            int(parts[2])
        )

    if command == "search":
        await save_state(
            session,
            "u_search",
            {}
        )

        return (
            "🔍 BUSCAR USUARIO\n\n"
            "Escribe el ID de Telegram "
            "o el nombre de usuario.\n\n"
            "Ejemplo:\n"
            "@usuario\n"
            "123456789",
            CANCEL
        )

    if command == "stats":
        return await statistics(session)

    if command == "logs":
        return await admin_logs(
            session,
            int(parts[2])
        )

    if command == "history":
        return await user_history(
            session,
            parts[2],
            int(parts[3]),
            int(parts[4])
        )

    if command in ["block", "unblock"]:
        uid = int(parts[2])

        if uid == ADMIN_ID:
            return (
                "👑 No puedes bloquear al administrador.",
                BACK
            )

        profile = await get_profile(
            session,
            uid
        )

        if not profile:
            return "❌ Usuario inexistente.", BACK

        if command == "block":
            if profile["blocked"]:
                return "🚫 Ya está bloqueado.", BACK

            await save_state(
                session,
                "u_reason",
                {"uid": uid}
            )

            return (
                "🚫 BLOQUEAR USUARIO\n\n"
                f"🆔 {uid}\n\n"
                "Escribe el motivo del bloqueo.",
                CANCEL
            )

        if not profile["blocked"]:
            return "✅ El usuario ya está activo.", BACK

        code = secrets.token_hex(6)

        await save_state(
            session,
            "u_confirm",
            {
                "uid": uid,
                "blocked": False,
                "code": code
            }
        )

        return (
            "🔓 DESBLOQUEAR USUARIO\n\n"
            f"🆔 {uid}\n\n"
            "¿Confirmas el desbloqueo?",
            [
                ("✅ Confirmar", f"u:confirm:{code}"),
                ("❌ Cancelar", "u:menu")
            ]
        )

    if command == "confirm":
        state = await get_state(session)

        if (
            not state
            or state["action"] != "u_confirm"
            or state["data"].get("code") != parts[2]
        ):
            return (
                "❌ Confirmación vencida.",
                BACK
            )

        data = state["data"]
        uid = int(data["uid"])

        if uid == ADMIN_ID:
            await clear_state(session)

            return (
                "⛔ Operación protegida.",
                BACK
            )

        blocked = data["blocked"]

        updated = await api(
            session,
            "profiles",
            "PATCH",
            {
                "blocked": blocked,
                "blocked_at": now_utc() if blocked else None,
                "block_reason": (
                    data.get("reason")
                    if blocked
                    else None
                )
            },
            telegram_id=f"eq.{uid}",
            blocked="eq.false" if blocked else "eq.true"
        )

        if not updated:
            await clear_state(session)

            return (
                "⚠️ La cuenta ya cambió de estado.",
                BACK
            )

        await log_action(
            session,
            uid,
            "Bloqueo" if blocked else "Desbloqueo",
            {
                "reason": data.get("reason", "")
            }
        )

        await clear_state(session)

        return (
            "🚫 Usuario bloqueado correctamente."
            if blocked
            else "✅ Usuario desbloqueado correctamente.",
            [
                ("👤 Ver perfil", f"u:profile:{uid}"),
                ("👥 Usuarios", "u:menu")
            ]
        )

    return users_menu()


# PROCESAR MENSAJES ESCRITOS

async def users_text(session, user, text):
    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(session)

    if not state:
        return None

    action = state["action"]
    data = state["data"]

    text = text.strip()

    if action == "u_search":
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
                return (
                    "❌ ID o usuario inválido.",
                    CANCEL
                )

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
                "❌ Usuario no encontrado.\n\n"
                "Intenta nuevamente.",
                CANCEL
            )

        await clear_state(session)

        return await user_details(
            session,
            profile["telegram_id"]
        )

    if action == "u_reason":
        if not 3 <= len(text) <= 300:
            return (
                "⚠️ Escribe un motivo de "
                "3 a 300 caracteres.",
                CANCEL
            )

        uid = data["uid"]

        if uid == ADMIN_ID:
            await clear_state(session)

            return "⛔ Operación protegida.", BACK

        code = secrets.token_hex(6)

        await save_state(
            session,
            "u_confirm",
            {
                "uid": uid,
                "blocked": True,
                "reason": text,
                "code": code
            }
        )

        return (
            "⚠️ CONFIRMAR BLOQUEO\n\n"
            f"🆔 Usuario: {uid}\n"
            f"📝 Motivo: {text}\n\n"
            "¿Confirmas esta operación?",
            [
                ("🚫 Confirmar", f"u:confirm:{code}"),
                ("❌ Cancelar", "u:menu")
            ]
        )

    if action == "u_confirm":
        return (
            "⚠️ Utiliza los botones de confirmación.",
            CANCEL
        )

    return None
