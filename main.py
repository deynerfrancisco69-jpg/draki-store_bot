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
def home():
§return "Bot Live!"
DATA_FILE = "data.json"
def load():
§try:
§§with open(DATA_FILE) as f:
§§§return json.load(f)
§except:
§§return {"categorias": ["Cuentas", "Recargas", "Juegos"], "productos": {"1": {"nombre": "Netflix 1 Mes", "categoria": "Cuentas", "precio": 3500, "desc": "Cuenta completa", "stock": 10}}, "users": {}, "moneda": "USD", "whatsapp": "https://wa.me/50664699145", "canal": "https://t.me/draki_store", "pago_movil": "BCR - SINPE Movil: 64699145", "pedidos": [], "recargas": [], "cupones": {"DRAKI10": 10}, "tasas": {"USD": 1, "CRC": 500, "MXN": 30}, "vip_config": [{"nombre": "Comun", "min_recarga_mxn": 0, "descuento": 0}, {"nombre": "Plata", "min_recarga_mxn": 100, "descuento": 5}, {"nombre": "Oro", "min_recarga_mxn": 500, "descuento": 10}, {"nombre": "Diamante", "min_recarga_mxn": 1000, "descuento": 15}], "ref_config": {"recompensa_crc": 500, "referidos_necesarios": 3}, "config": {"soporte_txt": "Escribinos, te respondemos rapido.", "sobre_txt": "Draki Store - Tienda digital rapida y segura.", "recarga_min_crc": 1000, "binance_txt": "Binance Pay ID: TU_ID_BINANCE\nRed: USDT\nEnvia y manda comprobante.", "spei_txt": "SPEI / Transferencia MXN\nBanco: TU_BANCO\nCLABE: TU_CLABE\nTitular: TU_NOMBRE\nMinimo: 50 MXN"}}
def save():
§tmp = DATA_FILE + ".tmp"
§with open(tmp, "w") as f:
§§json.dump(DATA, f, indent=2)
§os.replace(tmp, DATA_FILE)
DATA = load()
if "config" not in DATA:
§DATA["config"] = {"soporte_txt": "Escribinos, te respondemos rapido.", "sobre_txt": "Draki Store - Tienda digital rapida y segura.", "recarga_min_crc": 1000, "binance_txt": "Binance Pay ID: TU_ID_BINANCE", "spei_txt": "SPEI / Transferencia MXN - CLABE: TU_CLABE"}
§save()
def get_user(uid, username=""):
§u = DATA["users"].setdefault(str(uid), {"saldo": 0, "moneda": "USD", "carrito": [], "historial": [], "total_recargado_crc": 0, "total_recargado_mxn": 0, "ref_reward_given": 0, "username": username, "fecha_registro": datetime.now().strftime("%Y-%m-%d %H:%M")})
§if username:
§§u["username"] = username
§if "fecha_registro" not in u:
§§u["fecha_registro"] = datetime.now().strftime("%Y-%m-%d %H:%M")
§return u
def precio_en_moneda(monto, moneda):
§if moneda == "USD":
§§return monto
§return round(monto * DATA["tasas"].get(moneda, 1), 2)
def get_vip(user):
§nivel = DATA["vip_config"][0]
§for v in DATA["vip_config"]:
§§if user.get("total_recargado_mxn", 0) >= v["min_recarga_mxn"]:
§§§nivel = v
§return nivel
def grid_btns(btns):
§rows = []
§for i in range(0, len(btns), 2):
§§rows.append(btns[i:i+2])
§return rows
def main_menu(uid):
§u = get_user(uid)
§btns = [InlineKeyboardButton("🛍️ Tienda", callback_data="tienda"), InlineKeyboardButton("🛒 Carrito", callback_data="carrito"), InlineKeyboardButton("👛 Cartera", callback_data="cartera"), InlineKeyboardButton("➕ Recargar", callback_data="recargar"), InlineKeyboardButton("👤 Perfil", callback_data="perfil"), InlineKeyboardButton("🎁 Referidos", callback_data="referidos"), InlineKeyboardButton("👑 Niveles VIP", callback_data="vip"), InlineKeyboardButton("💱 Moneda", callback_data="moneda"), InlineKeyboardButton("🆘 Soporte", callback_data="soporte"), InlineKeyboardButton("ℹ️ Sobre Nosotros", callback_data="sobre")]
§if uid == ADMIN_ID:
§§btns.append(InlineKeyboardButton("🛠️ Admin Panel", callback_data="admin"))
§rows = grid_btns(btns)
§return InlineKeyboardMarkup(rows)
def back_kb(dest="menu"):
§return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data=dest)]])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
§user = update.effective_user
§args = context.args
§u = get_user(user.id, user.username or "")
§if args and args[0].startswith("ref_"):
§§ref_id = args[0].replace("ref_", "")
§§if ref_id != str(user.id) and not u.get("referred_by"):
§§§u["referred_by"] = ref_id
§§§save()
§save()
§txt = f"👋 Hola {user.first_name}!\n\nBienvenido a *Draki Store* 🛍️\nSaldo: {u.get('saldo', 0)} USD\nMoneda: {u.get('moneda', 'USD')}"
§if update.message:
§§await update.message.reply_text(txt, reply_markup=main_menu(user.id), parse_mode="Markdown")
§elif update.callback_query:
§§await update.callback_query.edit_message_text(txt, reply_markup=main_menu(user.id), parse_mode="Markdown")
async def show_tienda(update, query):
§kb = []
§for cat in DATA["categorias"]:
§§kb.append([InlineKeyboardButton(f"📁 {cat}", callback_data=f"cat_{cat}")])
§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
§await query.edit_message_text("🛍️ *Tienda - Categorias*\n\nElegi una categoria:", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
async def show_cat(update, query, cat):
§u = get_user(query.from_user.id)
§m = u.get("moneda", "CRC")
§kb = []
§for pid, p in DATA["productos"].items():
§§if p.get("categoria") == cat:
§§§pr = precio_en_moneda(p["precio"], m)
§§§kb.append([InlineKeyboardButton(f"{p['nombre']} - {pr} {m} ({p.get('stock', 0)})", callback_data=f"prod_{pid}")])
§if not kb:
§§kb.append([InlineKeyboardButton("Sin productos aun", callback_data="tienda")])
§kb.append([InlineKeyboardButton("⬅️ Categorias", callback_data="tienda")])
§kb.append([InlineKeyboardButton("⬅️ Menu", callback_data="menu")])
§await query.edit_message_text(f"📁 *{cat}*\n\nElegi un producto:", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
async def show_prod(update, query, pid):
§p = DATA["productos"].get(pid)
§if not p:
§§await query.answer("No encontrado")
§§return
§u = get_user(query.from_user.id)
§m = u.get("moneda", "USD")
§pr = precio_en_moneda(p["precio"], m)
§vip = get_vip(u)
§pr_final = round(pr * (1 - vip["descuento"] / 100), 2) if vip["descuento"] else pr
§txt = f"*{p['nombre']}*\n\n{p.get('desc','')}\n\nCategoria: {p.get('categoria','')}\nPrecio: {pr} {m}\nVIP {vip['nombre']} (-{vip['descuento']}%): {pr_final} {m}\nStock: {p.get('stock', 0)}"
§kb = [[InlineKeyboardButton("➕ Agregar", callback_data=f"add_{pid}")], [InlineKeyboardButton("💳 Comprar Ahora", callback_data=f"buy_{pid}")], [InlineKeyboardButton("⬅️ Volver", callback_data=f"cat_{p.get('categoria','')}")]]
§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
async def show_carrito(update, query):
§u = get_user(query.from_user.id)
§m = u.get("moneda", "USD")
§cart = u.get("carrito", [])
§if not cart:
§§await query.edit_message_text("🛒 Carrito vacio.", reply_markup=back_kb())
§§return
§total = 0
§txt = "🛒 *Tu Carrito:*\n\n"
§kb = []
§for pid in cart:
§§p = DATA["productos"].get(pid)
§§if p:
§§§pr = precio_en_moneda(p["precio"], m)
§§§total += pr
§§§txt += f"- {p['nombre']} - {pr} {m}\n"
§§§kb.append([InlineKeyboardButton(f"❌ {p['nombre']}", callback_data=f"del_{pid}")])
§txt += f"\nTotal: {total} {m}"
§kb.append([InlineKeyboardButton("💳 Pagar Carrito", callback_data="checkout")])
§kb.append([InlineKeyboardButton("🧹 Vaciar", callback_data="clear_cart")])
§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
async def do_buy(update, query, pid_list):
§u = get_user(query.from_user.id)
§vip = get_vip(u)
§total_crc = 0
§nombres = []
§for pid in pid_list:
§§p = DATA["productos"].get(pid)
§§if p and p.get("stock", 0) > 0:
§§§total_crc += p["precio"]
§§§nombres.append(p["nombre"])
§if not nombres:
§§await query.answer("Sin stock")
§§return
§total_crc = int(total_crc * (1 - vip["descuento"] / 100))
§if u.get("saldo", 0) < total_crc:
§§await query.edit_message_text(f"❌ Sin saldo.\nNecesitas: {total_crc} CRC\nTu saldo: {u.get('saldo', 0)} CRC", reply_markup=back_kb())
§§return
§for pid in pid_list:
§§p = DATA["productos"].get(pid)
§§if p:
§§§p["stock"] = max(0, p.get("stock", 0) - 1)
§u["saldo"] -= total_crc
§u["carrito"] = []
§pedido = {"id": len(DATA["pedidos"]) + 1, "user": query.from_user.id, "username": query.from_user.username or "", "productos": nombres, "total_crc": total_crc, "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "estado": "Pendiente"}
§DATA["pedidos"].append(pedido)
§u.setdefault("historial", []).append(f"Compra: {', '.join(nombres)} -{total_crc} CRC")
§save()
§await query.edit_message_text(f"✅ *Compra exitosa!*\n\nPedido #{pedido['id']}\n{', '.join(nombres)}\nTotal: {total_crc} CRC", reply_markup=back_kb(), parse_mode="Markdown")
§try:
§§await context_bot.send_message(chat_id=ADMIN_ID, text=f"🛒 Nuevo pedido #{pedido['id']}\n@{query.from_user.username or query.from_user.id}\n{', '.join(nombres)} - {total_crc} CRC")
§except:
§§pass

async def show_cartera(update, query):
§u = get_user(query.from_user.id)
§m = u.get("moneda", "USD")
§vip = get_vip(u)
§link = f"https://t.me/{BOT_USERNAME}?start=ref_{query.from_user.id}"
§txt = f"💰 Cartera\n\nSaldo: {u.get('saldo', 0)} {m}\nMoneda: {m}\nVIP: {vip['nombre']} (-{vip['descuento']}%)\nTotal recargado: {u.get('total_recargado', 0)} {m}\nLink: {link}"
§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Recargar", callback_data="recargar")],[InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]))
async def show_perfil(update, query):
§u = get_user(query.from_user.id)
§txt = f"👤 *Perfil*\n\nID: {query.from_user.id}\nUsuario: @{query.from_user.username or 'sin usuario'}\nSaldo: {u.get('saldo', 0)} CRC\nMoneda: {u.get('moneda', 'CRC')}\nFecha registro: {u.get('fecha_registro', '-')}\nTotal recargado: {u.get('total_recargado_crc', 0)} CRC"
§await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")
async def show_referidos(update, query):
§u = get_user(query.from_user.id)
§cfg = DATA["ref_config"]
§link = f"https://t.me/{BOT_USERNAME}?start=ref_{query.from_user.id}"
§count = sum(1 for x in DATA["users"].values() if x.get("referred_by") == str(query.from_user.id) and x.get("total_recargado_crc", 0) > 0)
§txt = f"🎁 *Sistema de Referidos*\n\nTu link:\n{link}\n\nReferidos que recargaron: {count}\nNecesitas: {cfg['referidos_necesarios']} para ganar {cfg['recompensa_crc']} CRC\nRecompensas dadas: {u.get('ref_reward_given', 0)}"
§await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")
async def show_vip(update, query):
§u = get_user(query.from_user.id)
§vip = get_vip(u)
§txt = "👑 *Niveles VIP*\n\n"
§for v in DATA["vip_config"]:
§§marca = "✅ " if v["nombre"] == vip["nombre"] else ""
§§txt += f"{marca}{v['nombre']} - Min: {v['min_recarga_mxn']} MXN - Descuento: {v['descuento']}%\n"
§txt += f"\nTu nivel: {vip['nombre']}\nTu total recargado MXN: {u.get('total_recargado_mxn', 0)}"
§await query.edit_message_text(txt, reply_markup=back_kb(), parse_mode="Markdown")
async def show_recargar(update, query):
§cfg = DATA["config"]
§txt = f"➕ *Recargar Saldo*\n\nMinimo: {cfg.get('recarga_min_crc', 1000)} CRC\n\nElegi metodo:"
§kb = [[InlineKeyboardButton("🟡 Binance", callback_data="rec_binance")], [InlineKeyboardButton("🏦 Transferencia MXN / SPEI", callback_data="rec_spei")], [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]
§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")

async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
§global context_bot
§context_bot = context.bot
§query = update.callback_query
§await query.answer()
§data = query.data
§uid = query.from_user.id
§u = get_user(uid, query.from_user.username or "")
§if data == "menu":
§§await start(update, context)
§elif data == "tienda":
§§await show_tienda(update, query)
§elif data.startswith("cat_"):
§§await show_cat(update, query, data.replace("cat_", ""))
§elif data == "carrito":
§§await show_carrito(update, query)
§elif data == "cartera":
§§await show_cartera(update, query)
§elif data == "perfil":
§§await show_perfil(update, query)
§elif data == "referidos":
§§await show_referidos(update, query)
§elif data == "vip":
§§await show_vip(update, query)
§elif data == "sobre":
§§await query.edit_message_text(f"ℹ️ *Sobre Nosotros*\n\n{DATA['config'].get('sobre_txt', '')}", reply_markup=back_kb(), parse_mode="Markdown")
§elif data == "soporte":
§§cfg = DATA["config"]
§§await query.edit_message_text(f"🆘 *Soporte*\n\n{cfg.get('soporte_txt', '')}\n\nWhatsApp: {DATA['whatsapp']}\nCanal: {DATA['canal']}", reply_markup=back_kb(), parse_mode="Markdown")
§elif data == "moneda":
§§kb = []
§§for mon in DATA["tasas"].keys():
§§§kb.append([InlineKeyboardButton(mon, callback_data=f"mon_{mon}")])
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="menu")])
§§await query.edit_message_text("💱 Elegi moneda:", reply_markup=InlineKeyboardMarkup(kb))
§elif data.startswith("mon_"):
§§u["moneda"] = data.replace("mon_", "")
§§save()
§§await query.edit_message_text(f"✅ Moneda: {u['moneda']}", reply_markup=back_kb())
§elif data.startswith("prod_"):
§§await show_prod(update, query, data.replace("prod_", ""))
§elif data.startswith("add_"):
§§u.setdefault("carrito", []).append(data.replace("add_", ""))
§§save()
§§await query.answer("Agregado ✅")
§elif data.startswith("del_"):
§§pid = data.replace("del_", "")
§§if pid in u.get("carrito", []):
§§§u["carrito"].remove(pid)
§§§save()
§§await show_carrito(update, query)
§elif data == "clear_cart":
§§u["carrito"] = []
§§save()
§§await show_carrito(update, query)
§elif data.startswith("buy_"):
§§await do_buy(update, query, [data.replace("buy_", "")])
§elif data == "checkout":
§§await do_buy(update, query, list(u.get("carrito", [])))
§elif data == "recargar":
§§await show_recargar(update, query)
§elif data == "rec_binance":
§§context.user_data["esperando"] = "recarga_monto"
§§context.user_data["rec_metodo"] = "Binance"
§§await query.edit_message_text(f"🟡 *Binance*\n\n{DATA['config'].get('binance_txt', '')}\n\nMinimo: {DATA['config'].get('recarga_min_crc', 1000)} CRC\n\nEscribi el monto en CRC que recargaste, ejemplo: 5000", reply_markup=back_kb("recargar"), parse_mode="Markdown")
§elif data == "rec_spei":
§§context.user_data["esperando"] = "recarga_monto"
§§context.user_data["rec_metodo"] = "SPEI"
§§await query.edit_message_text(f"🏦 *Transferencia MXN / SPEI*\n\n{DATA['config'].get('spei_txt', '')}\n\nMinimo: {DATA['config'].get('recarga_min_crc', 1000)} CRC\n\nEscribi el monto en CRC que recargaste, ejemplo: 5000", reply_markup=back_kb("recargar"), parse_mode="Markdown")
§elif data == "admin":
§§if uid != ADMIN_ID:
§§§await query.answer("No sos admin")
§§§return
§§kb = [[InlineKeyboardButton("🛍️ Gestion Productos", callback_data="adm_prod_cat")], [InlineKeyboardButton("💰 Gestion Saldo", callback_data="adm_saldo_cat")], [InlineKeyboardButton("👥 Usuarios", callback_data="adm_users")], [InlineKeyboardButton("💱 Gestion Monedas", callback_data="adm_monedas")], [InlineKeyboardButton("🎁 Referidos y VIP", callback_data="adm_refvip")], [InlineKeyboardButton("⚙️ Configuracion", callback_data="adm_config")], [InlineKeyboardButton("⬅️ Menu", callback_data="menu")]]
§§await query.edit_message_text("🛠️ *Admin Panel - Categorias*\n\nElegi una categoria:", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_prod_cat":
§§kb = [[InlineKeyboardButton("➕ Agregar Producto", callback_data="adm_add_prod")], [InlineKeyboardButton("✏️ Editar Producto", callback_data="adm_prod_list_edit_0")], [InlineKeyboardButton("🗑️ Eliminar Producto", callback_data="adm_prod_list_del_0")], [InlineKeyboardButton("📁 Agregar Categoria", callback_data="adm_add_cat")], [InlineKeyboardButton("📦 Pedidos Pendientes", callback_data="adm_pedidos")], [InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]
§§kb.append([InlineKeyboardButton("🗑️ Eliminar Categoría", callback_data="del_cat")])
§§await query.edit_message_text("🛍️ *Gestion Productos*", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_saldo_cat":
§§kb = [[InlineKeyboardButton("➕ Agregar Saldo", callback_data="adm_saldo_list_add_0")], [InlineKeyboardButton("✏️ Editar Saldo", callback_data="adm_saldo_list_edit_0")], [InlineKeyboardButton("🗑️ Quitar Saldo", callback_data="adm_saldo_list_del_0")], [InlineKeyboardButton("💰 Recargas Pendientes", callback_data="adm_recargas")], [InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]
§§await query.edit_message_text("💰 *Gestion Saldo - Recargas Manuales*", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_monedas":
§§txt = "💱 *Gestion Monedas*\n\nTasas actuales (Cuanto vale 1 USD en cada Moneda):\n"
§§for k, v in DATA["tasas"].items():
§§§txt += f"- {k}: {v}\n"
§§kb = [[InlineKeyboardButton("✏️ Editar Tasa", callback_data="adm_edit_tasa")], [InlineKeyboardButton("➕ Agregar Moneda", callback_data="adm_add_moneda")], [InlineKeyboardButton("🗑️ Eliminar Moneda", callback_data="adm_del_moneda")], [InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_refvip":
§§cfg = DATA["ref_config"]
§§txt = f"🎁 *Referidos y VIP*\n\nReferidos: {cfg['referidos_necesarios']} referidos = {cfg['recompensa_crc']} CRC\n\nVIP:\n"
§§for v in DATA["vip_config"]:
§§§txt += f"- {v['nombre']}: Min {v['min_recarga_mxn']} MXN - {v['descuento']}%\n"
§§kb = [[InlineKeyboardButton("✏️ Editar Referidos", callback_data="adm_edit_ref")], [InlineKeyboardButton("✏️ Editar VIP", callback_data="adm_edit_vip")], [InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_config":
§§cfg = DATA["config"]
§§kb = [[InlineKeyboardButton("✏️ Texto Soporte", callback_data="adm_cfg_soporte")], [InlineKeyboardButton("✏️ Texto Sobre Nosotros", callback_data="adm_cfg_sobre")], [InlineKeyboardButton("✏️ WhatsApp / Canal", callback_data="adm_cfg_contacto")], [InlineKeyboardButton("✏️ Binance / SPEI / Minimo", callback_data="adm_cfg_recarga")], [InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]
§§await query.edit_message_text("⚙️ *Configuracion*", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data == "adm_users":
§§txt = "👥 *Usuarios*\n\n"
§§users = list(DATA["users"].items())[-20:]
§§for uid2, uu in users:
§§§txt += f"@{uu.get('username','-')} | ID {uid2} | Saldo {uu.get('saldo',0)} | Recargado {uu.get('total_recargado_crc',0)} | {uu.get('fecha_registro','-')}\n"
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Admin", callback_data="admin")]]), parse_mode="Markdown")
§elif data == "adm_pedidos":
§§pend = [p for p in DATA["pedidos"] if p["estado"] == "Pendiente"]
§§if not pend:
§§§await query.edit_message_text("No hay pedidos pendientes.", reply_markup=back_kb("adm_prod_cat"))
§§§return
§§txt = "📦 *Pedidos Pendientes:*\n\n"
§§kb = []
§§for p in pend[-10:]:
§§§txt += f"#{p['id']} - @{p.get('username','')} - {', '.join(p['productos'])} - {p['total_crc']} CRC\n"
§§§kb.append([InlineKeyboardButton(f"✅ Entregar #{p['id']}", callback_data=f"entregar_{p['id']}")])
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_prod_cat")])
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data.startswith("entregar_"):
§§pid = int(data.replace("entregar_", ""))
§§for p in DATA["pedidos"]:
§§§if p["id"] == pid:
§§§§p["estado"] = "Entregado"
§§save()
§§await query.answer("Entregado ✅")
§§await query.edit_message_text("✅ Pedido entregado.", reply_markup=back_kb("adm_prod_cat"))
§elif data == "adm_recargas":
§§pend = [r for r in DATA["recargas"] if r["estado"] == "Pendiente"]
§§if not pend:
§§§await query.edit_message_text("No hay recargas pendientes.", reply_markup=back_kb("adm_saldo_cat"))
§§§return
§§txt = "💰 *Recargas Pendientes:*\n\n"
§§kb = []
§§for r in pend:
§§§txt += f"ID {r['id']} - @{r.get('username','')} - {r['monto']} CRC - {r.get('metodo','')}\n"
§§§kb.append([InlineKeyboardButton(f"✅ Aprobar {r['monto']} @{r.get('username','')}", callback_data=f"aprobar_{r['id']}")])
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_saldo_cat")])
§§await query.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
§elif data.startswith("aprobar_"):
§§rid = int(data.replace("aprobar_", ""))
§§for r in DATA["recargas"]:
§§§if r["id"] == rid and r["estado"] == "Pendiente":
§§§§r["estado"] = "Aprobada"
§§§§ru = DATA["users"].get(str(r["user"]))
§§§§if ru:
§§§§§ru["saldo"] = ru.get("saldo", 0) + r["monto"]
§§§§§ru["total_recargado_crc"] = ru.get("total_recargado_crc", 0) + r["monto"]
§§§§§ru["total_recargado_mxn"] = ru.get("total_recargado_mxn", 0) + round(r["monto"] / 30)
§§§§§ru.setdefault("historial", []).append(f"Recarga +{r['monto']} CRC ({r.get('metodo','')})")
§§§§§if ru.get("referred_by"):
§§§§§§ref = DATA["users"].get(str(ru["referred_by"]))
§§§§§§if ref:
§§§§§§§cnt = sum(1 for x in DATA["users"].values() if x.get("referred_by") == str(ru["referred_by"]) and x.get("total_recargado_crc", 0) > 0)
§§§§§§§veces = cnt // DATA["ref_config"]["referidos_necesarios"] if DATA["ref_config"]["referidos_necesarios"] > 0 else 0
§§§§§§§if veces > ref.get("ref_reward_given", 0):
§§§§§§§§ref["saldo"] = ref.get("saldo", 0) + DATA["ref_config"]["recompensa_crc"]
§§§§§§§§ref["ref_reward_given"] = veces
§§§save()
§§await query.answer("Aprobada ✅")
§§await query.edit_message_text("✅ Recarga aprobada.", reply_markup=back_kb("adm_saldo_cat"))

§elif data.startswith("adm_prod_list_"):
§§parts = data.split("_")
§§accion = parts[3]
§§page = int(parts[4])
§§ids = list(DATA["productos"].keys())
§§per = 8
§§chunk = ids[page*per:(page+1)*per]
§§kb = []
§§for pid in chunk:
§§§p = DATA["productos"][pid]
§§§kb.append([InlineKeyboardButton(f"{p['nombre']} - {p['precio']} CRC", callback_data=f"adm_prod_{accion}_{pid}")])
§§nav = []
§§if page > 0:
§§§nav.append(InlineKeyboardButton("⬅️ Anterior", callback_data=f"adm_prod_list_{accion}_{page-1}"))
§§if (page+1)*per < len(ids):
§§§nav.append(InlineKeyboardButton("Siguiente ➡️", callback_data=f"adm_prod_list_{accion}_{page+1}"))
§§if nav:
§§§kb.append(nav)
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_prod_cat")])
§§titulo = "Editar" if accion == "edit" else "Eliminar"
§§await query.edit_message_text(f"Elige producto para {titulo} - Pag {page+1}:", reply_markup=InlineKeyboardMarkup(kb))
§elif data.startswith("adm_prod_edit_"):
§§pid = data.replace("adm_prod_edit_", "")
§§context.user_data["esperando"] = f"edit_prod_{pid}"
§§p = DATA["productos"].get(pid, {})
§§await query.edit_message_text(f"✏️ Editando: {p.get('nombre','')}\n\nEscribi asi:\nNombre | Categoria | PrecioCRC | Stock | Descripcion\n\nEjemplo:\nNetflix 1 Mes | Cuentas | 3500 | 10 | Cuenta completa", reply_markup=back_kb("adm_prod_cat"))
§elif data.startswith("adm_prod_del_"):
§§pid = data.replace("adm_prod_del_", "")
§§if pid in DATA["productos"]:
§§§del DATA["productos"][pid]
§§§save()
§§await query.answer("Eliminado ✅")
§§await query.edit_message_text("🗑️ Producto eliminado.", reply_markup=back_kb("adm_prod_cat"))
§elif data.startswith("adm_saldo_list_"):
§§parts = data.split("_")
§§accion = parts[3]
§§page = int(parts[4])
§§uids = list(DATA["users"].keys())
§§per = 8
§§chunk = uids[page*per:(page+1)*per]
§§kb = []
§§for uid2 in chunk:
§§§uu = DATA["users"][uid2]
§§§kb.append([InlineKeyboardButton(f"@{uu.get('username','-')} - Saldo {uu.get('saldo',0)}", callback_data=f"adm_saldo_{accion}_{uid2}")])
§§nav = []
§§if page > 0:
§§§nav.append(InlineKeyboardButton("⬅️ Anterior", callback_data=f"adm_saldo_list_{accion}_{page-1}"))
§§if (page+1)*per < len(uids):
§§§nav.append(InlineKeyboardButton("Siguiente ➡️", callback_data=f"adm_saldo_list_{accion}_{page+1}"))
§§if nav:
§§§kb.append(nav)
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_saldo_cat")])
§§titulo = {"add": "Agregar saldo a", "edit": "Editar saldo de", "del": "Quitar saldo a"}[accion]
§§await query.edit_message_text(f"{titulo} - Pag {page+1}:", reply_markup=InlineKeyboardMarkup(kb))
§elif data.startswith("adm_saldo_add_"):
§§context.user_data["esperando"] = f"saldo_add_{data.replace('adm_saldo_add_', '')}"
§§await query.edit_message_text("Escribi cuanto saldo agregar, ejemplo: 5000", reply_markup=back_kb("adm_saldo_cat"))
§elif data.startswith("adm_saldo_edit_"):
§§context.user_data["esperando"] = f"saldo_edit_{data.replace('adm_saldo_edit_', '')}"
§§await query.edit_message_text("Escribi el nuevo saldo total, ejemplo: 10000", reply_markup=back_kb("adm_saldo_cat"))
§elif data.startswith("adm_saldo_del_"):
§§context.user_data["esperando"] = f"saldo_del_{data.replace('adm_saldo_del_', '')}"
§§await query.edit_message_text("Escribi cuanto saldo quitar, ejemplo: 2000", reply_markup=back_kb("adm_saldo_cat"))
§elif data == "adm_add_prod":
§§context.user_data["esperando"] = "add_prod"
§§await query.edit_message_text("➕ Escribi asi:\nNombre | Categoria | PrecioCRC | Stock\n\nEjemplo:\nDisney 1 Mes | Cuentas | 2500 | 5", reply_markup=back_kb("adm_prod_cat"))
§elif data == "adm_add_cat":
§elif data == "adm_add_cat":
§§context.user_data["esperando"] = "add_cat"
§§await query.edit_message_text("✏️ Escribi el nombre de la nueva categoria:", reply_markup=back_kb("adm_prod_cat"))
§elif data == "del_cat":
§§kb = [[InlineKeyboardButton(f"🗑️ {c}", callback_data=f"del_cat_{c}")] for c in DATA["categorias"]]
§§kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="adm_prod_cat")])
§§await query.edit_message_text("🗑️ Seleccioná la categoría a eliminar:", reply_markup=InlineKeyboardMarkup(kb))
§elif data.startswith("del_cat_"):
§§cat = data.replace("del_cat_", "")
§§if cat in DATA["categorias"]:
§§§DATA["categorias"].remove(cat)
§§§save()
§§await query.edit_message_text(f"🗑️ Categoría eliminada: {cat}", reply_markup=back_kb("adm_prod_cat"))
§elif data == "adm_edit_tasa":
§§context.user_data["esperando"] = "edit_tasa"
§§await query.edit_message_text("✏️ Escribi asi:\nMONEDA | Valor en USD\n\nEjemplo:\nUSD | 500\nMXN | 30", reply_markup=back_kb("adm_monedas"))
§elif data == "adm_add_moneda":
§§context.user_data["esperando"] = "add_moneda"
§§await query.edit_message_text("➕ Escribi asi:\nMONEDA | Valor en USD\n\nEjemplo:\nEUR | 550", reply_markup=back_kb("adm_monedas"))
§elif data == "adm_del_moneda":
§§context.user_data["esperando"] = "del_moneda"
§§await query.edit_message_text("🗑️ Escribi la moneda a eliminar, ejemplo: EUR", reply_markup=back_kb("adm_monedas"))
§elif data == "adm_edit_ref":
§§context.user_data["esperando"] = "edit_ref"
§§await query.edit_message_text("🎁 Escribi asi:\nReferidosNecesarios | RecompensaCRC\n\nEjemplo:\n3 | 500", reply_markup=back_kb("adm_refvip"))
§elif data == "adm_edit_vip":
§§context.user_data["esperando"] = "edit_vip"
§§await query.edit_message_text("👑 Escribi asi, uno por linea:\nNombre | MinMXN | Descuento%\n\nEjemplo:\nPlata | 100 | 5\nOro | 500 | 10\nDiamante | 1000 | 15", reply_markup=back_kb("adm_refvip"))
§elif data == "adm_cfg_soporte":
§§context.user_data["esperando"] = "cfg_soporte"
§§await query.edit_message_text("✏️ Escribi el nuevo texto de Soporte:", reply_markup=back_kb("adm_config"))
§elif data == "adm_cfg_sobre":
§§context.user_data["esperando"] = "cfg_sobre"
§§await query.edit_message_text("✏️ Escribi el nuevo texto de Sobre Nosotros:", reply_markup=back_kb("adm_config"))
§elif data == "adm_cfg_contacto":
§§context.user_data["esperando"] = "cfg_contacto"
§§await query.edit_message_text("✏️ Escribi asi:\nWhatsAppLink | CanalLink\n\nEjemplo:\nhttps://wa.me/50612345678 | https://t.me/tu_canal", reply_markup=back_kb("adm_config"))
§elif data == "adm_cfg_recarga":
§§context.user_data["esperando"] = "cfg_recarga"
§§await query.edit_message_text("✏️ Escribi asi:\nMinimoCRC | TextoBinance | TextoSPEI\n\nEjemplo:\n1000 | Binance Pay ID: 123 | CLABE: 123456", reply_markup=back_kb("adm_config"))


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
§user = update.effective_user
§txt = update.message.text.strip() if update.message.text else ""
§u = get_user(user.id, user.username or "")
§esp = context.user_data.get("esperando")
§if esp == "recarga_monto":
§§try:
§§§monto = int(txt.replace(",", "").replace(".", ""))
§§except:
§§§await update.message.reply_text("Escribi solo el numero, ejemplo: 5000")
§§§return
§§r = {"id": len(DATA["recargas"]) + 1, "user": user.id, "username": user.username or "", "monto": monto, "metodo": context.user_data.get("rec_metodo", ""), "estado": "Pendiente", "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")}
§§DATA["recargas"].append(r)
§§save()
§§context.user_data["esperando"] = None
§§await update.message.reply_text(f"✅ Solicitud enviada: {monto} CRC - {r['metodo']}\nEl admin la aprueba pronto.", reply_markup=main_menu(user.id))
§§try:
§§§await context.bot.send_message(chat_id=ADMIN_ID, text=f"💰 Nueva recarga #{r['id']}\n@{user.username or user.id} - {monto} CRC - {r['metodo']}")
§§except:
§§§pass
§§return
§if esp == "add_prod" and user.id == ADMIN_ID:
§§try:
§§§nombre, cat, precio, stock = [x.strip() for x in txt.split("|")]
§§§nid = str(max([int(k) for k in DATA["productos"].keys()] + [0]) + 1)
§§§DATA["productos"][nid] = {"nombre": nombre, "categoria": cat, "precio": int(precio), "desc": "Producto Draki Store", "stock": int(stock)}
§§§if cat not in DATA["categorias"]:
§§§§DATA["categorias"].append(cat)
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text(f"✅ Agregado: {nombre}", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: Nombre | Categoria | Precio | Stock")
§§return
§if esp and esp.startswith("edit_prod_") and user.id == ADMIN_ID:
§§pid = esp.replace("edit_prod_", "")
§§try:
§§§nombre, cat, precio, stock, desc = [x.strip() for x in txt.split("|")]
§§§DATA["productos"][pid] = {"nombre": nombre, "categoria": cat, "precio": int(precio), "desc": desc, "stock": int(stock)}
§§§if cat not in DATA["categorias"]:
§§§§DATA["categorias"].append(cat)
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text(f"✅ Editado: {nombre}", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: Nombre | Categoria | Precio | Stock | Descripcion")
§§return
§if esp and esp.startswith("saldo_") and user.id == ADMIN_ID:
§§try:
§§§_, accion, target = esp.split("_")
§§§monto = int(txt.replace(",", ""))
§§§tu = DATA["users"].get(target)
§§§if tu:
§§§§if accion == "add":
§§§§§tu["saldo"] = tu.get("saldo", 0) + monto
§§§§elif accion == "edit":
§§§§§tu["saldo"] = monto
§§§§elif accion == "del":
§§§§§tu["saldo"] = max(0, tu.get("saldo", 0) - monto)
§§§§save()
§§§§context.user_data["esperando"] = None
§§§§await update.message.reply_text(f"✅ Saldo actualizado: @{tu.get('username','')} = {tu['saldo']} CRC", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Escribi solo el numero")
§§return
§if esp == "add_cat" and user.id == ADMIN_ID:
§§if txt not in DATA["categorias"]:
§§§DATA["categorias"].append(txt)
§§§save()
§§context.user_data["esperando"] = None
§§await update.message.reply_text(f"✅ Categoria agregada: {txt}", reply_markup=main_menu(user.id))
§§return
§if esp in ("edit_tasa", "add_moneda") and user.id == ADMIN_ID:
§§try:
§§§mon, val = [x.strip() for x in txt.split("|")]
§§§DATA["tasas"][mon.upper()] = float(val)
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text(f"✅ Moneda {mon.upper()} = {val} CRC", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: MONEDA | VALOR")
§§return
§if esp == "del_moneda" and user.id == ADMIN_ID:
§§if txt.upper() in DATA["tasas"]:
§§§del DATA["tasas"][txt.upper()]
§§§save()
§§context.user_data["esperando"] = None
§§await update.message.reply_text(f"✅ Moneda eliminada: {txt.upper()}", reply_markup=main_menu(user.id))
§§return
§if esp == "edit_ref" and user.id == ADMIN_ID:
§§try:
§§§nec, rec = [x.strip() for x in txt.split("|")]
§§§DATA["ref_config"] = {"referidos_necesarios": int(nec), "recompensa_crc": int(rec)}
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text(f"✅ Referidos: {nec} = {rec} CRC", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: Necesarios | Recompensa")
§§return
§if esp == "edit_vip" and user.id == ADMIN_ID:
§§try:
§§§nuevos = [{"nombre": "Comun", "min_recarga_mxn": 0, "descuento": 0}]
§§§for linea in txt.split("\n"):
§§§§nombre, mn, desc = [x.strip() for x in linea.split("|")]
§§§§nuevos.append({"nombre": nombre, "min_recarga_mxn": int(mn), "descuento": int(desc)})
§§§DATA["vip_config"] = nuevos
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text("✅ VIP actualizado", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato por linea: Nombre | MinMXN | Descuento")
§§return
§if esp == "cfg_soporte" and user.id == ADMIN_ID:
§§DATA["config"]["soporte_txt"] = txt
§§save()
§§context.user_data["esperando"] = None
§§await update.message.reply_text("✅ Texto Soporte actualizado", reply_markup=main_menu(user.id))
§§return
§if esp == "cfg_sobre" and user.id == ADMIN_ID:
§§DATA["config"]["sobre_txt"] = txt
§§save()
§§context.user_data["esperando"] = None
§§await update.message.reply_text("✅ Texto Sobre actualizado", reply_markup=main_menu(user.id))
§§return
§if esp == "cfg_contacto" and user.id == ADMIN_ID:
§§try:
§§§wa, canal = [x.strip() for x in txt.split("|")]
§§§DATA["whatsapp"] = wa
§§§DATA["canal"] = canal
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text("✅ Contacto actualizado", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: WhatsAppLink | CanalLink")
§§return
§if esp == "cfg_recarga" and user.id == ADMIN_ID:
§§try:
§§§mn, binance, spei = [x.strip() for x in txt.split("|")]
§§§DATA["config"]["recarga_min_crc"] = int(mn)
§§§DATA["config"]["binance_txt"] = binance
§§§DATA["config"]["spei_txt"] = spei
§§§save()
§§§context.user_data["esperando"] = None
§§§await update.message.reply_text("✅ Recarga configurada", reply_markup=main_menu(user.id))
§§except:
§§§await update.message.reply_text("Formato: Minimo | TextoBinance | TextoSPEI")
§§return
§if txt.startswith("/"):
§§return
§await update.message.reply_text("Usa el menu 👇", reply_markup=main_menu(user.id))
context_bot = None
def main():
§threading.Thread(target=lambda: app_flask.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))), daemon=True).start()
§if not TOKEN:
§§print("Falta BOT_TOKEN")
§§return
§app = Application.builder().token(TOKEN).build()
§app.add_handler(CommandHandler("start", start))
§app.add_handler(CallbackQueryHandler(on_callback))
§app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
§print("Bot corriendo...")
§app.run_polling()
if __name__ == "__main__":
§main()
'''
exec(CODE.replace("§", "    "))
