import os, json, threading
from datetime import datetime
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
TOKEN = os.getenv("BOT_TOKEN")
BOT_USERNAME = os.getenv("BOT_USERNAME", "DrakiStoreBot")
ADMIN_ID = 8034693788
app_flask = Flask(__name__)
@app_flask.route('/')
def home():
    return "Bot Live!"
DATA_FILE = "data.json"
def load():
    try:
        with open(DATA_FILE) as f:
            return json.load(f)
    except:
        return {"categorias": ["Cuentas", "Recargas", "Juegos"], "productos": {"1": {"nombre": "Netflix 1 Mes", "categoria": "Cuentas", "precio": 3500, "desc": "Cuenta completa", "stock": 10}}, "users": {}, "moneda": "CRC", "whatsapp": "https://wa.me/50664699145", "canal": "https://t.me/draki_store", "pago_movil": "BCR - SINPE Movil: 64699145\nNombre: GALLO GUEVARA ELIETH CARMEN\nCedula: 206880541", "pedidos": [], "recargas": [], "cupones": {"DRAKI10": 10}, "tasas": {"CRC": 1, "USD": 500, "MXN": 30}, "vip_config": [{"nombre": "Comun", "min_recarga_mxn": 0, "descuento": 0}, {"nombre": "Plata", "min_recarga_mxn": 100, "descuento": 5}, {"nombre": "Oro", "min_recarga_mxn": 500, "descuento": 10}, {"nombre": "Diamante", "min_recarga_mxn": 1000, "descuento": 15}], "ref_config": {"recompensa_crc": 500, "referidos_necesarios": 3}}
def save():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(DATA, f, indent=2)
    os.replace(tmp, DATA_FILE)
DATA = load()
T = {
"es": {"menu": "🏠 Menú Principal - Draki Store", "productos": "🛍️ Productos", "cartera": "👛 Cartera / Mi Saldo", "historial": "📜 Historial", "soporte": "🆘 Soporte", "sobre": "ℹ️ Sobre Nosotros", "perfil": "👤 Perfil", "idioma": "🌐 Idioma", "moneda": "💱 Moneda", "admin": "🛠️ Panel Admin", "volver": "⬅️ Volver", "tienda": "🛍️ Tienda\nElegí categoría:", "saldo": "💰 Tu saldo:", "sin_saldo": "❌ No tenés saldo suficiente.", "comprar_ok": "✅ Compra exitosa!", "pedido_creado": "📦 Pedido creado - Pendiente", "recargar": "➕ Solicitar Recarga", "ver_carrito": "🛒 Ver Carrito", "agregar": "➕ Agregar al Carrito", "sobre_txt": "ℹ️ Draki Store\nTienda digital rápida y segura."},
"en": {"menu": "🏠 Main Menu - Draki Store", "productos": "🛍️ Products", "cartera": "👛 Wallet / My Balance", "historial": "📜 History", "soporte": "🆘 Support", "sobre": "ℹ️ About Us", "perfil": "👤 Profile", "idioma": "🌐 Language", "moneda": "💱 Currency", "admin": "🛠️ Admin Panel", "volver": "⬅️ Back", "tienda": "🛍️ Shop\nChoose category:", "saldo": "💰 Your balance:", "sin_saldo": "❌ Not enough balance.", "comprar_ok": "✅ Purchase successful!", "pedido_creado": "📦 Order created - Pending", "recargar": "➕ Request Recharge", "ver_carrito": "🛒 View Cart", "agregar": "➕ Add to Cart", "sobre_txt": "ℹ️ Draki Store\nFast and safe digital store."}
}
def lang(uid):
    return DATA["users"].get(str(uid), {}).get("lang", "es")
def tr(uid, k):
    return T[lang(uid)].get(k, k)
def precio_en_moneda(monto_crc, moneda):
    if moneda == "CRC":
        return monto_crc
    return round(monto_crc / DATA["tasas"].get(moneda, 1), 2)
def get_vip(user):
    total = user.get("total_recargado_mxn", 0)
    nivel = DATA["vip_config"][0]
    for v in DATA["vip_config"]:
        if total >= v["min_recarga_mxn"]:
            nivel = v
    return nivel
def check_referral_reward(referrer_id):
    ref_user = DATA["users"].get(str(referrer_id))
    if not ref_user:
        return False
    cfg = DATA["ref_config"]
    count = sum(1 for u in DATA["users"].values() if u.get("referred_by") == str(referrer_id) and u.get("total_recargado_crc", 0) > 0)
    ya = ref_user.get("ref_reward_given", 0)
    veces = count // cfg["referidos_necesarios"] if cfg["referidos_necesarios"] > 0 else 0
    if veces > ya:
        ref_user["saldo"] = ref_user.get("saldo", 0) + cfg["recompensa_crc"]
        ref_user["ref_reward_given"] = veces
        ref_user.setdefault("historial", []).append(f"Recompensa Referidos +{cfg['recompensa_crc']} CRC")
        save()
        return True
    return False
    def main_menu(uid):
    t = T[lang(uid)]
    kb = [
        [InlineKeyboardButton(t["productos"], callback_data="tienda")],
        [InlineKeyboardButton(t["cartera"], callback_data="cartera")],
        [InlineKeyboardButton(t["historial"], callback_data="historial")],
        [InlineKeyboardButton(t["soporte"], callback_data="soporte")],
        [InlineKeyboardButton(t["sobre"], callback_data="sobre")],
        [InlineKeyboardButton(t["perfil"], callback_data="perfil")],
        [InlineKeyboardButton(t["idioma"], callback_data="idioma_menu")],
        [InlineKeyboardButton(t["moneda"], callback_data="moneda_menu")],
        [InlineKeyboardButton("👥 Referidos", callback_data="referidos")],
        [InlineKeyboardButton("🏆 VIP", callback_data="vip_info")]
    ]
    if uid == ADMIN_ID:
        kb.append([InlineKeyboardButton(t["admin"], callback_data="admin")])
    return InlineKeyboardMarkup(kb)
def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Productos", callback_data="admin_productos")],
        [InlineKeyboardButton("💱 Moneda / Tasas", callback_data="admin_moneda")],
        [InlineKeyboardButton("🆘 Soporte", callback_data="admin_soporte")],
        [InlineKeyboardButton("👥 Perfiles", callback_data="admin_perfiles")],
        [InlineKeyboardButton("📊 Estadísticas", callback_data="admin_stats")],
        [InlineKeyboardButton("📣 Mensaje a Todos", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🎟️ Cupones", callback_data="admin_cupones")],
        [InlineKeyboardButton("🏆 Configurar VIP", callback_data="admin_vip")],
        [InlineKeyboardButton("👥 Configurar Referidos", callback_data="admin_ref")],
        [InlineKeyboardButton("📦 Pedidos Pendientes", callback_data="admin_pedidos")],
        [InlineKeyboardButton("💳 Recargas Pendientes", callback_data="admin_recargas")],
        [InlineKeyboardButton("🔙 Volver", callback_data="back_main")],
    ])
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    args = context.args
    suid = str(u.id)
    is_new = suid not in DATA["users"]
    if is_new:
        ref_by = None
        if args and args[0].startswith("ref_"):
            ref_by = args[0].replace("ref_", "")
            if ref_by == suid:
                ref_by = None
        DATA["users"][suid] = {"nombre": u.first_name, "username": u.username or "", "saldo": 0, "lang": "es", "moneda": "CRC", "pais": "Costa Rica", "carrito": [], "historial": [], "total_recargado_crc": 0, "total_recargado_mxn": 0, "referred_by": ref_by, "ref_reward_given": 0, "cupon_aplicado": None}
        save()
        if ref_by and ref_by in DATA["users"]:
            try:
                await context.bot.send_message(int(ref_by), f"👥 ¡Nuevo referido! {u.first_name} se unió con tu link.")
            except:
                pass
    await update.message.reply_text(T[lang(u.id)]["menu"], reply_markup=main_menu(u.id))
    async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    d = q.data
    uid = q.from_user.id
    suid = str(uid)
    u = DATA["users"].get(suid)
    if not u:
        DATA["users"][suid] = {"nombre": q.from_user.first_name, "username": q.from_user.username or "", "saldo": 0, "lang": "es", "moneda": "CRC", "pais": "Costa Rica", "carrito": [], "historial": [], "total_recargado_crc": 0, "total_recargado_mxn": 0, "referred_by": None, "ref_reward_given": 0, "cupon_aplicado": None}
        save()
        u = DATA["users"][suid]
    t = T[lang(uid)]
    moneda = u.get("moneda", "CRC")
    vip = get_vip(u)
    if d == "back_main":
        await q.edit_message_text(t["menu"], reply_markup=main_menu(uid))
    elif d == "tienda":
        kb = [[InlineKeyboardButton(f"📂 {c}", callback_data=f"cat:{c}")] for c in DATA["categorias"]]
        kb.append([InlineKeyboardButton(f"🛒 Ver Carrito ({len(u.get('carrito', []))})", callback_data="ver_carrito")])
        kb.append([InlineKeyboardButton(t["volver"], callback_data="back_main")])
        await q.edit_message_text(t["tienda"], reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("cat:"):
        cat = d.split(":", 1)[1]
        kb = []
        for pid, p in DATA["productos"].items():
            if p["categoria"] == cat:
                kb.append([InlineKeyboardButton(f"{p['nombre']} - {precio_en_moneda(p['precio'], moneda)} {moneda} | Stock:{p.get('stock', 0)}", callback_data=f"prod:{pid}")])
        kb.append([InlineKeyboardButton(t["volver"], callback_data="tienda")])
        await q.edit_message_text(f"📂 {cat}", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("prod:"):
        pid = d.split(":")[1]
        p = DATA["productos"].get(pid, {})
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(t["agregar"], callback_data=f"add_cart:{pid}")], [InlineKeyboardButton("🛒 Comprar Ahora", callback_data=f"buy_now:{pid}")], [InlineKeyboardButton(t["volver"], callback_data=f"cat:{p.get('categoria', '')}")]])
        await q.edit_message_text(f"📦 {p.get('nombre')}\n💰 {precio_en_moneda(p.get('precio', 0), moneda)} {moneda}\n📝 {p.get('desc', '')}\n📦 Stock: {p.get('stock', 0)}\n🏆 Tu VIP: {vip['nombre']} - {vip['descuento']}% off", reply_markup=kb)
    elif d.startswith("add_cart:"):
        u.setdefault("carrito", []).append(d.split(":")[1])
        save()
        await q.edit_message_text(f"✅ Agregado! Carrito: {len(u['carrito'])}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["ver_carrito"], callback_data="ver_carrito")], [InlineKeyboardButton("Seguir Comprando", callback_data="tienda")]]))
    elif d == "ver_carrito":
        cart = u.get("carrito", [])
        if not cart:
            await q.edit_message_text("🛒 Carrito vacío", reply_markup=main_menu(uid))
            return
        total_crc = sum(DATA["productos"][pid].get("precio", 0) for pid in cart if pid in DATA["productos"])
        desc_vip = total_crc * vip["descuento"] / 100
        total_con_vip = total_crc - desc_vip
        cupon = u.get("cupon_aplicado")
        desc_cupon = 0
        if cupon and cupon in DATA["cupones"]:
            desc_cupon = total_con_vip * DATA["cupones"][cupon] / 100
            total_con_vip -= desc_cupon
        txt = "🛒 *Carrito:*\n"
        for pid in cart:
            txt += f"- {DATA['productos'].get(pid, {}).get('nombre')} - {DATA['productos'].get(pid, {}).get('precio')} CRC\n"
        txt += f"\nSubtotal: {total_crc} CRC\n🏆 VIP {vip['nombre']} -{desc_vip:.0f} CRC\n"
        if cupon:
            txt += f"🎟️ Cupón {cupon} -{desc_cupon:.0f} CRC\n"
        txt += f"💰 Total: {total_con_vip:.0f} CRC\n💳 Tu saldo: {u.get('saldo', 0)} CRC"
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🎟️ Aplicar Cupón", callback_data="aplicar_cupon")], [InlineKeyboardButton("✅ Pagar Todo con Saldo", callback_data="checkout")], [InlineKeyboardButton("🗑️ Vaciar", callback_data="clear_cart")], [InlineKeyboardButton(t["volver"], callback_data="tienda")]])
        await q.edit_message_text(txt, reply_markup=kb, parse_mode="Markdown")
    elif d == "aplicar_cupon":
        context.user_data["accion"] = "aplicar_cupon"
        await q.edit_message_text("🎟️ Escribí tu código de cupón:")
    elif d == "clear_cart":
        u["carrito"] = []
        u["cupon_aplicado"] = None
        save()
        await q.edit_message_text("🗑️ Vaciado", reply_markup=main_menu(uid))
    elif d == "checkout" or d.startswith("buy_now:"):
        cart = [d.split(":")[1]] if d.startswith("buy_now:") else u.get("carrito", [])
        if not cart:
            await q.edit_message_text("Carrito vacío", reply_markup=main_menu(uid))
            return
        total_crc = sum(DATA["productos"][pid].get("precio", 0) for pid in cart if pid in DATA["productos"])
        total_crc = total_crc * (1 - vip["descuento"] / 100)
        cupon = u.get("cupon_aplicado")
        if cupon and cupon in DATA["cupones"]:
            total_crc = total_crc * (1 - DATA["cupones"][cupon] / 100)
        total_crc = int(total_crc)
        if u.get("saldo", 0) < total_crc:
            await q.edit_message_text(f"{t['sin_saldo']}\nNecesitas: {total_crc} CRC\nTenés: {u.get('saldo', 0)}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["recargar"], callback_data="cartera")]]))
            return
        u["saldo"] -= total_crc
        for pid in cart:
            if pid in DATA["productos"]:
                DATA["productos"][pid]["stock"] = max(0, DATA["productos"][pid].get("stock", 0) - 1)
                DATA["pedidos"].append({"id": len(DATA["pedidos"]) + 1, "user": suid, "nombre": u["nombre"], "producto": DATA["productos"][pid]["nombre"], "monto": DATA["productos"][pid]["precio"], "estado": "Pendiente", "fecha": datetime.now().strftime("%d/%m %H:%M")})
                u.setdefault("historial", []).append(f"Compra: {DATA['productos'][pid]['nombre']} - {total_crc} CRC")
        u["carrito"] = []
        u["cupon_aplicado"] = None
        save()
        await q.edit_message_text(f"{t['comprar_ok']}\n{t['pedido_creado']} #{len(DATA['pedidos'])}", reply_markup=main_menu(uid))
        try:
            await context.bot.send_message(ADMIN_ID, f"🔔 Nuevo pedido #{len(DATA['pedidos'])} - {u['nombre']} - Total {total_crc} CRC")
        except:
            pass
                elif d == "cartera":
        await q.edit_message_text(f"👛 *Cartera*\n💰 Saldo: {u.get('saldo', 0)} CRC\n🏆 VIP: {vip['nombre']} ({vip['descuento']}% off)\n📈 Total recargado: {u.get('total_recargado_mxn', 0)} MXN", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["recargar"], callback_data="solicitar_recarga")], [InlineKeyboardButton(t["volver"], callback_data="back_main")]]), parse_mode="Markdown")
    elif d == "solicitar_recarga":
        context.user_data["accion"] = "recarga_monto"
        await q.edit_message_text("💳 ¿Cuánto recargar? Solo número en CRC, ej: 5000")
    elif d == "historial":
        h = u.get("historial", [])
        txt = "📜 *Historial:*\n" + ("\n".join(h) if h else "Sin movimientos")
        for p in DATA["pedidos"]:
            if p["user"] == suid:
                txt += f"\n📦 #{p['id']} {p['producto']} - {p['estado']}"
        await q.edit_message_text(txt, reply_markup=main_menu(uid), parse_mode="Markdown")
    elif d == "soporte":
        await q.edit_message_text("🆘 Soporte", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📱 WhatsApp", url=DATA["whatsapp"])], [InlineKeyboardButton("📢 Canal", url=DATA["canal"])], [InlineKeyboardButton("💳 Pago Móvil", callback_data="ver_pago")], [InlineKeyboardButton(t["volver"], callback_data="back_main")]]))
    elif d == "ver_pago":
        await q.edit_message_text(f"💳 {DATA['pago_movil']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["volver"], callback_data="soporte")]]))
    elif d == "sobre":
        await q.edit_message_text(t["sobre_txt"], reply_markup=main_menu(uid))
    elif d == "perfil":
        await q.edit_message_text(f"👤 *{u['nombre']}*\n@{u.get('username')}\n💰 Saldo: {u.get('saldo', 0)} CRC\n🌍 País: {u.get('pais')}\n💱 Moneda: {u.get('moneda')}\n🌐 Idioma: {u.get('lang')}\n🏆 VIP: {vip['nombre']} - {vip['descuento']}% off\n📈 Recargado: {u.get('total_recargado_mxn', 0)} MXN", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Saldo", callback_data="solicitar_recarga")], [InlineKeyboardButton("✏️ Editar País", callback_data="edit_pais")], [InlineKeyboardButton("💱 Moneda", callback_data="moneda_menu")], [InlineKeyboardButton("📜 Historial", callback_data="historial")], [InlineKeyboardButton(t["volver"], callback_data="back_main")]]), parse_mode="Markdown")
    elif d == "edit_pais":
        context.user_data["accion"] = "edit_pais"
        await q.edit_message_text("🌍 Escribí tu país:")
    elif d == "idioma_menu":
        await q.edit_message_text("🌐 Elegí idioma / Choose:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🇪🇸 Español", callback_data="lang:es")], [InlineKeyboardButton("🇺🇸 English", callback_data="lang:en")], [InlineKeyboardButton(t["volver"], callback_data="back_main")]]))
    elif d.startswith("lang:"):
        u["lang"] = d.split(":")[1]
        save()
        await q.edit_message_text(T[u["lang"]]["menu"], reply_markup=main_menu(uid))
    elif d == "moneda_menu":
        await q.edit_message_text("💱 Moneda:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("USD", callback_data="set_moneda:USD")], [InlineKeyboardButton("CRC", callback_data="set_moneda:CRC")], [InlineKeyboardButton("MXN", callback_data="set_moneda:MXN")], [InlineKeyboardButton(t["volver"], callback_data="back_main")]]))
    elif d.startswith("set_moneda:"):
        u["moneda"] = d.split(":")[1]
        save()
        await q.edit_message_text(f"✅ Moneda: {u['moneda']}", reply_markup=main_menu(uid))
    elif d == "referidos":
        link = f"https://t.me/{BOT_USERNAME}?start=ref_{suid}"
        count = sum(1 for x in DATA["users"].values() if x.get("referred_by") == suid)
        cfg = DATA["ref_config"]
        await q.edit_message_text(f"👥 *Referidos*\n\nTu link:\n`{link}`\n\nInvitados: {count}\nNecesarios: {cfg['referidos_necesarios']}\nRecompensa: {cfg['recompensa_crc']} CRC", reply_markup=main_menu(uid), parse_mode="Markdown")
    elif d == "vip_info":
        txt = "🏆 *Niveles VIP:*\n"
        for v in DATA["vip_config"]:
            txt += f"- {v['nombre']}: Recargar {v['min_recarga_mxn']} MXN = {v['descuento']}% off\n"
        txt += f"\nTu nivel: {vip['nombre']}\nTu total: {u.get('total_recargado_mxn', 0)} MXN"
        await q.edit_message_text(txt, reply_markup=main_menu(uid), parse_mode="Markdown")
    elif d == "admin" and uid == ADMIN_ID:
        await q.edit_message_text("🛠️ Admin", reply_markup=admin_menu())
    elif d == "admin_back":
        await q.edit_message_text("🛠️ Admin", reply_markup=admin_menu())
    elif d == "admin_productos":
        await q.edit_message_text("📦 Productos", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Categoría", callback_data="add_categoria")], [InlineKeyboardButton("🗑️ Eliminar Categoría", callback_data="list_del_categoria")], [InlineKeyboardButton("➕ Agregar Producto", callback_data="add_producto")], [InlineKeyboardButton("🗑️ Eliminar Producto", callback_data="list_del_producto")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "admin_moneda":
        await q.edit_message_text(f"Moneda: {DATA['moneda']} Tasas: {DATA['tasas']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("USD", callback_data="moneda_USD")], [InlineKeyboardButton("CRC", callback_data="moneda_CRC")], [InlineKeyboardButton("MXN", callback_data="moneda_MXN")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "admin_soporte":
        await q.edit_message_text("🆘 Soporte", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Editar WhatsApp", callback_data="edit_whatsapp")], [InlineKeyboardButton("Editar Canal", callback_data="edit_canal")], [InlineKeyboardButton("Editar Pago Móvil", callback_data="edit_pago_movil")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "admin_perfiles":
        kb = [[InlineKeyboardButton(f"{uu['nombre']} | {uu.get('saldo', 0)} CRC | VIP {get_vip(uu)['nombre']}", callback_data=f"perfil_admin:{pid_}")] for pid_, uu in DATA["users"].items()]
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text(f"👥 Perfiles ({len(DATA['users'])})", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("perfil_admin:"):
        pid_ = d.split(":")[1]
        uu = DATA["users"].get(pid_, {})
        await q.edit_message_text(f"👤 {uu.get('nombre')} Saldo {uu.get('saldo', 0)}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Saldo", callback_data=f"add_saldo:{pid_}")], [InlineKeyboardButton("➖ Quitar Saldo", callback_data=f"del_saldo:{pid_}")], [InlineKeyboardButton("🗑️ Eliminar", callback_data=f"del_perfil:{pid_}")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_perfiles")]]))
    elif d.startswith("add_saldo:"):
        context.user_data["accion"] = d
        await q.edit_message_text("Monto a AGREGAR:")
    elif d.startswith("del_saldo:"):
        context.user_data["accion"] = d
        await q.edit_message_text("Monto a QUITAR:")
    elif d.startswith("del_perfil:"):
        DATA["users"].pop(d.split(":")[1], None)
        save()
        await q.edit_message_text("Eliminado ✅", reply_markup=admin_menu())
    elif d == "admin_stats":
        total_ventas = sum(p["monto"] for p in DATA["pedidos"])
        total_saldo = sum(x.get("saldo", 0) for x in DATA["users"].values())
        await q.edit_message_text(f"📊 Usuarios: {len(DATA['users'])}\n📦 Pedidos: {len(DATA['pedidos'])}\n💰 Ventas: {total_ventas} CRC\n💳 Saldo total: {total_saldo} CRC", reply_markup=admin_menu())
    elif d == "admin_broadcast":
        context.user_data["accion"] = "broadcast"
        await q.edit_message_text("📣 Escribí mensaje para TODOS:")
    elif d == "admin_cupones":
        await q.edit_message_text(f"🎟️ Cupones: {DATA['cupones']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Crear Cupón", callback_data="add_cupon")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "add_cupon":
        context.user_data["accion"] = "add_cupon"
        await q.edit_message_text("Escribí: CODIGO|DESCUENTO ej: DRAKI20|20")
    elif d == "admin_vip":
        txt = "🏆 VIP actual:\n" + "\n".join([f"{v['nombre']} - {v['min_recarga_mxn']} MXN = {v['descuento']}%" for v in DATA["vip_config"]])
        await q.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✏️ Editar VIP", callback_data="edit_vip")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "edit_vip":
        context.user_data["accion"] = "edit_vip"
        await q.edit_message_text("Escribí: Nombre|Min MXN|Descuento\nEj: Oro|500|10")
    elif d == "admin_ref":
        cfg = DATA["ref_config"]
        await q.edit_message_text(f"👥 Referidos:\nRecompensa: {cfg['recompensa_crc']} CRC\nNecesarios: {cfg['referidos_necesarios']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✏️ Editar Referidos", callback_data="edit_ref")], [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d == "edit_ref":
        context.user_data["accion"] = "edit_ref"
        await q.edit_message_text("Escribí: RECOMPENSA|NECESARIOS ej: 500|3")
    elif d == "admin_pedidos":
        kb = [[InlineKeyboardButton(f"#{p['id']} {p['producto']} - {p['nombre']}", callback_data=f"entregar:{p['id']}")] for p in DATA["pedidos"] if p["estado"] == "Pendiente"]
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text("📦 Pendientes:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("entregar:"):
        pid_ = int(d.split(":")[1])
        for p in DATA["pedidos"]:
            if p["id"] == pid_:
                p["estado"] = "Entregado"
                save()
            try:
                await context.bot.send_message(int(p["user"]), f"✅ Pedido #{pid_} ({p['producto']}) ENTREGADO 🎉")
            except:
                pass
        await q.edit_message_text("✅ Entregado", reply_markup=admin_menu())
    elif d == "admin_recargas":
        kb = [[InlineKeyboardButton(f"{r['nombre']} - {r['monto']} CRC", callback_data=f"ver_recarga:{r['id']}")] for r in DATA["recargas"] if r["estado"] == "Pendiente"]
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text("💳 Recargas pendientes:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("ver_recarga:"):
        rid = int(d.split(":")[1])
        r = next((x for x in DATA["recargas"] if x["id"] == rid), None)
        if r:
            await q.edit_message_text(f"Recarga #{rid} {r['nombre']} {r['monto']} CRC", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Aprobar", callback_data=f"aprobar_rec:{rid}")], [InlineKeyboardButton("❌ Rechazar", callback_data=f"rechazar_rec:{rid}")]]))
    elif d.startswith("aprobar_rec:"):
        rid = int(d.split(":")[1])
        r = next((x for x in DATA["recargas"] if x["id"] == rid), None)
        if r:
            r["estado"] = "Aprobada"
            usr = DATA["users"][r["user"]]
            usr["saldo"] += r["monto"]
            usr["total_recargado_crc"] = usr.get("total_recargado_crc", 0) + r["monto"]
            usr["total_recargado_mxn"] = usr.get("total_recargado_mxn", 0) + int(r["monto"] / 30)
            usr.setdefault("historial", []).append(f"Recarga +{r['monto']} CRC")
            save()
            ref_by = usr.get("referred_by")
            if ref_by:
                if check_referral_reward(int(ref_by)):
                    try:
                        await context.bot.send_message(int(ref_by), f"🎉 ¡Recompensa referidos! +{DATA['ref_config']['recompensa_crc']} CRC")
                    except:
                        pass
            try:
                await context.bot.send_message(int(r["user"]), f"✅ Recarga aprobada +{r['monto']} CRC. Saldo: {usr['saldo']} | VIP: {get_vip(usr)['nombre']}")
            except:
                pass
        await q.edit_message_text("✅ Aprobada", reply_markup=admin_menu())
    elif d.startswith("rechazar_rec:"):
        rid = int(d.split(":")[1])
        r = next((x for x in DATA["recargas"] if x["id"] == rid), None)
        if r:
            r["estado"] = "Rechazada"
            save()
        try:
            await context.bot.send_message(int(r["user"]), "❌ Recarga rechazada.")
        except:
            pass
        await q.edit_message_text("❌ Rechazada", reply_markup=admin_menu())
    elif d == "list_del_producto":
        kb = [[InlineKeyboardButton(p['nombre'], callback_data=f"del_producto:{pid}")] for pid, p in DATA["productos"].items()]
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_productos")])
        await q.edit_message_text("Eliminar:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("del_producto:"):
        DATA["productos"].pop(d.split(":")[1], None)
        save()
        await q.edit_message_text("Eliminado ✅", reply_markup=admin_menu())
    elif d == "list_del_categoria":
        kb = [[InlineKeyboardButton(c, callback_data=f"del_cat:{c}")] for c in DATA["categorias"]]
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_productos")])
        await q.edit_message_text("Eliminar categoría:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("del_cat:"):
        c = d.split(":", 1)[1]
        if c in DATA["categorias"]:
            DATA["categorias"].remove(c)
        save()
        await q.edit_message_text("Eliminada ✅", reply_markup=admin_menu())
    elif d.startswith("moneda_"):
        DATA["moneda"] = d.replace("moneda_", "")
        save()
        await q.edit_message_text(f"Moneda: {DATA['moneda']}", reply_markup=admin_menu())
    elif d in ["add_categoria", "add_producto", "edit_whatsapp", "edit_canal", "edit_pago_movil"]:
        context.user_data["accion"] = d
        msgs = {"add_categoria": "Nueva categoría:", "add_producto": "Nombre | Categoría | Precio | Descripción | Stock", "edit_whatsapp": "Link WhatsApp:", "edit_canal": "Link Canal:", "edit_pago_movil": "Texto Pago Móvil:"}
        await q.edit_message_text(msgs[d])
        async def mensajes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    suid = str(uid)
    texto = (update.message.text or "").strip()
    accion = context.user_data.get("accion", "")
    if accion == "recarga_monto":
        try:
            monto = float(texto)
            context.user_data["monto_recarga"] = monto
            context.user_data["accion"] = "recarga_foto"
            await update.message.reply_text(f"💳 Vas a recargar {monto} CRC\n\nHacé SINPE a:\n{DATA['pago_movil']}\n\nAhora mandá la FOTO del comprobante 👇")
        except:
            await update.message.reply_text("Solo número ej: 5000")
        return
    if accion == "edit_pais":
        DATA["users"][suid]["pais"] = texto
        save()
        await update.message.reply_text(f"✅ País: {texto}")
        context.user_data["accion"] = ""
        return
    if accion == "aplicar_cupon":
        if texto in DATA["cupones"]:
            DATA["users"][suid]["cupon_aplicado"] = texto
            save()
            await update.message.reply_text(f"✅ Cupón {texto} aplicado -{DATA['cupones'][texto]}%")
        else:
            await update.message.reply_text("❌ Cupón inválido")
        context.user_data["accion"] = ""
        return
    if uid != ADMIN_ID:
        return
    if accion.startswith("add_saldo:"):
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] += monto
            save()
            await update.message.reply_text(f"✅ +{monto} Nuevo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Solo número")
    elif accion.startswith("del_saldo:"):
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] -= monto
            save()
            await update.message.reply_text(f"✅ -{monto} Nuevo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Solo número")
    elif accion == "broadcast":
        c = 0
        for pid_ in list(DATA["users"].keys()):
            try:
                await context.bot.send_message(int(pid_), f"📣 Draki Store:\n{texto}")
                c += 1
            except:
                pass
        await update.message.reply_text(f"✅ Enviado a {c}")
        context.user_data["accion"] = ""
    elif accion == "add_cupon":
        try:
            cod, desc = texto.split("|")
            DATA["cupones"][cod.strip()] = int(desc.strip())
            save()
            await update.message.reply_text(f"✅ Cupón {cod} -{desc}%")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Formato: CODIGO|DESCUENTO")
    elif accion == "add_categoria":
        DATA["categorias"].append(texto)
        save()
        await update.message.reply_text(f"✅ Categoría {texto}")
        context.user_data["accion"] = ""
    elif accion == "add_producto":
        try:
            nombre, cat, precio, desc, stock = [x.strip() for x in texto.split("|")]
            nid = str(len(DATA["productos"]) + 1)
            DATA["productos"][nid] = {"nombre": nombre, "categoria": cat, "precio": float(precio), "desc": desc, "stock": int(stock)}
            save()
            await update.message.reply_text(f"✅ Producto {nombre}")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Formato: Nombre | Categoría | Precio | Descripción | Stock")
    elif accion == "edit_whatsapp":
        DATA["whatsapp"] = texto
        save()
        await update.message.reply_text("✅ WhatsApp")
        context.user_data["accion"] = ""
    elif accion == "edit_canal":
        DATA["canal"] = texto
        save()
        await update.message.reply_text("✅ Canal")
        context.user_data["accion"] = ""
    elif accion == "edit_pago_movil":
        DATA["pago_movil"] = texto
        save()
        await update.message.reply_text("✅ Pago Móvil")
        context.user_data["accion"] = ""
    elif accion == "edit_vip":
        try:
            nombre, min_mxn, desc = [x.strip() for x in texto.split("|")]
            found = False
            for v in DATA["vip_config"]:
                if v["nombre"].lower() == nombre.lower():
                    v["min_recarga_mxn"] = int(min_mxn)
                    v["descuento"] = int(desc)
                    found = True
            if not found:
                DATA["vip_config"].append({"nombre": nombre, "min_recarga_mxn": int(min_mxn), "descuento": int(desc)})
            save()
            await update.message.reply_text(f"✅ VIP {nombre}: {min_mxn} MXN = {desc}%")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Formato: Nombre|Min MXN|Descuento ej: Oro|500|10")
    elif accion == "edit_ref":
        try:
            rec, nec = texto.split("|")
            DATA["ref_config"] = {"recompensa_crc": int(rec), "referidos_necesarios": int(nec)}
            save()
            await update.message.reply_text(f"✅ Referidos: Ganan {rec} CRC cada {nec} referidos")
            context.user_data["accion"] = ""
        except:
            await update.message.reply_text("Formato: RECOMPENSA|NECESARIOS ej: 500|3")
async def foto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("accion") != "recarga_foto":
        return
    uid = update.effective_user.id
    suid = str(uid)
    monto = context.user_data.get("monto_recarga", 0)
    photo_id = update.message.photo[-1].file_id
    rid = len(DATA["recargas"]) + 1
    DATA["recargas"].append({"id": rid, "user": suid, "nombre": update.effective_user.first_name, "monto": monto, "foto": photo_id, "estado": "Pendiente"})
    save()
    context.user_data["accion"] = ""
    await update.message.reply_text("✅ Comprobante enviado! Esperá aprobación.")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Aprobar", callback_data=f"aprobar_rec:{rid}")], [InlineKeyboardButton("❌ Rechazar", callback_data=f"rechazar_rec:{rid}")]])
    try:
        await context.bot.send_photo(ADMIN_ID, photo_id, caption=f"💳 Recarga #{rid}\n{update.effective_user.first_name} @{update.effective_user.username}\nMonto: {monto} CRC", reply_markup=kb)
    except:
        pass
def main():
    threading.Thread(target=lambda: app_flask.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))), daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.PHOTO, foto))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensajes))
    app.run_polling()
if __name__ == "__main__":
    main()
