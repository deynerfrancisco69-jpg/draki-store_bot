import os
import uuid

from admin_products import (
    api,
    save_state,
    get_state,
    clear_state
)

from admin_users import (
    format_date,
    count_rows,
    now_utc
)

ADMIN_ID = int(os.environ["ADMIN_ID"])


BACK = [
    ("⬅️ Pedidos", "u:o:menu"),
    ("🏠 Inicio", "home")
]

CANCEL = [
    ("❌ Cancelar", "u:o:menu")
]


# MENÚ ADMINISTRATIVO

def orders_menu():
    return (
        "🐉 DRAKI ADMIN\n\n"
        "📦 GESTIÓN DE PEDIDOS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "🧪 Modo de prueba\n\n"
        "Selecciona una opción.",
        [
            ("📦 Todos", "u:o:list:all:0"),
            ("🕐 Pendientes", "u:o:list:pending:0"),

            ("✅ Entregados", "u:o:list:delivered:0"),
            ("❌ Cancelados", "u:o:list:cancelled:0"),

            ("🔍 Buscar", "u:o:search"),
            ("📊 Estadísticas", "u:o:stats"),

            ("🛍️ Productos", "a:0"),
            ("⚙️ Admin", "admin")
        ]
    )


# LISTA DE PEDIDOS

async def order_list(
    session,
    mode,
    page=0
):
    params = {
        "order": "id.desc",
        "limit": "9",
        "offset": str(page * 8)
    }

    if mode in [
        "pending",
        "delivered",
        "cancelled"
    ]:
        params["status"] = f"eq.{mode}"

    rows = await api(
        session,
        "test_orders",
        **params
    )

    if not rows:
        return (
            "📭 No hay pedidos en esta sección.",
            BACK
        )

    icons = {
        "pending": "🕐",
        "delivered": "✅",
        "cancelled": "❌"
    }

    buttons = []

    for order in rows[:8]:
        icon = icons.get(
            order["status"],
            "📦"
        )

        buttons.append(
            (
                f"{icon} #{order['id']} "
                f"{order['product_name'][:20]}",
                f"u:o:view:{order['id']}"
            )
        )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"u:o:list:{mode}:{page-1}"
            )
        )

    if len(rows) > 8:
        buttons.append(
            (
                "Siguiente ➡️",
                f"u:o:list:{mode}:{page+1}"
            )
        )

    buttons += BACK

    return (
        "📦 PEDIDOS DE PRUEBA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📄 Página {page+1}\n\n"
        "Selecciona un pedido.",
        buttons
    )


# OBTENER PEDIDO

async def get_order(session, order_id):
    rows = await api(
        session,
        "test_orders",
        id=f"eq.{order_id}",
        limit="1"
    )

    return rows[0] if rows else None


# FICHA DE PEDIDO

async def order_details(session, order_id):
    order = await get_order(
        session,
        order_id
    )

    if not order:
        return "❌ Pedido inexistente.", BACK

    statuses = {
        "pending": "🕐 Pendiente",
        "delivered": "✅ Entregado",
        "cancelled": "❌ Cancelado"
    }

    delivery = (
        "⚡ Automática"
        if order["delivery_type"] == "automatic"
        else "👤 Manual"
    )

    text = (
        f"📦 PEDIDO #{order_id}\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "🧪 Pedido de prueba\n"
        f"👤 Cliente: {order['telegram_id']}\n"
        f"🛍️ Producto: {order['product_name']}\n"
        f"🚚 Entrega: {delivery}\n"
        f"📌 Estado: {statuses[order['status']]}\n\n"
        f"📅 Creado: "
        f"{format_date(order['created_at'])}"
    )

    buttons = []

    if order["status"] == "pending":
        buttons += [
            ("📤 Entregar", f"u:o:deliver:{order_id}"),
            ("❌ Cancelar", f"u:o:cancel:{order_id}")
        ]

    if order["status"] == "delivered":
        text += (
            "\n\n✅ ENTREGA COMPLETADA\n"
            f"📅 {format_date(order['delivered_at'])}\n\n"
            f"📝 {str(order.get('delivery_content') or '')[:1500]}"
        )

    buttons += BACK

    return text, buttons


# CREAR PEDIDO DE PRUEBA

async def test_preview(session, product_id):
    rows = await api(
        session,
        "products",
        id=f"eq.{product_id}",
        active="eq.true",
        limit="1"
    )

    if not rows:
        return "❌ Producto no disponible.", BACK

    product = rows[0]

    operation = uuid.uuid4().hex

    delivery = (
        "Automática"
        if product["delivery_type"] == "automatic"
        else "Manual"
    )

    return (
        "🧪 CONFIRMAR PEDIDO DE PRUEBA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"🛍️ {product['name_es']}\n"
        f"📦 Cantidad: 1\n"
        f"🚚 Entrega: {delivery}\n\n"
        "💵 Costo de prueba: 0.00\n\n"
        "No se modificará el saldo "
        "ni el inventario real.",
        [
            (
                "✅ Confirmar",
                f"u:o:buy:{product_id}:{operation}"
            ),
            (
                "❌ Cancelar",
                f"item:{product_id}"
            )
        ]
    )


async def create_test_order(
    session,
    user,
    product_id,
    operation
):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    result = await api(
        session,
        "rpc/draki_test_order",
        "POST",
        {
            "p_user": user["id"],
            "p_product": product_id,
            "p_operation": str(
                uuid.UUID(operation)
            )
        }
    )

    status = result.get("status")

    errors = {
        "duplicate": (
            "⚠️ Este pedido ya fue procesado."
        ),
        "no_stock": (
            "📭 Inventario de prueba agotado."
        ),
        "unavailable": (
            "❌ Producto no disponible."
        ),
        "unauthorized": (
            "⛔ Acceso denegado."
        )
    }

    if status != "ok":
        return (
            errors.get(
                status,
                "❌ Error al crear pedido."
            ),
            BACK
        )

    order_id = result["id"]

    if result["delivery"] == "automatic":
        return (
            "⚡ ENTREGA AUTOMÁTICA\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"🆔 Pedido #{order_id}\n"
            f"🛍️ {result['name']}\n"
            "✅ Entrega automática de prueba completada.\n\n"
            f"📦 Stock de prueba restante: "
            f"{result['available']}",
            [
                (
                    "📦 Ver pedido",
                    f"u:o:view:{order_id}"
                ),
                ("🏠 Inicio", "home")
            ]
        )

    return (
        "🔔 NUEVO PEDIDO MANUAL\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"🆔 Pedido #{order_id}\n"
        f"🛍️ {result['name']}\n"
        "🕐 Pendiente de entrega\n\n"
        f"📦 Stock de prueba restante: "
        f"{result['available']}",
        [
            ("📤 Entregar", f"u:o:deliver:{order_id}"),
            ("📦 Ver pedido", f"u:o:view:{order_id}"),
            ("🏠 Inicio", "home")
        ]
    )


# ESTADÍSTICAS

async def order_stats(session):
    total = await count_rows(
        session,
        "test_orders"
    )

    pending = await count_rows(
        session,
        "test_orders",
        status="eq.pending"
    )

    delivered = await count_rows(
        session,
        "test_orders",
        status="eq.delivered"
    )

    cancelled = await count_rows(
        session,
        "test_orders",
        status="eq.cancelled"
    )

    return (
        "📊 ESTADÍSTICAS DE PRUEBA\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"📦 Total: {total}\n"
        f"🕐 Pendientes: {pending}\n"
        f"✅ Entregados: {delivered}\n"
        f"❌ Cancelados: {cancelled}",
        [
            ("🔄 Actualizar", "u:o:stats"),
            ("⬅️ Volver", "u:o:menu")
        ]
    )


# BOTONES

async def orders_action(
    session,
    user,
    action
):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    if action == "u:o:menu":
        await clear_state(session)
        return orders_menu()

    parts = action.split(":")
    command = parts[2]

    if command == "list":
        return await order_list(
            session,
            parts[3],
            int(parts[4])
        )

    if command == "view":
        return await order_details(
            session,
            int(parts[3])
        )

    if command == "stats":
        return await order_stats(session)

    if command == "preview":
        return await test_preview(
            session,
            int(parts[3])
        )

    if command == "buy":
        return await create_test_order(
            session,
            user,
            int(parts[3]),
            parts[4]
        )

    if command == "search":
        await save_state(
            session,
            "o_search",
            {}
        )

        return (
            "🔍 BUSCAR PEDIDO\n\n"
            "Escribe el número del pedido.",
            CANCEL
        )

    if command == "deliver":
        order_id = int(parts[3])

        order = await get_order(
            session,
            order_id
        )

        if not order or order["status"] != "pending":
            return (
                "⚠️ Este pedido ya no está pendiente.",
                BACK
            )

        await save_state(
            session,
            "o_delivery",
            {"order_id": order_id}
        )

        return (
            f"📤 ENTREGAR PEDIDO #{order_id}\n\n"
            f"🛍️ {order['product_name']}\n\n"
            "Escribe el mensaje de entrega de prueba.",
            CANCEL
        )

    if command == "cancel":
        order_id = int(parts[3])

        return (
            f"⚠️ ¿Cancelar el pedido #{order_id}?",
            [
                (
                    "✅ Confirmar",
                    f"u:o:cancelok:{order_id}"
                ),
                (
                    "⬅️ Volver",
                    f"u:o:view:{order_id}"
                )
            ]
        )

    if command == "cancelok":
        order_id = int(parts[3])

        updated = await api(
            session,
            "test_orders",
            "PATCH",
            {"status": "cancelled"},
            id=f"eq.{order_id}",
            status="eq.pending"
        )

        if not updated:
            return (
                "⚠️ Pedido ya procesado.",
                BACK
            )

        await clear_state(session)

        return (
            "✅ Pedido cancelado.\n\n"
            "La unidad de prueba vuelve a estar disponible.",
            BACK
        )

    if command == "confirm":
        state = await get_state(session)

        if (
            not state
            or state["action"] != "o_confirm"
            or state["data"]["code"] != parts[3]
        ):
            return (
                "⚠️ Confirmación vencida.",
                BACK
            )

        data = state["data"]

        updated = await api(
            session,
            "test_orders",
            "PATCH",
            {
                "status": "delivered",
                "delivered_at": now_utc(),
                "delivered_by": ADMIN_ID,
                "delivery_content": data["content"]
            },
            id=f"eq.{data['order_id']}",
            status="eq.pending"
        )

        await clear_state(session)

        if not updated:
            return (
                "⚠️ Pedido ya procesado.",
                BACK
            )

        return (
            "✅ ENTREGA DE PRUEBA COMPLETADA\n\n"
            f"📦 Pedido #{data['order_id']}\n\n"
            f"📝 {data['content']}",
            [
                (
                    "📦 Ver pedido",
                    f"u:o:view:{data['order_id']}"
                ),
                ("🏠 Inicio", "home")
            ]
        )

    return orders_menu()


# MENSAJES

async def orders_text(session, user, text):
    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(session)

    if not state:
        return None

    action = state["action"]
    data = state["data"].copy()

    if not action.startswith("o_"):
        return None

    text = text.strip()

    if action == "o_search":
        if not text.isascii() or not text.isdigit():
            return "❌ Escribe un número.", CANCEL

        if len(text) > 18:
            return "❌ Número inválido.", CANCEL

        await clear_state(session)

        return await order_details(
            session,
            int(text)
        )

    if action == "o_delivery":
        if not 1 <= len(text) <= 1500:
            return (
                "❌ Máximo 1500 caracteres.",
                CANCEL
            )

        code = uuid.uuid4().hex[:16]

        data["content"] = text
        data["code"] = code

        await save_state(
            session,
            "o_confirm",
            data
        )

        return (
            "📤 CONFIRMAR ENTREGA\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"📦 Pedido #{data['order_id']}\n\n"
            f"📝 {text}\n\n"
            "¿Confirmas esta entrega de prueba?",
            [
                ("✅ Confirmar", f"u:o:confirm:{code}"),
                ("❌ Cancelar", "u:o:menu")
            ]
        )

    if action == "o_confirm":
        return (
            "Utiliza los botones para confirmar.",
            CANCEL
        )

    return None
