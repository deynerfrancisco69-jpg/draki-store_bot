CODE = r'''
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
§def home():
§§return "Bot Live!"
DATA_FILE = "data.json"
§def load():
§§try:
§§§with open(DATA_FILE) as f:
§§§§return json.load(f)
§§except:
§§§return {"categorias": ["Cuentas", "Recargas", "Juegos"], "productos": {"1": {"nombre": "Netflix 1 Mes", "categoria": "Cuentas", "precio": 3500, "desc": "Cuenta completa", "stock": 10}}, "users": {}, "moneda": "CRC", "whatsapp": "https://wa.me/50664699145", "canal": "https://t.me/draki_store", "pago_movil": "BCR - SINPE Movil: 64699145", "pedidos": [], "recargas": [], "cupones": {"DRAKI10": 10}, "tasas": {"CRC": 1, "USD": 500, "MXN": 30}, "vip_config": [{"nombre": "Comun", "min_recarga_mxn": 0, "descuento": 0}, {"nombre": "Plata", "min_recarga_mxn": 100, "descuento": 5}, {"nombre": "Oro", "min_recarga_mxn": 500, "descuento": 10}, {"nombre": "Diamante", "min_recarga_mxn": 1000, "descuento": 15}], "ref_config": {"recompensa_crc": 500, "referidos_necesarios": 3}}
§def save():
§§tmp = DATA_FILE + ".tmp"
§§with open(tmp, "w") as f:
§§§json.dump(DATA, f, indent=2)
§§os.replace(tmp, DATA_FILE)
DATA = load()
§def lang(uid):
§§return DATA["users"].get(str(uid), {}).get("lang", "es")
§def get_user(uid, username=""):
§§u = DATA["users"].setdefault(str(uid), {"saldo": 0, "lang": "es", "moneda": "CRC", "carrito": [], "historial": [], "total_recargado_crc": 0, "total_recargado_mxn": 0, "ref_reward_given": 0, "username": username})
§§if username:
§§§u["username"] = username
§§return u
§def precio_en_moneda(monto, moneda):
§§if moneda == "CRC":
§§§return monto
§§return round(monto / DATA["tasas"].get(moneda, 1), 2)
§def get_vip(user):
§§nivel = DATA["vip_config"][0]
§§for v in DATA["vip_config"]:
§§§if user.get("total_recargado_mxn", 0) >= v["min_recarga_mxn"]:
§§§§nivel = v
§§return nivel

§def main_menu(uid):
§§u = get_user(uid)
§§m = u.get("moneda", "CRC")
§§kb = [[InlineKeyboardButton("🛍️ Tienda", callback_data="tienda")], [InlineKeyboardButton("🛒 Carrito", callback_data="carrito")], [InlineKeyboardButton("👛 Cartera", callback_data="cartera")], [InlineKeyboardButton("➕ Recargar", callback_data="recargar")], [InlineKeyboardButton("👤 Perfil", callback_data="perfil")], [InlineKeyboardButton("🌐 Idioma", callback_data="idioma")], [InlineKeyboardButton("💱 Moneda", callback_data="moneda")], [InlineKeyboardButton("🆘 Soporte", callback_data="soporte")]]
§§if uid == ADMIN_ID:
§§§kb.append([InlineKeyboardButton("🛠️ Panel Admin", callback_data="admin")])
§§return InlineKeyboardMarkup(kb)
§def back_kb():
§§return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data="menu")]])
§async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
§§user = update.effective_user
§§args = context.args
§§u = get_user(user.id, user.username or "")
§§if args and args[0].startswith("ref_"):
§§§ref_id = args[0].replace("ref_", "")
§§§if ref_id != str(user.id) and not u.get("referred_by"):
§§§§u["referred_by"] = ref_id
§§§§save()
§§save()
§§txt = f"👋 Hola {user.first_name}!\n\nBienvenido a *Draki Store* 🛍️\nTu saldo: {u.get('saldo', 0)} CRC"
§§if update.message:
§§§await update.message.reply_text(txt, reply_markup=main_menu(user.id), parse_mode="Markdown")
§§elif update.callback_query:
§§§await update.callback_query.edit_message_text(txt, reply_markup=main_menu(user.id), parse_mode="Markdown")
§async def show_tienda(update, query):
§§u = get_user(query.from_user.id)
§§m = u.get("moneda", "CRC")
§§kb = []
§§for pid, p in DATA["productos"].items():
§§§pr = precio_en_moneda(p["precio"], m)
§§§kb.append([InlineKeyboardButton(f"{p['nombre']} - {pr} {m} ({p.get('stock', 0)} disp.)", callback_data=f"prod_{pid}")])
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
§§await query.edit_message_text("🛍️ *Tienda Draki Store*\n\nElegi un producto:", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§async def show_prod(update, query, pid):
§§p = DATA["productos"].get(pid)
§§if not p:
§§§await query.answer("Producto no encontrado")
§§§return
§§u = get_user(query.from_user.id)
§§m = u.get("moneda", "CRC")
§§pr = precio_en_moneda(p["precio"], m)
§§vip = get_vip(u)
§§pr_final = round(pr * (1 - vip["descuento"] / 100), 2) if vip["descuento"] else pr
§§txt = f"*{p['nombre']}*\n\n{p.get('desc','')}\n\nCategoria: {p.get('categoria','')}\nPrecio: {pr} {m}\nVIP {vip['nombre']} (-{vip['descuento']}%): {pr_final} {m}\nStock: {p.get('stock', 0)}"
§§kb = [[InlineKeyboardButton("➕ Agregar al Carrito", callback_data=f"add_{pid}")], [InlineKeyboardButton("💳 Comprar Ahora", callback_data=f"buy_{pid}")], [InlineKeyboardButton("⬅️ Volver", callback_data="tienda")]]
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

§async def show_carrito(update, query):
§§u = get_user(query.from_user.id)
§§m = u.get("moneda", "CRC")
§§cart = u.get("carrito", [])
§§if not cart:
§§§await query.edit_message_text("🛒 Carrito vacio.", reply_markup=back_kb())
§§§return
§§total = 0
§§txt = "🛒 *Tu Carrito:*\n\n"
§§kb = []
§§for pid in cart:
§§§p = DATA["productos"].get(pid)
§§§if p:
§§§§pr = precio_en_moneda(p["precio"], m)
§§§§total += pr
§§§§txt += f"- {p['nombre']} - {pr} {m}\n"
§§§§kb.append([InlineKeyboardButton(f"❌ Quitar {p['nombre']}", callback_data=f"del_{pid}")])
§§txt += f"\nTotal: {total} {m}"
§§kb.append([InlineKeyboardButton("💳 Pagar Carrito", callback_data="checkout")])
§§kb.append([InlineKeyboardButton("🧹 Vaciar", callback_data="clear_cart")])
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§async def do_buy(update, query, pid_list):
§§u = get_user(query.from_user.id)
§§m = u.get("moneda", "CRC")
§§vip = get_vip(u)
§§total_crc = 0
§§nombres = []
§§for pid in pid_list:
§§§p = DATA["productos"].get(pid)
§§§if p and p.get("stock", 0) > 0:
§§§§total_crc += p["precio"]
§§§§nombres.append(p["nombre"])
§§if not nombres:
§§§await query.answer("Sin stock")
§§§return
§§total_crc = int(total_crc * (1 - vip["descuento"] / 100))
§§if u.get("saldo", 0) < total_crc:
§§§await query.edit_message_text(f"❌ No tenes saldo.\nNecesitas: {total_crc} CRC\nTu saldo: {u.get('saldo', 0)} CRC\n\nRecarga con /recargar o boton Recargar.", reply_markup=back_kb())
§§§return
§§for pid in pid_list:
§§§p = DATA["productos"].get(pid)
§§§if p:
§§§§p["stock"] = max(0, p.get("stock", 0) - 1)
§§u["saldo"] -= total_crc
§§u["carrito"] = []
§§pedido = {"id": len(DATA["pedidos"]) + 1, "user": query.from_user.id, "username": query.from_user.username or "", "productos": nombres, "total_crc": total_crc, "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "estado": "Pendiente"}
§§DATA["pedidos"].append(pedido)
§§u.setdefault("historial", []).append(f"Compra: {', '.join(nombres)} -{total_crc} CRC")
§§save()
§§await query.edit_message_text(f"✅ *Compra exitosa!*\n\nPedido #{pedido['id']}\n{', '.join(nombres)}\nTotal: {total_crc} CRC\n\nTe contactamos por WhatsApp / Telegram para entregar.", reply_markup=back_kb(), parse_mode="Markdown")
§§try:
§§§await context_bot.send_message(chat_id=ADMIN_ID, text=f"🛒 Nuevo pedido #{pedido['id']}\nUser: @{query.from_user.username or query.from_user.id}\nProductos: {', '.join(nombres)}\nTotal: {total_crc} CRC")
§§except:
§§§pass
§async def show_cartera(update, query):
§§u = get_user(query.from_user.id)
§§m = u.get("moneda", "CRC")
§§vip = get_vip(u)
§§link = f"https://t.me/{BOT_USERNAME}?start=ref_{query.from_user.id}"
§§txt = f"👛 *Cartera*\n\nSaldo: {u.get('saldo', 0)} CRC\nMoneda: {m}\nVIP: {vip['nombre']} (-{vip['descuento']}%)\nTotal recargado: {u.get('total_recargado_crc', 0)} CRC\n\n🔗 Tu link de referidos:\n{link}\n\nInvita 3 amigos que recarguen y ganas 500 CRC."
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Recargar", callback_data="recargar")], [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]), parse_mode="Markdown")
§async def show_perfil(update, query):
§§u = get_user(query.from_user.id)
§§txt = f"👤 *Perfil*\n\nID: {query.from_user.id}\nUsuario: @{query.from_user.username or 'sin usuario'}\nSaldo: {u.get('saldo', 0)} CRC\nIdioma: {u.get('lang', 'es')}\nMoneda: {u.get('moneda', 'CRC')}"
§§await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")

§async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
§§global context_bot
§§context_bot = context.bot
§§query = update.callback_query
§§await query.answer()
§§data = query.data
§§uid = query.from_user.id
§§u = get_user(uid, query.from_user.username or "")
§§if data == "menu":
§§§await start(update, context)
§§elif data == "tienda":
§§§await show_tienda(update, query)
§§elif data == "carrito":
§§§await show_carrito(update, query)
§§elif data == "cartera":
§§§await show_cartera(update, query)
§§elif data == "perfil":
§§§await show_perfil(update, query)
§§elif data == "soporte":
§§§await query.edit_message_text(f"🆘 *Soporte*\n\nWhatsApp: {DATA['whatsapp']}\nCanal: {DATA['canal']}\nPago Movil: {DATA['pago_movil']}", reply_markup=back_kb(), parse_mode="Markdown")
§§elif data == "idioma":
§§§kb = [[InlineKeyboardButton("🇪🇸 Español", callback_data="lang_es")], [InlineKeyboardButton("🇺🇸 English", callback_data="lang_en")], [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]
§§§await query.edit_message_text("🌐 Elegi idioma / Choose language:", reply_markup=InlineKeyboardMarkup(kb))
§§elif data.startswith("lang_"):
§§§u["lang"] = data.replace("lang_", "")
§§§save()
§§§await query.edit_message_text(f"✅ Idioma: {u['lang']}", reply_markup=back_kb())
§§elif data == "moneda":
§§§kb = [[InlineKeyboardButton("CRC Colones", callback_data="mon_CRC")], [InlineKeyboardButton("USD Dolares", callback_data="mon_USD")], [InlineKeyboardButton("MXN Pesos", callback_data="mon_MXN")], [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]
§§§await query.edit_message_text("💱 Elegi moneda:", reply_markup=InlineKeyboardMarkup(kb))
§§elif data.startswith("mon_"):
§§§u["moneda"] = data.replace("mon_", "")
§§§save()
§§§await query.edit_message_text(f"✅ Moneda: {u['moneda']}", reply_markup=back_kb())
§§elif data.startswith("prod_"):
§§§await show_prod(update, query, data.replace("prod_", ""))
§§elif data.startswith("add_"):
§§§pid = data.replace("add_", "")
§§§u.setdefault("carrito", []).append(pid)
§§§save()
§§§await query.answer("Agregado al carrito ✅")
§§elif data.startswith("del_"):
§§§pid = data.replace("del_", "")
§§§if pid in u.get("carrito", []):
§§§§u["carrito"].remove(pid)
§§§§save()
§§§await show_carrito(update, query)
§§elif data == "clear_cart":
§§§u["carrito"] = []
§§§save()
§§§await show_carrito(update, query)
§§elif data.startswith("buy_"):
§§§await do_buy(update, query, [data.replace("buy_", "")])
§§elif data == "checkout":
§§§await do_buy(update, query, list(u.get("carrito", [])))
§§elif data == "recargar":
§§§context.user_data["esperando"] = "recarga_monto"
§§§await query.edit_message_text(f"➕ *Recargar Saldo*\n\nMetodo: {DATA['pago_movil']}\n\n1. Hace el SINPE Movil\n2. Escribi aca el monto en CRC que recargaste, ejemplo: 5000\n\nDespues el admin lo aprueba.", reply_markup=back_kb(), parse_mode="Markdown")
§§elif data == "admin":
§§§if uid != ADMIN_ID:
§§§§await query.answer("No sos admin")
§§§§return
§§§kb = [[InlineKeyboardButton("📦 Pedidos Pendientes", callback_data="admin_pedidos")], [InlineKeyboardButton("💰 Recargas Pendientes", callback_data="admin_recargas")], [InlineKeyboardButton("➕ Agregar Producto", callback_data="admin_add_prod")], [InlineKeyboardButton("👥 Usuarios", callback_data="admin_users")], [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]
§§§await query.edit_message_text("🛠️ *Panel Admin*", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§§elif data == "admin_pedidos":
§§§pend = [p for p in DATA["pedidos"] if p["estado"] == "Pendiente"]
§§§if not pend:
§§§§await query.edit_message_text("No hay pedidos pendientes.", reply_markup=back_kb())
§§§§return
§§§txt = "📦 *Pedidos Pendientes:*\n\n"
§§§kb = []
§§§for p in pend[-10:]:
§§§§txt += f"#{p['id']} - @{p.get('username','')} - {', '.join(p['productos'])} - {p['total_crc']} CRC\n"
§§§§kb.append([InlineKeyboardButton(f"✅ Entregar #{p['id']}", callback_data=f"entregar_{p['id']}")])
§§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin")])
§§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§§elif data.startswith("entregar_"):
§§§pid = int(data.replace("entregar_", ""))
§§§for p in DATA["pedidos"]:
§§§§if p["id"] == pid:
§§§§§p["estado"] = "Entregado"
§§§save()
§§§await query.answer("Entregado ✅")
§§§await query.edit_message_text("✅ Pedido entregado.", reply_markup=back_kb())
§§elif data == "admin_recargas":
§§§pend = [r for r in DATA["recargas"] if r["estado"] == "Pendiente"]
§§§if not pend:
§§§§await query.edit_message_text("No hay recargas pendientes.", reply_markup=back_kb())
§§§§return
§§§txt = "💰 *Recargas Pendientes:*\n\n"
§§§kb = []
§§§for r in pend:
§§§§txt += f"ID {r['id']} - @{r.get('username','')} - {r['monto']} CRC\n"
§§§§kb.append([InlineKeyboardButton(f"✅ Aprobar {r['monto']} - @{r.get('username','')}", callback_data=f"aprobar_{r['id']}")])
§§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin")])
§§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§§elif data.startswith("aprobar_"):
§§§rid = int(data.replace("aprobar_", ""))
§§§for r in DATA["recargas"]:
§§§§if r["id"] == rid and r["estado"] == "Pendiente":
§§§§§r["estado"] = "Aprobada"
§§§§§ru = DATA["users"].get(str(r["user"]))
§§§§§if ru:
§§§§§§ru["saldo"] = ru.get("saldo", 0) + r["monto"]
§§§§§§ru["total_recargado_crc"] = ru.get("total_recargado_crc", 0) + r["monto"]
§§§§§§ru["total_recargado_mxn"] = ru.get("total_recargado_mxn", 0) + round(r["monto"] / 30)
§§§§§§ru.setdefault("historial", []).append(f"Recarga +{r['monto']} CRC")
§§§§§§if ru.get("referred_by"):
§§§§§§§try:
§§§§§§§§ref_id = int(ru["referred_by"])
§§§§§§§§if DATA["users"].get(str(ref_id), {}).get("ref_reward_given", 0) < 10:
§§§§§§§§§pass
§§§§§§§except:
§§§§§§§§pass
§§§save()
§§§await query.answer("Recarga aprobada ✅")
§§§await query.edit_message_text("✅ Recarga aprobada.", reply_markup=back_kb())
§§elif data == "admin_users":
§§§txt = f"👥 Usuarios: {len(DATA['users'])}\nPedidos: {len(DATA['pedidos'])}\nRecargas: {len(DATA['recargas'])}"
§§§await query.edit_message_text(txt, reply_markup=back_kb())
§§elif data == "admin_add_prod":
§§§context.user_data["esperando"] = "add_prod"
§§§await query.edit_message_text("➕ Escribi el producto asi:\n\nNombre | Categoria | PrecioCRC | Stock\n\nEjemplo:\nDisney 1 Mes | Cuentas | 2500 | 5", reply_markup=back_kb())

§async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
§§user = update.effective_user
§§txt = update.message.text.strip() if update.message.text else ""
§§u = get_user(user.id, user.username or "")
§§esp = context.user_data.get("esperando")
§§if esp == "recarga_monto":
§§§try:
§§§§monto = int(txt.replace(",", "").replace(".", ""))
§§§except:
§§§§await update.message.reply_text("Escribi solo el numero, ejemplo: 5000")
§§§§return
§§§r = {"id": len(DATA["recargas"]) + 1, "user": user.id, "username": user.username or "", "monto": monto, "estado": "Pendiente", "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")}
§§§DATA["recargas"].append(r)
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text(f"✅ Solicitud de recarga enviada: {monto} CRC\n\nEl admin la aprueba pronto. Te avisamos.", reply_markup=main_menu(user.id))
§§§try:
§§§§await context.bot.send_message(chat_id=ADMIN_ID, text=f"💰 Nueva recarga #{r['id']}\n@{user.username or user.id} - {monto} CRC")
§§§except:
§§§§pass
§§§return
§§if esp == "add_prod":
§§§if user.id != ADMIN_ID:
§§§§await update.message.reply_text("No sos admin")
§§§§return
§§§try:
§§§§nombre, cat, precio, stock = [x.strip() for x in txt.split("|")]
§§§§nid = str(max([int(k) for k in DATA["productos"].keys()] + [0]) + 1)
§§§§DATA["productos"][nid] = {"nombre": nombre, "categoria": cat, "precio": int(precio), "desc": "Producto Draki Store", "stock": int(stock)}
§§§§save()
§§§§context.user_data["esperando"] = None
§§§§await update.message.reply_text(f"✅ Producto agregado: {nombre}", reply_markup=main_menu(user.id))
§§§except:
§§§§await update.message.reply_text("Formato mal. Usa: Nombre | Categoria | Precio | Stock")
§§§return
§§if txt.startswith("/"):
§§§return
§§await update.message.reply_text("Usa el menu 👇", reply_markup=main_menu(user.id))
§context_bot = None
§def main():
§§threading.Thread(target=lambda: app_flask.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))), daemon=True).start()
§§if not TOKEN:
§§§print("Falta BOT_TOKEN")
§§§return
§§app = Application.builder().token(TOKEN).build()
§§app.add_handler(CommandHandler("start", start))
§§app.add_handler(CallbackQueryHandler(on_callback))
§§app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
§§print("Bot corriendo...")
§§app.run_polling()
§if __name__ == "__main__":
§§main()
'''
exec(CODE.replace("§", "    "))
