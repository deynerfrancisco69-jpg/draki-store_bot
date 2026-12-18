import os, json, threading, time
from datetime import datetime
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
BOT_USERNAME = os.getenv("BOT_USERNAME", "DrakiStoreBot")
ADMIN_ID = 8034603788

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot Live!"

DATA_FILE = "data.json"

def load():
    try:
        with open(DATA_FILE) as f:
            return json.load(f)
    except:
        return {
            "categorias": ["Cuentas", "Recargas", "Juegos"],
            "productos": {
                "1": {
                    "nombre": "Netflix 1 Mes",
                    "categoria": "Cuentas",
                    "precio": 5000,
                    "stock": 10,
                    "desc": "Cuenta Netflix 1 mes"
                }
            },
            "tasas": {"USD": 1, "CRC": 510, "MXN": 17},
            "users": {},
            "config": {
                "soporte_txt": "Escríbenos, te respondemos rápido.",
                "sobre_txt": "Draki Store - Tienda digital rápida.",
                "recompensa_usd": 5,
                "referidos_necesarios": 3,
                "recarga_min_usd": 10,
                "binance_txt": "Binance Pay ID: 123456789",
                "spei_txt": "CLABE SPEI: 012345678901234567",
                "whatsapp": "",
                "canal": ""
            },
            "vip_config": [
                {"nombre": "Común", "min_recarga_usd": 0, "descuento": 0},
                {"nombre": "Plata", "min_recarga_usd": 1000, "descuento": 5},
                {"nombre": "Oro", "min_recarga_usd": 3000, "descuento": 10}
            ],
            "pedidos": [],
            "recargas": [],
            "ref_config": {"referidos_necesarios": 3, "recompensa_usd": 5}
        }

def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(DATA, f, indent=2)
    os.replace(tmp, DATA_FILE)

DATA = load()

if "users" not in DATA:
    DATA["users"] = {}
if "config" not in DATA:
    DATA["config"] = {
        "soporte_txt": "Escríbenos, te respondemos rápido.",
        "sobre_txt": "Draki Store - Tienda digital rápida.",
        "recompensa_usd": 5,
        "referidos_necesarios": 3,
        "recarga_min_usd": 10,
        "binance_txt": "Binance Pay ID: 123456789",
        "spei_txt": "CLABE SPEI: 012345678901234567",
        "whatsapp": "",
        "canal": ""
    }
if "tasas" not in DATA or not DATA["tasas"]:
    DATA["tasas"] = {"USD": 1, "CRC": 510, "MXN": 17}
if "whatsapp" not in DATA:
    DATA["whatsapp"] = DATA["config"].get("whatsapp", "")
if "canal" not in DATA:
    DATA["canal"] = DATA["config"].get("canal", "")
if "ref_config" not in DATA:
    DATA["ref_config"] = {
        "referidos_necesarios": DATA["config"].get("referidos_necesarios", 3),
        "recompensa_usd": DATA["config"].get("recompensa_usd", 5)
    }
if "pedidos" not in DATA:
    DATA["pedidos"] = []
if "recargas" not in DATA:
    DATA["recargas"] = []
if "vip_config" not in DATA or not DATA["vip_config"]:
    DATA["vip_config"] = [
        {"nombre": "Común", "min_recarga_usd": 0, "descuento": 0},
        {"nombre": "Plata", "min_recarga_usd": 1000, "descuento": 5},
        {"nombre": "Oro", "min_recarga_usd": 3000, "descuento": 10}
    ]

def get_user(uid, username=""):
    uid = str(uid)
    if uid not in DATA["users"]:
        DATA["users"][uid] = {
            "saldo": 0,
            "moneda": "USD",
            "carrito": [],
            "historial": [],
            "total_recargado_usd": 0,
            "referidos": []
        }
    if username:
        DATA["users"][uid]["username"] = username
    if "fecha_registro" not in DATA["users"][uid]:
        DATA["users"][uid]["fecha_registro"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return DATA["users"][uid]

def precio_en_moneda(monto, moneda):
    if moneda == "USD":
        return monto
    return round(monto * DATA["tasas"].get(moneda, 1), 2)

def get_vip(u):
    nivel = DATA["vip_config"][0]
    for v in DATA["vip_config"]:
        if u.get("total_recargado_usd", 0) >= v["min_recarga_usd"]:
            nivel = v
    return nivel

def grid_btns(btns):
    rows = []
    for i in range(0, len(btns), 2):
        rows.append(btns[i:i+2])
    return rows
    def main_menu(uid):
        u = get_user(uid)
    btns = [
        InlineKeyboardButton("🛍 Tienda", callback_data="tienda"),
        InlineKeyboardButton("🛒 Carrito", callback_data="carrito"),
        InlineKeyboardButton("💰 Cartera", callback_data="cartera"),
        InlineKeyboardButton("👤 Perfil", callback_data="perfil"),
        InlineKeyboardButton("🎁 Referidos", callback_data="referidos"),
        InlineKeyboardButton("⭐ VIP", callback_data="vip"),
        InlineKeyboardButton("🛠 Soporte", callback_data="soporte"),
        InlineKeyboardButton("ℹ️ Sobre", callback_data="sobre"),
        InlineKeyboardButton("💱 Moneda", callback_data="moneda")
    ]
    if uid == ADMIN_ID:
        btns.append(InlineKeyboardButton("👑 Admin Panel", callback_data="admin"))
    rows = grid_btns(btns)
    return InlineKeyboardMarkup(rows)

def back_kb(dest="menu"):
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data=dest)]])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args
    u = get_user(user.id, user.username or "")
    if args and args[0].startswith("ref_"):
        ref_id = args[0].replace("ref_", "")
        if ref_id != str(user.id) and not u.get("referred_by"):
            u["referred_by"] = ref_id
            save()
    txt = (
        f"👋 Hola {user.first_name}!\n\n"
        f"Bienvenido a *Draki Store* 🛍️\n"
        f"Saldo: {u.get('saldo', 0)} USD\n"
        f"Moneda: {u.get('moneda', 'USD')}\n"
    )
    await update.message.reply_text(txt, reply_markup=main_menu(user.id), parse_mode="Markdown")

async def show_tienda(update, query):
    kb = []
    for cat in DATA.get("categorias", []):
        kb.append([InlineKeyboardButton(f"📦 {cat}", callback_data=f"cat_{cat}")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
    await query.edit_message_text(
        "🛍 *Tienda - Categorías*\n\nElegí una categoría:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

async def show_cat(update, query, cat):
    u = get_user(query.from_user.id)
    m = u.get("moneda", "USD")
    kb = []
    for pid, p in DATA.get("productos", {}).items():
        if p.get("categoria") == cat:
            pr = precio_en_moneda(p["precio"], m)
            kb.append([InlineKeyboardButton(
                f"{p['nombre']} - {pr} {m} ({p.get('stock', 0)})",
                callback_data=f"prod_{pid}"
            )])
    if not kb:
        kb.append([InlineKeyboardButton("Sin productos aún", callback_data="tienda")])
    kb.append([InlineKeyboardButton("📦 Categorías", callback_data="tienda")])
    kb.append([InlineKeyboardButton("🏠 Menú", callback_data="menu")])
    await query.edit_message_text(
        f"📦 *{cat}*\n\nElegí un producto:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

async def show_prod(update, query, pid):
    p = DATA.get("productos", {}).get(pid)
    if not p:
        await query.answer("No encontrado")
        return
    u = get_user(query.from_user.id)
    m = u.get("moneda", "USD")
    pr = precio_en_moneda(p["precio"], m)
    vip = get_vip(u)
    pr_final = round(pr * (1 - vip["descuento"] / 100), 2) if vip.get("descuento") else pr
    txt = (
        f"*{p['nombre']}*\n\n"
        f"📝 {p.get('desc', '')}\n"
        f"📦 Categoría: {p.get('categoria', '')}\n"
        f"💵 Precio: {pr} {m}\n"
        f"⭐ VIP: {vip['nombre']} (-{vip['descuento']}%)\n"
        f"💰 Final: {pr_final} {m}\n"
        f"📊 Stock: {p.get('stock', 0)}"
    )
    kb = [
        [InlineKeyboardButton("🛒 Agregar", callback_data=f"add_{pid}")],
        [InlineKeyboardButton("⬅️ Volver", callback_data=f"cat_{p.get('categoria', '')}")],
        [InlineKeyboardButton("🏠 Menú", callback_data="menu")]
    ]
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def show_carrito(update, query):
    u = get_user(query.from_user.id)
    m = u.get("moneda", "USD")
    cart = u.get("carrito", [])
    if not cart:
        await query.edit_message_text("🛒 Carrito vacío.", reply_markup=back_kb())
        return
    total = 0
    txt = "🛒 *Tu Carrito:*\n\n"
    kb = []
    for pid in cart:
        p = DATA["productos"].get(pid)
        if p:
            pr = precio_en_moneda(p["precio"], m)
            total += pr
            txt += f"• {p['nombre']} - {pr} {m}\n"
            kb.append([InlineKeyboardButton(f"❌ {p['nombre']}", callback_data=f"del_{pid}")])
    txt += f"\n*Total: {total} {m}*"
    kb.append([InlineKeyboardButton("💳 Pagar Carrito", callback_data="checkout")])
    kb.append([InlineKeyboardButton("🧹 Vaciar", callback_data="clear_cart")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def do_buy(update, query, pid_list):
    u = get_user(query.from_user.id)
    vip = get_vip(u)
    total_usd = 0
    nombres = []
    for pid in pid_list:
        p = DATA["productos"].get(pid)
        if p and p.get("stock", 0) > 0:
            total_usd += p["precio"]
            nombres.append(p["nombre"])
    if not nombres:
        await query.answer("Sin stock")
        return
    total_usd = int(total_usd * (1 - vip["descuento"] / 100))
    if u.get("saldo", 0) < total_usd:
        await query.edit_message_text(
            f"❌ Sin saldo.\nNecesitas: {total_usd} USD\nTu saldo: {u.get('saldo', 0)} USD",
            reply_markup=back_kb("carrito")
        )
        return
    for pid in pid_list:
        p = DATA["productos"].get(pid)
        if p:
            p["stock"] = max(0, p.get("stock", 0) - 1)
    u["saldo"] -= total_usd
    u["carrito"] = []
    pedido = {
        "id": len(DATA["pedidos"]) + 1,
        "user": query.from_user.id,
        "username": query.from_user.username or "",
        "productos": nombres,
        "total_usd": total_usd,
        "estado": "Pendiente",
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    DATA["pedidos"].append(pedido)
    u.setdefault("historial", []).append(f"Compra: {', '.join(nombres)} (-{total_usd} USD)")
    save()
    await query.edit_message_text(
        f"✅ *Compra exitosa!*\n\nPedido #{pedido['id']}\n{', '.join(nombres)}\nTotal: {total_usd} USD",
        reply_markup=back_kb(),
        parse_mode="Markdown"
    )
    try:
        await context_bot.send_message(
            chat_id=ADMIN_ID,
            text=f"🛒 Nuevo pedido #{pedido['id']} de @{query.from_user.username or query.from_user.id}"
        )
    except:
        pass
        async def show_cartera(update, query):
    u = get_user(query.from_user.id)
    m = u.get("moneda", "USD")
    vip = get_vip(u)
    link = f"https://t.me/{BOT_USERNAME}?start=ref_{query.from_user.id}"
    txt = (
        f"💰 *Cartera*\n\n"
        f"Saldo: {u.get('saldo', 0)} {m}\n"
        f"Moneda: {m}\n"
        f"VIP: {vip['nombre']} (-{vip['descuento']}%)\n"
        f"Total recargado: {u.get('total_recargado_usd', 0)} USD\n"
        f"Tu link de referido: {link}"
    )
    await query.edit_message_text(
        txt,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("💳 Recargar", callback_data="recargar")],
            [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]
        ]),
        parse_mode="Markdown"
    )

async def show_perfil(update, query):
    u = get_user(query.from_user.id)
    txt = (
        f"👤 *Perfil*\n\n"
        f"ID: {query.from_user.id}\n"
        f"Usuario: @{query.from_user.username or 'sin usuario'}\n"
        f"Saldo: {u.get('saldo', 0)} {u.get('moneda', 'USD')}\n"
        f"Moneda: {u.get('moneda', 'USD')}"
    )
    await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")

async def show_referidos(update, query):
    u = get_user(query.from_user.id)
    cfg = DATA["ref_config"]
    link = f"https://t.me/{BOT_USERNAME}?start=ref_{query.from_user.id}"
    count = sum(1 for x in DATA["users"].values() if x.get("referred_by") == str(query.from_user.id))
    txt = (
        f"🎁 *Sistema de Referidos*\n\n"
        f"Tu link: {link}\n"
        f"Referidos que recargaron: {count}\n"
        f"Necesitas: {cfg['referidos_necesarios']} referidos para {cfg['recompensa_usd']} USD"
    )
    await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")

async def show_vip(update, query):
    u = get_user(query.from_user.id)
    vip = get_vip(u)
    txt = f"⭐ *Niveles VIP*\n\nTu nivel actual: {vip['nombre']}\n\n"
    for v in DATA["vip_config"]:
        marca = "✅" if v["nombre"] == vip["nombre"] else ""
        txt += f"{marca} *{v['nombre']}* - Mín: {v['min_recarga_usd']} USD - Desc: {v['descuento']}%\n"
    await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")

async def show_recargar(update, query):
    cfg = DATA["config"]
    txt = f"💳 *Recargar Saldo*\n\nMínimo: {cfg.get('recarga_min_usd', 10)} USD\nElegí método:"
    kb = [
        [InlineKeyboardButton("🟡 Binance", callback_data="rec_binance")],
        [InlineKeyboardButton("🏦 Transferencia / SPEI", callback_data="rec_spei")]
    ]
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global context_bot
    context_bot = context.bot
    query = update.callback_query
    try:
        await query.answer()
        data = query.data
        uid = query.from_user.id
        u = get_user(uid, query.from_user.username or "")

        if data == "menu":
            await start(update, context)
            return
        elif data == "tienda":
            await show_tienda(update, query)
            return
        elif data.startswith("cat_"):
            await show_cat(update, query, data.replace("cat_", ""))
            return
        elif data == "carrito":
            await show_carrito(update, query)
            return
        elif data == "cartera":
            await show_cartera(update, query)
            return
        elif data == "perfil":
            await show_perfil(update, query)
            return
        elif data == "referidos":
            await show_referidos(update, query)
            return
        elif data == "vip":
            await show_vip(update, query)
            return
        elif data == "sobre":
            await query.edit_message_text(
                f"ℹ️ *Sobre Nosotros*\n\n{DATA['config'].get('sobre_txt', '')}",
                reply_markup=back_kb(),
                parse_mode="Markdown"
            )
            return
        elif data == "soporte":
            cfg = DATA.get("config", {})
            txt = (
                f"🛠 *Soporte*\n\n{cfg.get('soporte_txt', '')}\n\n"
                f"WhatsApp: {DATA.get('whatsapp', '') or cfg.get('whatsapp', '')}\n"
                f"Canal: {DATA.get('canal', '') or cfg.get('canal', '')}"
            )
            await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")
            return
        elif data == "moneda":
            kb = []
            for mon in DATA.get("tasas", {}).keys():
                kb.append([InlineKeyboardButton(mon, callback_data=f"mon_{mon}")])
            if not kb:
                kb.append([InlineKeyboardButton("USD", callback_data="mon_USD")])
            kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
            await query.edit_message_text(
                "💱 Elegí moneda:",
                reply_markup=InlineKeyboardMarkup(kb)
            )
            return
        elif data.startswith("mon_"):
            u["moneda"] = data.replace("mon_", "")
            save()
            await query.edit_message_text(
                f"✅ Moneda: {u['moneda']}",
                reply_markup=back_kb()
            )
            return
        elif data.startswith("prod_"):
            await show_prod(update, query, data.replace("prod_", ""))
            return
        elif data.startswith("add_"):
            pid = data.replace("add_", "")
            if pid not in u.get("carrito", []):
                u.setdefault("carrito", []).append(pid)
                save()
            await query.answer("Agregado ✅")
            await show_carrito(update, query)
            return
        elif data.startswith("del_"):
            pid = data.replace("del_", "")
            if pid in u.get("carrito", []):
                u["carrito"].remove(pid)
                save()
            await show_carrito(update, query)
            return
        elif data == "clear_cart":
            u["carrito"] = []
            save()
            await show_carrito(update, query)
            return
        elif data.startswith("buy_"):
            await do_buy(update, query, [data.replace("buy_", "")])
            return
        elif data == "checkout":
            await do_buy(update, query, list(u.get("carrito", [])))
            return
        elif data == "recargar":
            await show_recargar(update, query)
            return
        elif data == "rec_binance":
            context.user_data["esperando"] = "recarga_monto"
            context.user_data["rec_metodo"] = "Binance"
            cfg = DATA.get("config", {})
            await query.edit_message_text(
                f"🟡 *Binance*\n\n{cfg.get('binance_txt', '')}\n\n"
                f"Mínimo: {cfg.get('recarga_min_usd', 10)} USD\n"
                f"¿Cuánto deseas recargar? (solo número, ej: 50)",
                reply_markup=back_kb("recargar"),
                parse_mode="Markdown"
            )
            return
        elif data == "rec_spei":
            context.user_data["esperando"] = "recarga_monto"
            context.user_data["rec_metodo"] = "SPEI"
            cfg = DATA.get("config", {})
            await query.edit_message_text(
                f"🏦 *Transferencia / SPEI*\n\n{cfg.get('spei_txt', '')}\n\n"
                f"Mínimo: {cfg.get('recarga_min_usd', 10)} USD\n"
                f"¿Cuánto deseas recargar? (solo número, ej: 50)",
                reply_markup=back_kb("recargar"),
                parse_mode="Markdown"
            )
            return
            elif data == "admin":
    if uid != ADMIN_ID:
        await query.answer("No sos admin")
        return
    kb = [
        [InlineKeyboardButton("📦 Gestionar Productos", callback_data="adm_prod_cat")],
        [InlineKeyboardButton("💰 Gestionar Saldo", callback_data="adm_saldo")],
        [InlineKeyboardButton("💱 Gestionar Monedas", callback_data="adm_monedas")],
        [InlineKeyboardButton("🎁 Referidos y VIP", callback_data="adm_ref")],
        [InlineKeyboardButton("🛠 Configuración", callback_data="adm_config")],
        [InlineKeyboardButton("👥 Usuarios", callback_data="adm_users")],
        [InlineKeyboardButton("🧾 Pedidos Pendientes", callback_data="adm_pedidos")],
        [InlineKeyboardButton("💳 Recargas Pendientes", callback_data="adm_recargas")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]
    ]
    await query.edit_message_text(
        "👑 *Admin Panel*\n\nElegí una opción:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data == "adm_prod_cat":
    kb = []
    for cat in DATA.get("categorias", []):
        kb.append([InlineKeyboardButton(f"📁 {cat}", callback_data=f"adm_prod_cat_{cat}")])
    kb.append([InlineKeyboardButton("➕ Agregar Categoría", callback_data="adm_cat_add")])
    kb.append([InlineKeyboardButton("🗑 Eliminar Categoría", callback_data="adm_cat_del")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin")])
    await query.edit_message_text(
        "📦 *Gestionar Productos*\n\nElegí una categoría:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data.startswith("adm_prod_cat_"):
    cat = data.replace("adm_prod_cat_", "")
    kb = [
        [InlineKeyboardButton("➕ Agregar Producto", callback_data=f"adm_prod_add_{cat}")],
        [InlineKeyboardButton("✏️ Editar Producto", callback_data=f"adm_prod_list_edit_{cat}_0")],
        [InlineKeyboardButton("🗑 Eliminar Producto", callback_data=f"adm_prod_list_del_{cat}_0")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="adm_prod_cat")]
    ]
    await query.edit_message_text(
        f"📦 *{cat}*\n\nElegí una acción:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data.startswith("adm_prod_list_"):
    parts = data.split("_")
    accion = parts[3] if len(parts) > 3 else "edit"
    cat = parts[4] if len(parts) > 4 else None
    page = int(parts[5]) if len(parts) > 5 else 0
    ids = [pid for pid, p in DATA.get("productos", {}).items() if not cat or p.get("categoria") == cat]
    per = 5
    chunk = ids[page*per:(page+1)*per]
    kb = []
    for pid in chunk:
        p = DATA["productos"][pid]
        kb.append([InlineKeyboardButton(f"{p['nombre']} - {p['precio']} USD", callback_data=f"adm_prod_{accion}_{cat}_{pid}")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ Anterior", callback_data=f"adm_prod_list_{accion}_{cat}_{page-1}"))
    if (page+1)*per < len(ids):
        nav.append(InlineKeyboardButton("Siguiente ➡️", callback_data=f"adm_prod_list_{accion}_{cat}_{page+1}"))
    if nav:
        kb.append(nav)
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data=f"adm_prod_cat_{cat}" if cat else "adm_prod_cat")])
    titulo = "Editar" if accion == "edit" else "Eliminar"
    await query.edit_message_text(
        f"📦 *{titulo} producto* ({cat or 'Todos'}) - Pág {page+1}",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data.startswith("adm_prod_add_"):
    cat = data.replace("adm_prod_add_", "")
    context.user_data["esperando"] = "adm_prod_add_cat"
    context.user_data["prod_cat"] = cat
    await query.edit_message_text(
        f"➕ *Agregar producto en {cat}*\n\nEscribí así:\nNombre | Precio | Stock | Descripción",
        reply_markup=back_kb(f"adm_prod_cat_{cat}"),
        parse_mode="Markdown"
    )
    return
elif data.startswith("adm_prod_edit_") or data.startswith("adm_prod_del_"):
    parts = data.split("_")
    accion = parts[2]
    pid = parts[4] if len(parts) > 4 else None
    if not pid or pid not in DATA.get("productos", {}):
        await query.answer("Producto no encontrado")
        return
    p = DATA["productos"][pid]
    if accion == "edit":
        context.user_data["esperando"] = f"edit_prod_{pid}"
        await query.edit_message_text(
            f"✏️ *Editando:* {p.get('nombre', '')}\n\nEscribí así:\nNombre | Categoría | Precio | Stock | Descripción",
            reply_markup=back_kb("adm_prod_cat"),
            parse_mode="Markdown"
        )
    else:
        cat = p.get("categoria", "")
        del DATA["productos"][pid]
        save()
        await query.answer("Eliminado ✅")
        await query.edit_message_text(
            "🗑 Producto eliminado.",
            reply_markup=back_kb(f"adm_prod_cat_{cat}")
        )
    return
elif data == "adm_cat_add":
    context.user_data["esperando"] = "add_cat"
    await query.edit_message_text(
        "➕ Escribí el nombre de la nueva categoría:",
        reply_markup=back_kb("adm_prod_cat")
    )
    return
elif data == "adm_cat_del":
    kb = [[InlineKeyboardButton(f"🗑 {c}", callback_data=f"del_cat_{c}")] for c in DATA.get("categorias", [])]
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_prod_cat")])
    await query.edit_message_text(
        "🗑 Seleccioná la categoría a eliminar:",
        reply_markup=InlineKeyboardMarkup(kb)
    )
    return
elif data.startswith("del_cat_"):
    cat = data.replace("del_cat_", "")
    if cat in DATA.get("categorias", []):
        DATA["categorias"].remove(cat)
        save()
    await query.answer("Eliminada ✅")
    await query.edit_message_text(
        f"🗑 Categoría eliminada: {cat}",
        reply_markup=back_kb("adm_prod_cat")
    )
    return
elif data == "adm_saldo":
    kb = [
        [InlineKeyboardButton("➕ Agregar Saldo", callback_data="adm_saldo_add")],
        [InlineKeyboardButton("✏️ Editar Saldo", callback_data="adm_saldo_edit")],
        [InlineKeyboardButton("➖ Quitar Saldo", callback_data="adm_saldo_del")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin")]
    ]
    await query.edit_message_text(
        "💰 *Gestión de Saldo*\n\nElegí una acción:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data in ("adm_saldo_add", "adm_saldo_edit", "adm_saldo_del"):
    action = data.split("_")[2]
    context.user_data["esperando"] = f"saldo_{action}"
    ejemplos = {"add": "50", "edit": "100", "del": "20"}
    await query.edit_message_text(
        f"✏️ Escribí el ID del usuario y el monto separados por espacio.\nEjemplo: `8034603788 {ejemplos[action]}`",
        reply_markup=back_kb("adm_saldo"),
        parse_mode="Markdown"
    )
    return
elif data == "adm_monedas":
    txt = "💱 *Gestión Monedas*\n\nTasas actuales (Cuánto vale 1 USD en cada moneda):\n"
    for k, v in DATA.get("tasas", {}).items():
        txt += f"• {k}: {v}\n"
    kb = [
        [InlineKeyboardButton("✏️ Editar Tasa", callback_data="adm_edit_tasa")],
        [InlineKeyboardButton("➕ Agregar Moneda", callback_data="adm_add_moneda")],
        [InlineKeyboardButton("🗑 Eliminar Moneda", callback_data="adm_del_moneda")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin")]
    ]
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    return
elif data == "adm_edit_tasa":
    context.user_data["esperando"] = "edit_tasa"
    await query.edit_message_text(
        "✏️ Escribí así:\nMONEDA | Valor\nEjemplo: USD | 1",
        reply_markup=back_kb("adm_monedas")
    )
    return
elif data == "adm_add_moneda":
    context.user_data["esperando"] = "add_moneda"
    await query.edit_message_text(
        "➕ Escribí así:\nMONEDA | Valor\nEjemplo: EUR | 550",
        reply_markup=back_kb("adm_monedas")
    )
    return
elif data == "adm_del_moneda":
    context.user_data["esperando"] = "del_moneda"
    await query.edit_message_text(
        "🗑 Escribí la moneda a eliminar, ejemplo: EUR",
        reply_markup=back_kb("adm_monedas")
    )
    return
elif data == "adm_ref":
    cfg = DATA.get("ref_config", {})
    txt = (
        f"🎁 *Referidos y VIP*\n\n"
        f"Referidos: {cfg.get('referidos_necesarios', 3)} - Recompensa: {cfg.get('recompensa_usd', 5)} USD\n\n"
    )
    for v in DATA.get("vip_config", []):
        txt += f"• {v['nombre']}: Min {v['min_recarga_usd']} USD - {v['descuento']}%\n"
    kb = [
        [InlineKeyboardButton("✏️ Editar Referidos", callback_data="adm_edit_ref")],
        [InlineKeyboardButton("✏️ Editar VIP", callback_data="adm_edit_vip")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin")]
    ]
    await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    return
elif data == "adm_edit_ref":
    context.user_data["esperando"] = "edit_ref"
    await query.edit_message_text(
        "✏️ Escribí así:\nReferidos Necesarios | Recompensa USD\nEjemplo: 3 | 5",
        reply_markup=back_kb("adm_ref")
    )
    return
elif data == "adm_edit_vip":
    context.user_data["esperando"] = "edit_vip"
    await query.edit_message_text(
        "✏️ Escribí uno por línea:\nNombre | Min USD | Descuento %\nEjemplo:\nPlata | 1000 | 5",
        reply_markup=back_kb("adm_ref")
    )
    return
elif data == "adm_config":
    kb = [
        [InlineKeyboardButton("✏️ Texto Soporte", callback_data="adm_cfg_soporte")],
        [InlineKeyboardButton("✏️ Texto Sobre", callback_data="adm_cfg_sobre")],
        [InlineKeyboardButton("✏️ Contacto", callback_data="adm_cfg_contacto")],
        [InlineKeyboardButton("✏️ Recarga", callback_data="adm_cfg_recarga")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin")]
    ]
    await query.edit_message_text(
        "🛠 *Configuración*",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )
    return
elif data == "adm_cfg_soporte":
    context.user_data["esperando"] = "cfg_soporte"
    await query.edit_message_text(
        "✏️ Escribí el nuevo texto de Soporte:",
        reply_markup=back_kb("adm_config")
    )
    return
elif data == "adm_cfg_sobre":
    context.user_data["esperando"] = "cfg_sobre"
    await query.edit_message_text(
        "✏️ Escribí el nuevo texto de Sobre Nosotros:",
        reply_markup=back_kb("adm_config")
    )
    return
elif data == "adm_cfg_contacto":
    context.user_data["esperando"] = "cfg_contacto"
    await query.edit_message_text(
        "✏️ Escribí así:\nWhatsApp | Canal\nEjemplo: https://wa.me/50612345678 | https://t.me/micanal",
        reply_markup=back_kb("adm_config")
    )
    return
elif data == "adm_cfg_recarga":
    context.user_data["esperando"] = "cfg_recarga"
    await query.edit_message_text(
        "✏️ Escribí así:\nMínimo USD | Texto Binance | Texto SPEI\nEjemplo: 10 | Binance Pay ID: 123 | CLABE: 456",
        reply_markup=back_kb("adm_config")
    )
        elif data == "adm_users":
            txt = "👥 *Usuarios*\n\n"
            users = list(DATA.get("users", {}).items())[-20:]
            for uid2, uu in users:
                txt += f"• {uu.get('username', '-')} | ID {uid2} | Saldo {uu.get('saldo', 0)} | Recargado {uu.get('total_recargado_usd', 0)} USD\n"
            await query.edit_message_text(
                txt,
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data="admin")]]),
                parse_mode="Markdown"
            )
            return
        elif data == "adm_pedidos":
            pend = [p for p in DATA.get("pedidos", []) if p.get("estado") == "Pendiente"]
            if not pend:
                await query.edit_message_text("No hay pedidos pendientes.", reply_markup=back_kb("admin"))
                return
            txt = "🧾 *Pedidos Pendientes:*\n\n"
            kb = []
            for p in pend[-10:]:
                txt += f"#{p['id']} - @{p.get('username', '')} - {', '.join(p.get('productos', []))} - {p.get('total_usd', 0)} USD\n"
                kb.append([InlineKeyboardButton(f"✅ Entregar #{p['id']}", callback_data=f"entregar_{p['id']}")])
            kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin")])
            await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
            return
        elif data.startswith("entregar_"):
            pid = data.replace("entregar_", "")
            for p in DATA.get("pedidos", []):
                if str(p.get("id")) == str(pid):
                    p["estado"] = "Entregado"
            save()
            await query.answer("Entregado ✅")
            await query.edit_message_text("✅ Pedido entregado.", reply_markup=back_kb("adm_pedidos"))
            return
        elif data == "adm_recargas":
            pend = [r for r in DATA.get("recargas", []) if r.get("estado") == "Pendiente"]
            if not pend:
                await query.edit_message_text("No hay recargas pendientes.", reply_markup=back_kb("admin"))
                return
            txt = "💳 *Recargas Pendientes:*\n\n"
            kb = []
            for r in pend:
                txt += f"#{r['id']} - @{r.get('username', '')} - {r.get('monto', 0)} USD - {r.get('metodo', '')}\n"
                kb.append([InlineKeyboardButton(f"✅ Aprobar #{r['id']}", callback_data=f"aprobar_{r['id']}")])
            kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin")])
            await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
            return
        elif data.startswith("aprobar_"):
            rid = data.replace("aprobar_", "")
            for r in DATA.get("recargas", []):
                if str(r.get("id")) == str(rid) and r.get("estado") == "Pendiente":
                    r["estado"] = "Aprobada"
                    uid_str = str(r.get("user", ""))
                    ru = DATA["users"].get(uid_str)
                    if ru:
                        ru["saldo"] = ru.get("saldo", 0) + r.get("monto", 0)
                        ru["total_recargado_usd"] = ru.get("total_recargado_usd", 0) + r.get("monto", 0)
                        ru.setdefault("historial", []).append(f"Recarga +{r['monto']} USD ({r.get('metodo', '')})")
                        ref = ru.get("referred_by")
                        if ref and str(ref) in DATA["users"]:
                            refu = DATA["users"][str(ref)]
                            cnt = sum(1 for x in DATA["users"].values() if str(x.get("referred_by")) == str(ref))
                            nec = DATA.get("ref_config", {}).get("referidos_necesarios", 3)
                            if cnt >= nec and not refu.get("reward_given"):
                                refu["saldo"] = refu.get("saldo", 0) + DATA.get("ref_config", {}).get("recompensa_usd", 5)
                                refu["reward_given"] = True
                        save()
            await query.answer("Aprobada ✅")
            await query.edit_message_text("✅ Recarga aprobada.", reply_markup=back_kb("adm_recargas"))
            return
        else:
            await query.answer("Opción no reconocida")
            return
    except Exception as e:
        print(f"[CALLBACK ERROR] {query.data}: {e}")
        try:
            await query.edit_message_text(f"⚠️ Error: {e}", reply_markup=back_kb("menu"))
        except:
            pass

async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    txt = update.message.text.strip() if update.message.text else ""
    uid = user.id
    u = get_user(uid, user.username or "")
    esp = context.user_data.get("esperando")
    if esp == "recarga_monto":
        try:
            monto = int(txt.replace(",", "").replace(".", ""))
        except:
            await update.message.reply_text("Escribí solo el número, ejemplo: 50")
            return
        rec = {
            "id": len(DATA.get("recargas", [])) + 1,
            "user": user.id,
            "username": user.username or "",
            "monto": monto,
            "metodo": context.user_data.get("rec_metodo", ""),
            "estado": "Pendiente",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        DATA.setdefault("recargas", []).append(rec)
        save()
        context.user_data["esperando"] = None
        await update.message.reply_text(
            f"✅ Solicitud enviada: {monto} USD - {rec['metodo']}\nEl admin la aprueba pronto.",
            reply_markup=main_menu(user.id)
        )
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"💳 Nueva recarga #{rec['id']} de @{user.username or user.id} - {monto} USD ({rec['metodo']})"
            )
        except:
            pass
        return
    if esp == "adm_prod_add_cat" and uid == ADMIN_ID:
        try:
            partes = [x.strip() for x in txt.split("|")]
            nombre = partes[0]
            precio = int(partes[1])
            stock = int(partes[2]) if len(partes) > 2 else 1
            desc = partes[3] if len(partes) > 3 else ""
            cat = context.user_data.get("prod_cat", "")
            nid = str(max([int(k) for k in DATA["productos"].keys()] + [0]) + 1)
            DATA["productos"][nid] = {
                "nombre": nombre,
                "categoria": cat,
                "precio": precio,
                "desc": desc,
                "stock": stock
            }
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text(
                f"✅ Agregado: {nombre}",
                reply_markup=main_menu(user.id)
            )
        except:
            await update.message.reply_text("Formato: Nombre | Precio | Stock | Descripción")
        return
    if esp and esp.startswith("edit_prod_") and uid == ADMIN_ID:
        pid = esp.replace("edit_prod_", "")
        try:
            partes = [x.strip() for x in txt.split("|")]
            p = DATA["productos"][pid]
            p["nombre"] = partes[0]
            p["categoria"] = partes[1]
            p["precio"] = int(partes[2])
            p["stock"] = int(partes[3])
            if len(partes) > 4:
                p["desc"] = partes[4]
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text(
                f"✅ Editado: {p['nombre']}",
                reply_markup=main_menu(user.id)
            )
        except:
            await update.message.reply_text("Formato: Nombre | Categoría | Precio | Stock | Descripción")
        return
    if esp and esp.startswith("saldo_") and uid == ADMIN_ID:
        try:
            _, accion, target = esp.split("_")
            partes = txt.split()
            target = partes[0]
            monto = int(partes[1].replace(",", ""))
            tu = DATA["users"].get(target)
            if tu:
                if accion == "add":
                    tu["saldo"] = tu.get("saldo", 0) + monto
                elif accion == "edit":
                    tu["saldo"] = monto
                elif accion == "del":
                    tu["saldo"] = max(0, tu.get("saldo", 0) - monto)
                save()
                context.user_data["esperando"] = None
                await update.message.reply_text(
                    f"✅ Saldo actualizado: @{tu.get('username', '')}: {tu.get('saldo', 0)} USD",
                    reply_markup=main_menu(user.id)
                )
            else:
                await update.message.reply_text("Usuario no encontrado en la base de datos.")
        except:
            await update.message.reply_text("Escribí: ID_USUARIO MONTO")
        return
    if esp == "add_cat" and uid == ADMIN_ID:
        if txt not in DATA["categorias"]:
            DATA["categorias"].append(txt)
            save()
        context.user_data["esperando"] = None
        await update.message.reply_text(f"✅ Categoría agregada: {txt}", reply_markup=main_menu(user.id))
        return
    if esp in ("edit_tasa", "add_moneda") and uid == ADMIN_ID:
        try:
            partes = [x.strip() for x in txt.split("|")]
            mon = partes[0].upper()
            val = float(partes[1])
            DATA["tasas"][mon] = val
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text(f"✅ Moneda {mon}: {val} USD", reply_markup=main_menu(user.id))
        except:
            await update.message.reply_text("Formato: MONEDA | VALOR")
        return
    if esp == "del_moneda" and uid == ADMIN_ID:
        mon = txt.upper()
        if mon in DATA["tasas"]:
            del DATA["tasas"][mon]
            save()
        context.user_data["esperando"] = None
        await update.message.reply_text(f"✅ Moneda eliminada: {mon}", reply_markup=main_menu(user.id))
        return
    if esp == "edit_ref" and uid == ADMIN_ID:
        try:
            partes = [x.strip() for x in txt.split("|")]
            nec = int(partes[0])
            rec = int(partes[1])
            DATA["ref_config"] = {"referidos_necesarios": nec, "recompensa_usd": rec}
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text(f"✅ Referidos: {nec} | {rec} USD", reply_markup=main_menu(user.id))
        except:
            await update.message.reply_text("Formato: Necesarios | Recompensa")
        return
    if esp == "edit_vip" and uid == ADMIN_ID:
        try:
            nuevos = []
            for linea in txt.split("\n"):
                if "|" in linea:
                    nombre, mn, desc = [x.strip() for x in linea.split("|")]
                    nuevos.append({"nombre": nombre, "min_recarga_usd": int(mn), "descuento": int(desc)})
            if nuevos:
                DATA["vip_config"] = nuevos
                save()
            context.user_data["esperando"] = None
            await update.message.reply_text("✅ VIP actualizado", reply_markup=main_menu(user.id))
        except:
            await update.message.reply_text("Formato por línea: Nombre | MinUSD | Descuento")
        return
    if esp == "cfg_soporte" and uid == ADMIN_ID:
        DATA["config"]["soporte_txt"] = txt
        save()
        context.user_data["esperando"] = None
        await update.message.reply_text("✅ Texto Soporte actualizado", reply_markup=main_menu(user.id))
        return
    if esp == "cfg_sobre" and uid == ADMIN_ID:
        DATA["config"]["sobre_txt"] = txt
        save()
        context.user_data["esperando"] = None
        await update.message.reply_text("✅ Texto Sobre actualizado", reply_markup=main_menu(user.id))
        return
    if esp == "cfg_contacto" and uid == ADMIN_ID:
        try:
            wa, canal = [x.strip() for x in txt.split("|")]
            DATA["whatsapp"] = wa
            DATA["canal"] = canal
            DATA["config"]["whatsapp"] = wa
            DATA["config"]["canal"] = canal
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text("✅ Contacto actualizado", reply_markup=main_menu(user.id))
        except:
            await update.message.reply_text("Formato: WhatsApp | CanalLink")
        return
    if esp == "cfg_recarga" and uid == ADMIN_ID:
        try:
            mn, binance, spei = [x.strip() for x in txt.split("|")]
            DATA["config"]["recarga_min_usd"] = int(mn)
            DATA["config"]["binance_txt"] = binance
            DATA["config"]["spei_txt"] = spei
            save()
            context.user_data["esperando"] = None
            await update.message.reply_text("✅ Recarga configurada", reply_markup=main_menu(user.id))
        except:
            await update.message.reply_text("Formato: Mínimo | TextoBinance | TextoSPEI")
        return
    if txt.startswith("/"):
        return
    await update.message.reply_text("Usá el menú 👇", reply_markup=main_menu(user.id))

context_bot = None

def main():
    global context_bot
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))),
        daemon=True
    ).start()
    if not TOKEN:
        print("Falta BOT_TOKEN")
        return
    app_tg = Application.builder().token(TOKEN).build()
    app_tg.add_handler(CommandHandler("start", start))
    app_tg.add_handler(CallbackQueryHandler(on_callback))
    app_tg.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    print("Bot corriendo...")
    app_tg.run_polling()

if __name__ == "__main__":
    main()
    return
