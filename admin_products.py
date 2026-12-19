import os
import secrets
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

ADMIN_ID = int(os.environ["ADMIN_ID"])
URL = os.environ["SUPABASE_URL"].strip().rstrip("/")
KEY = os.environ["SUPABASE_KEY"].strip()

HEADERS = {
    "apikey": KEY,
    "Prefer": "return=representation"
}

if KEY.startswith("eyJ"):
    HEADERS["Authorization"] = "Bearer " + KEY


# CONEXIÓN CON SUPABASE

async def api(session, table, method="GET", data=None, **params):
    headers = HEADERS.copy()

    if table == "admin_sessions" and method == "POST":
        headers["Prefer"] = (
            "resolution=merge-duplicates,"
            "return=representation"
        )

    async with session.request(
        method,
        URL + "/rest/v1/" + table,
        headers=headers,
        params=params,
        json=data,
        allow_redirects=False
    ) as response:

        if not 200 <= response.status < 300:
            raise RuntimeError(
                f"Supabase {table} HTTP {response.status}"
            )

        if response.status == 204:
            return []

        return await response.json()


# SESIONES ADMINISTRATIVAS

async def save_state(session, action, data):
    await api(
        session,
        "admin_sessions",
        "POST",
        {
            "telegram_id": ADMIN_ID,
            "action": action,
            "data": data,
            "updated_at": datetime.now(
                timezone.utc
            ).isoformat()
        },
        on_conflict="telegram_id"
    )


async def get_state(session):
    rows = await api(
        session,
        "admin_sessions",
        telegram_id=f"eq.{ADMIN_ID}",
        limit="1"
    )

    return rows[0] if rows else None


async def clear_state(session):
    await api(
        session,
        "admin_sessions",
        "DELETE",
        telegram_id=f"eq.{ADMIN_ID}"
    )


# MENÚ PRINCIPAL DE PRODUCTOS

def products_menu():
    return (
        "🐉 DRAKI ADMIN\n\n"
        "🛍️ GESTIÓN DE PRODUCTOS\n"
        "━━━━━━━━━━━━━━━━\n\n"
        "Selecciona una operación.",
        [
            ("➕ Producto", "p:new"),
            ("➕ Categoría", "p:newcat"),

            ("✏️ Producto", "p:edit"),
            ("✏️ Categoría", "p:editcat"),

            ("🗑️ Producto", "p:delete"),
            ("🗑️ Categoría", "p:deletecat"),

            ("📦 Pedidos", "p:orders"),
            ("📊 Inventario", "p:stock"),

            ("⬅️ Admin", "admin"),
            ("🏠 Inicio", "home")
        ]
    )


BACK = [
    ("⬅️ Volver", "p:menu"),
    ("🏠 Inicio", "home")
]

CANCEL = [
    ("❌ Cancelar", "p:menu")
]


# LISTAS DE PRODUCTOS Y CATEGORÍAS

async def show_list(session, mode, page=0):
    category_modes = [
        "new",
        "editcat",
        "deletecat",
        "movecat"
    ]

    is_category = mode in category_modes

    table = (
        "categories"
        if is_category
        else "products"
    )

    params = {
        "select": "id,name_es,active",
        "order": "id.asc",
        "limit": "9",
        "offset": str(page * 8)
    }

    if mode in ["new", "movecat"]:
        params["active"] = "eq.true"

    rows = await api(
        session,
        table,
        **params
    )

    if not rows and page == 0:
        return (
            "📭 No hay categorías disponibles."
            if is_category
            else "📭 No hay productos disponibles.",
            BACK
        )

    buttons = []

    for row in rows[:8]:
        icon = "🟢" if row["active"] else "🔴"

        buttons.append(
            (
                f"{icon} {row['name_es'][:35]}",
                f"p:pick:{mode}:{row['id']}"
            )
        )

    if page > 0:
        buttons.append(
            (
                "⬅️ Anterior",
                f"p:list:{mode}:{page-1}"
            )
        )

    if len(rows) > 8:
        buttons.append(
            (
                "Siguiente ➡️",
                f"p:list:{mode}:{page+1}"
            )
        )

    buttons += BACK

    title = (
        "📂 Selecciona una categoría"
        if is_category
        else "🛍️ Selecciona un producto"
    )

    return (
        f"{title}\n\n"
        f"📄 Página {page + 1}\n\n"
        "🟢 Activo\n"
        "🔴 Desactivado",
        buttons
    )


# CONSULTAR UN REGISTRO

async def get_item(session, table, item_id):
    rows = await api(
        session,
        table,
        id=f"eq.{item_id}",
        limit="1"
    )

    return rows[0] if rows else None


# EDITAR PRODUCTO

async def product_details(session, product_id):
    product = await get_item(
        session,
        "products",
        product_id
    )

    if not product:
        return "❌ Producto no encontrado.", BACK

    category = await get_item(
        session,
        "categories",
        product["category_id"]
    ) if product.get("category_id") else None

    category_name = (
        category["name_es"]
        if category
        else "Sin categoría"
    )

    status = (
        "🟢 Activo"
        if product["active"]
        else "🔴 Desactivado"
    )

    delivery = (
        "Automática"
        if product["delivery_type"] == "automatic"
        else "Manual"
    )

    text = (
        "🐉 EDITAR PRODUCTO\n\n"
        f"🆔 ID: {product_id}\n"
        f"🛍️ Nombre: {product['name_es']}\n"
        f"📂 Categoría: {category_name}\n"
        f"💵 Precio: {product['price']} "
        f"{product['currency']}\n"
        f"📦 Stock: {product['stock']}\n"
        f"🚚 Entrega: {delivery}\n"
        f"📊 Estado: {status}\n\n"
        f"📝 {str(product.get('description_es') or 'Sin descripción')[:1000]}"
    )

    buttons = [
        ("📝 Nombre", f"p:field:name_es:{product_id}"),
        ("📄 Descripción", f"p:field:description_es:{product_id}"),

        ("💵 Precio", f"p:field:price:{product_id}"),
        ("📦 Stock", f"p:field:stock:{product_id}"),

        ("📂 Categoría", f"p:move:{product_id}"),
        ("🚚 Entrega", f"p:delivery:{product_id}"),

        ("🖼️ Imagen", f"p:field:image_url:{product_id}"),
        ("💱 Moneda", f"p:field:currency:{product_id}"),

        ("🌐 Traducciones", f"p:translations:{product_id}"),
        ("🔄 Estado", f"p:toggle:{product_id}"),

        ("⬅️ Volver", "p:edit"),
        ("🏠 Inicio", "home")
    ]

    return text, buttons


# INVENTARIO

async def inventory(session, page=0):
    rows = await api(
        session,
        "products",
        select="id,name_es,stock,active,price,currency",
        order="id.asc",
        limit="9",
        offset=str(page * 8)
    )

    if not rows:
        return "📭 Inventario vacío.", BACK

    text = "📊 INVENTARIO\n━━━━━━━━━━━━━━━━\n\n"

    buttons = []

    for product in rows[:8]:
        icon = "🟢" if product["active"] else "🔴"

        text += (
            f"{icon} {product['name_es'][:60]}\n"
            f"📦 Stock: {product['stock']}\n"
            f"💵 {product['price']} "
            f"{product['currency']}\n\n"
        )

        buttons.append(
            (
                f"📦 {product['name_es'][:25]}",
                f"p:field:stock:{product['id']}"
            )
        )

    if page > 0:
        buttons.append(
            ("⬅️ Anterior", f"p:stock:{page-1}")
        )

    if len(rows) > 8:
        buttons.append(
            ("Siguiente ➡️", f"p:stock:{page+1}")
        )

    return text, buttons + BACK


# PEDIDOS

async def orders(session, page=0):
    rows = await api(
        session,
        "orders",
        select="id,telegram_id,total,currency,status,created_at",
        order="id.desc",
        limit="9",
        offset=str(page * 8)
    )

    if not rows:
        return "📭 Todavía no hay pedidos.", BACK

    text = "📦 PEDIDOS\n━━━━━━━━━━━━━━━━\n\n"

    for order in rows[:8]:
        text += (
            f"🆔 Pedido #{order['id']}\n"
            f"👤 Usuario: {order['telegram_id']}\n"
            f"💵 {order['total']} {order['currency']}\n"
            f"📌 Estado: {order['status']}\n"
            f"📅 {order['created_at'][:16]} UTC\n\n"
        )

    buttons = []

    if page > 0:
        buttons.append(
            ("⬅️ Anterior", f"p:orders:{page-1}")
        )

    if len(rows) > 8:
        buttons.append(
            ("Siguiente ➡️", f"p:orders:{page+1}")
        )

    return text, buttons + BACK


# VALIDAR PRECIOS

def valid_price(value):
    try:
        price = Decimal(value.replace(",", "."))

        if not price.is_finite():
            return None

        if price < 0 or price > Decimal("9999999999.99"):
            return None

        if price != price.quantize(Decimal("0.01")):
            return None

        return str(price.quantize(Decimal("0.01")))

    except (InvalidOperation, ValueError):
        return None


# ACCIONES DE LOS BOTONES

async def admin_action(session, user, action):
    if user["id"] != ADMIN_ID:
        return "⛔ Acceso denegado.", []

    if action in ["a:0", "p:menu"]:
        await clear_state(session)
        return products_menu()

    parts = action.split(":")

    if len(parts) < 2:
        return products_menu()

    command = parts[1]

    if command == "newcat":
        await save_state(session, "newcat", {})

        return (
            "📂 CREAR CATEGORÍA\n\n"
            "Escribe el nombre de la categoría.\n\n"
            "Ejemplo: Free Fire",
            CANCEL
        )

    if command in [
        "new",
        "edit",
        "editcat",
        "delete",
        "deletecat"
    ]:
        await clear_state(session)
        return await show_list(session, command)

    if command == "list":
        return await show_list(
            session,
            parts[2],
            int(parts[3])
        )

    if command == "stock":
        page = int(parts[2]) if len(parts) > 2 else 0
        return await inventory(session, page)

    if command == "orders":
        page = int(parts[2]) if len(parts) > 2 else 0
        return await orders(session, page)

    if command == "pick":
        mode = parts[2]
        item_id = int(parts[3])

        if mode == "new":
            category = await get_item(
                session,
                "categories",
                item_id
            )

            if not category or not category["active"]:
                return "❌ Categoría no disponible.", BACK

            await save_state(
                session,
                "new_name",
                {"category_id": item_id}
            )

            return (
                "🛍️ CREAR PRODUCTO\n\n"
                f"📂 {category['name_es']}\n\n"
                "Escribe el nombre del producto.",
                CANCEL
            )

        if mode == "edit":
            return await product_details(
                session,
                item_id
            )

        if mode == "editcat":
            category = await get_item(
                session,
                "categories",
                item_id
            )

            if not category:
                return "❌ Categoría inexistente.", BACK

            return (
                f"📂 {category['name_es']}\n\n"
                "Selecciona qué deseas editar.",
                [
                    ("🇪🇸 Español", f"p:catfield:name_es:{item_id}"),
                    ("🇺🇸 English", f"p:catfield:name_en:{item_id}"),
                    ("🇧🇷 Português", f"p:catfield:name_pt:{item_id}"),
                    ("🔄 Estado", f"p:cattoggle:{item_id}"),
                    ("⬅️ Volver", "p:editcat"),
                    ("🏠 Inicio", "home")
                ]
            )

        if mode == "movecat":
            state = await get_state(session)

            if not state or state["action"] != "move":
                return "❌ Operación vencida.", BACK

            product_id = state["data"]["id"]

            category = await get_item(
                session,
                "categories",
                item_id
            )

            if not category or not category["active"]:
                return "❌ Categoría no disponible.", BACK

            await api(
                session,
                "products",
                "PATCH",
                {"category_id": item_id},
                id=f"eq.{product_id}"
            )

            await clear_state(session)

            return await product_details(
                session,
                product_id
            )

        if mode in ["delete", "deletecat"]:
            table = (
                "products"
                if mode == "delete"
                else "categories"
            )

            item = await get_item(
                session,
                table,
                item_id
            )

            if not item:
                return "❌ Registro inexistente.", BACK

            code = secrets.token_hex(6)

            await save_state(
                session,
                "confirm_delete",
                {
                    "table": table,
                    "id": item_id,
                    "code": code
                }
            )

            return (
                "⚠️ CONFIRMAR ELIMINACIÓN\n\n"
                f"📌 {item['name_es']}\n\n"
                "¿Seguro que deseas eliminarlo?",
                [
                    ("✅ Confirmar", f"p:confirm:{code}"),
                    ("❌ Cancelar", "p:menu")
                ]
            )

    if command == "confirm":
        state = await get_state(session)

        if (
            not state
            or state["action"] != "confirm_delete"
            or state["data"]["code"] != parts[2]
        ):
            return "❌ Confirmación vencida.", BACK

        data = state["data"]
        table = data["table"]
        item_id = data["id"]

        if table == "categories":
            linked = await api(
                session,
                "products",
                category_id=f"eq.{item_id}",
                select="id",
                limit="1"
            )

            if linked:
                await clear_state(session)

                return (
                    "⚠️ Esta categoría tiene productos.\n\n"
                    "Muévelos primero a otra categoría.",
                    BACK
                )

        if table == "products":
            linked = await api(
                session,
                "orders",
                product_id=f"eq.{item_id}",
                select="id",
                limit="1"
            )

            if linked:
                await api(
                    session,
                    "products",
                    "PATCH",
                    {"active": False},
                    id=f"eq.{item_id}"
                )

                await clear_state(session)

                return (
                    "📦 Producto desactivado.\n\n"
                    "Se conservó porque tiene pedidos registrados.",
                    BACK
                )

        if table not in ["categories", "products"]:
            return "❌ Operación inválida.", BACK

        await api(
            session,
            table,
            "DELETE",
            id=f"eq.{item_id}"
        )

        await clear_state(session)

        return "✅ Eliminado correctamente.", BACK

    if command in ["field", "catfield"]:
        field = parts[2]
        item_id = int(parts[3])

        allowed = {
            "name_es",
            "name_en",
            "name_pt",
            "description_es",
            "description_en",
            "description_pt",
            "price",
            "stock",
            "image_url",
            "currency"
        }

        if field not in allowed:
            return "❌ Campo inválido.", BACK

        if command == "catfield" and not field.startswith("name_"):
            return "❌ Campo inválido.", BACK

        await save_state(
            session,
            "edit_field",
            {
                "table": (
                    "products"
                    if command == "field"
                    else "categories"
                ),
                "field": field,
                "id": item_id
            }
        )

        labels = {
            "name_es": "nombre en español",
            "name_en": "nombre en inglés",
            "name_pt": "nombre en portugués",
            "description_es": "descripción en español",
            "description_en": "descripción en inglés",
            "description_pt": "descripción en portugués",
            "price": "precio",
            "stock": "stock",
            "currency": "código de moneda, ejemplo MXN",
            "image_url": "enlace HTTPS de imagen"
        }

        return (
            f"✏️ Escribe el nuevo valor de "
            f"{labels[field]}.",
            CANCEL
        )

    if command in ["toggle", "cattoggle"]:
        item_id = int(parts[2])

        table = (
            "products"
            if command == "toggle"
            else "categories"
        )

        item = await get_item(
            session,
            table,
            item_id
        )

        if not item:
            return "❌ Registro inexistente.", BACK

        await api(
            session,
            table,
            "PATCH",
            {"active": not item["active"]},
            id=f"eq.{item_id}"
        )

        return "✅ Estado actualizado.", BACK

    if command == "move":
        await save_state(
            session,
            "move",
            {"id": int(parts[2])}
        )

        return await show_list(
            session,
            "movecat"
        )

    if command == "translations":
        item_id = int(parts[2])

        return (
            "🌐 TRADUCCIONES\n\n"
            "Selecciona el campo.",
            [
                ("🇺🇸 Nombre", f"p:field:name_en:{item_id}"),
                ("🇧🇷 Nombre", f"p:field:name_pt:{item_id}"),
                ("🇺🇸 Descripción", f"p:field:description_en:{item_id}"),
                ("🇧🇷 Descripción", f"p:field:description_pt:{item_id}"),
                ("⬅️ Volver", f"p:pick:edit:{item_id}")
            ]
        )

    if command == "delivery":
        item_id = int(parts[2])

        return (
            "🚚 Selecciona el tipo de entrega.",
            [
                ("👤 Manual", f"p:setdelivery:manual:{item_id}"),
                ("⚡ Automática", f"p:setdelivery:automatic:{item_id}")
            ] + BACK
        )

    if command == "setdelivery":
        delivery = parts[2]
        item_id = int(parts[3])

        if delivery not in ["manual", "automatic"]:
            return "❌ Tipo inválido.", BACK

        await api(
            session,
            "products",
            "PATCH",
            {"delivery_type": delivery},
            id=f"eq.{item_id}"
        )

        return await product_details(
            session,
            item_id
        )

    if command == "create":
        state = await get_state(session)

        if not state or state["action"] != "new_delivery":
            return "❌ Operación vencida.", BACK

        delivery = parts[2]

        if delivery not in ["manual", "automatic"]:
            return "❌ Tipo inválido.", BACK

        data = state["data"].copy()
        data["delivery_type"] = delivery
        data["currency"] = "MXN"
        data["active"] = True

        await api(
            session,
            "products",
            "POST",
            data
        )

        await clear_state(session)

        return (
            "✅ PRODUCTO CREADO\n\n"
            f"🛍️ {data['name_es']}\n"
            f"💵 {data['price']} MXN\n"
            f"📦 Stock: {data['stock']}\n"
            f"🚚 Entrega: {delivery}",
            BACK
        )

    return products_menu()


# MENSAJES ESCRITOS POR EL ADMINISTRADOR

async def admin_text(session, user, text):
    if user["id"] != ADMIN_ID:
        return None

    state = await get_state(session)

    if not state:
        return None

    action = state["action"]
    data = state["data"].copy()

    text = text.strip()

    if not text:
        return "❌ Escribe un valor válido.", CANCEL

    if action == "newcat":
        if len(text) > 60:
            return "❌ Máximo 60 caracteres.", CANCEL

        await api(
            session,
            "categories",
            "POST",
            {
                "name_es": text,
                "active": True
            }
        )

        await clear_state(session)

        return (
            "✅ Categoría creada correctamente.\n\n"
            f"📂 {text}",
            BACK
        )

    if action == "new_name":
        if len(text) > 100:
            return "❌ Máximo 100 caracteres.", CANCEL

        data["name_es"] = text

        await save_state(
            session,
            "new_description",
            data
        )

        return (
            "📝 Escribe la descripción del producto.",
            CANCEL
        )

    if action == "new_description":
        if len(text) > 1500:
            return "❌ Máximo 1500 caracteres.", CANCEL

        data["description_es"] = text

        await save_state(
            session,
            "new_price",
            data
        )

        return (
            "💵 Escribe el precio en MXN.\n\n"
            "Ejemplo: 25.50",
            CANCEL
        )

    if action == "new_price":
        price = valid_price(text)

        if price is None:
            return "❌ Precio inválido.", CANCEL

        data["price"] = price

        await save_state(
            session,
            "new_stock",
            data
        )

        return (
            "📦 Escribe la cantidad disponible.",
            CANCEL
        )

    if action == "new_stock":
        if (
            not text.isascii()
            or not text.isdigit()
            or len(text) > 9
        ):
            return "❌ Stock inválido.", CANCEL

        data["stock"] = int(text)

        await save_state(
            session,
            "new_delivery",
            data
        )

        return (
            "🚚 Selecciona el tipo de entrega.",
            [
                ("👤 Manual", "p:create:manual"),
                ("⚡ Automática", "p:create:automatic"),
                ("❌ Cancelar", "p:menu")
            ]
        )

    if action == "edit_field":
        field = data["field"]
        table = data["table"]
        item_id = data["id"]

        if table not in ["products", "categories"]:
            return "❌ Operación inválida.", BACK

        value = text

        if field == "price":
            value = valid_price(text)

            if value is None:
                return "❌ Precio inválido.", CANCEL

        elif field == "stock":
            if (
                not text.isascii()
                or not text.isdigit()
                or len(text) > 9
            ):
                return "❌ Stock inválido.", CANCEL

            value = int(text)

        elif field == "currency":
            if (
                len(text) != 3
                or not text.isascii()
                or not text.isalpha()
            ):
                return "❌ Usa un código como MXN.", CANCEL

            value = text.upper()

        elif field == "image_url":
            if not text.startswith("https://"):
                return "❌ Debe empezar con https://", CANCEL

            if len(text) > 1000:
                return "❌ Enlace demasiado largo.", CANCEL

        elif field.startswith("name_"):
            if len(text) > 100:
                return "❌ Máximo 100 caracteres.", CANCEL

        elif field.startswith("description_"):
            if len(text) > 1500:
                return "❌ Máximo 1500 caracteres.", CANCEL

        else:
            return "❌ Campo inválido.", BACK

        updated = await api(
            session,
            table,
            "PATCH",
            {field: value},
            id=f"eq.{item_id}"
        )

        await clear_state(session)

        if not updated:
            return "❌ Registro inexistente.", BACK

        return (
            "✅ Cambios guardados correctamente.",
            BACK
        )

    return (
        "⚠️ Utiliza los botones o cancela la operación.",
        CANCEL
    )
