import os, json, threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8034693788

app_flask = Flask(__name__)
@app_flask.route('/')
def home(): return "Bot Live!"

def load_data():
    try:
        with open("data.json") as f: return json.load(f)
    except:
        return {"categorias": ["Cuentas", "Recargas"], "productos": {}, "users": {}, "moneda": "CRC", "pago_movil": "SINPE: 64699145 - BCR"}

def save_data():
    with open("data.json", "w") as f: json.dump(DATA, f, indent=2)

DATA = load_data()

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Gestión de Productos", callback_data="admin_productos")],
        [InlineKeyboardButton("💱 Moneda", callback_data="admin_moneda")],
        [InlineKeyboardButton("🆘 Soporte y Redes", callback_data="admin_soporte")],
        [InlineKeyboardButton("👥 Perfiles", callback_data="admin_perfiles")],
        [InlineKeyboardButton("🔙 Volver", callback_data="back_main")],
    ])

def admin_productos_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Agregar Categoría", callback_data="add_categoria")],
        [InlineKeyboardButton("🗑️ Eliminar Categoría", callback_data="list_del_categoria")],
        [InlineKeyboardButton("➕ Agregar Producto", callback_data="add_producto")],
        [InlineKeyboardButton("🗑️ Eliminar Producto", callback_data="list_del_producto")],
        [InlineKeyboardButton("📋 Ver Productos", callback_data="list_ver_productos")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")],
    ])

def admin_moneda_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💵 USD", callback_data="moneda_USD")],
        [InlineKeyboardButton("₡ CRC", callback_data="moneda_CRC")],
        [InlineKeyboardButton("🇲🇽 MXN", callback_data="moneda_MXN")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")],
    ])

def admin_soporte_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📱 Editar WhatsApp", callback_data="edit_whatsapp")],
        [InlineKeyboardButton("📢 Editar Canal", callback_data="edit_canal")],
        [InlineKeyboardButton("💳 Editar Pago Móvil", callback_data="edit_pago_movil")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")],
    ])

def lista_productos_menu(accion):
    kb = []
    for pid, p in DATA["productos"].items():
        kb.append([InlineKeyboardButton(f"{p['nombre']} - {p['precio']} {DATA['moneda']}", callback_data=f"{accion}:{pid}")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_productos")])
    return InlineKeyboardMarkup(kb)

def lista_perfiles_menu():
    kb = []
    for uid, u in DATA["users"].items():
        kb.append([InlineKeyboardButton(f"👤 {u['nombre']} | Saldo: {u.get('saldo',0)}", callback_data=f"perfil:{uid}")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
    return InlineKeyboardMarkup(kb)

def perfil_detalle_menu(uid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Agregar Saldo", callback_data=f"add_saldo:{uid}")],
        [InlineKeyboardButton("➖ Quitar Saldo", callback_data=f"del_saldo:{uid}")],
        [InlineKeyboardButton("🗑️ Eliminar Perfil", callback_data=f"del_perfil:{uid}")],
        [InlineKeyboardButton("⬅️ Volver a Perfiles", callback_data="admin_perfiles")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if str(user.id) not in DATA["users"]:
        DATA["users"][str(user.id)] = {"nombre": user.first_name, "username": user.username or "", "saldo": 0}
        save_data()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🛍️ Tienda", callback_data="tienda")],
        [InlineKeyboardButton("💰 Mi Saldo", callback_data="mi_saldo")],
        [InlineKeyboardButton("🆘 Soporte", callback_data="soporte")],
        [InlineKeyboardButton("🛠️ Admin", callback_data="admin") if user.id == ADMIN_ID else InlineKeyboardButton("📢 Canal", callback_data="canal")],
    ])
    await update.message.reply_text(f"Hola {user.first_name} 👋\nBienvenido a Draki Store", reply_markup=kb)

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    d = query.data
    uid = str(query.from_user.id)

    if d == "admin" and query.from_user.id == ADMIN_ID:
        await query.edit_message_text("🛠️ *Panel Admin*", reply_markup=admin_menu(), parse_mode="Markdown")
    elif d == "admin_back":
        await query.edit_message_text("🛠️ *Panel Admin*", reply_markup=admin_menu(), parse_mode="Markdown")
    elif d == "admin_productos":
        await query.edit_message_text("📦 *Gestión de Productos*", reply_markup=admin_productos_menu(), parse_mode="Markdown")
    elif d == "admin_moneda":
        await query.edit_message_text(f"💱 *Moneda Actual:* {DATA['moneda']}", reply_markup=admin_moneda_menu(), parse_mode="Markdown")
    elif d == "admin_soporte":
        await query.edit_message_text("🆘 *Soporte y Redes*", reply_markup=admin_soporte_menu(), parse_mode="Markdown")
    elif d == "admin_perfiles":
        await query.edit_message_text(f"👥 *Perfiles ({len(DATA['users'])})*\nTocá uno para gestionar su saldo:", reply_markup=lista_perfiles_menu(), parse_mode="Markdown")
    elif d.startswith("perfil:"):
        pid = d.split(":")[1]
        u = DATA["users"].get(pid, {})
        await query.edit_message_text(f"👤 *{u.get('nombre')}*\n@{u.get('username')}\nID: {pid}\n💰 Saldo: {u.get('saldo',0)} {DATA['moneda']}", reply_markup=perfil_detalle_menu(pid), parse_mode="Markdown")
    elif d.startswith("add_saldo:"):
        context.user_data["accion"] = d
        await query.edit_message_text("Escribí cuánto saldo querés AGREGAR (solo el número):")
    elif d.startswith("del_saldo:"):
        context.user_data["accion"] = d
        await query.edit_message_text("Escribí cuánto saldo querés QUITAR (solo el número):")
    elif d.startswith("del_perfil:"):
        pid = d.split(":")[1]
        DATA["users"].pop(pid, None); save_data()
        await query.edit_message_text("Perfil eliminado ✅", reply_markup=lista_perfiles_menu())
    elif d == "list_del_producto":
        await query.edit_message_text("🗑️ *Tocá el producto a eliminar:*", reply_markup=lista_productos_menu("del_producto"), parse_mode="Markdown")
    elif d == "list_ver_productos":
        await query.edit_message_text("📋 *Tocá un producto para verlo:*", reply_markup=lista_productos_menu("ver_producto"), parse_mode="Markdown")
    elif d.startswith("del_producto:"):
        pid = d.split(":")[1]
        DATA["productos"].pop(pid, None); save_data()
        await query.edit_message_text("Producto eliminado ✅", reply_markup=lista_productos_menu("del_producto"))
    elif d.startswith("ver_producto:"):
        pid = d.split(":")[1]
        p = DATA["productos"].get(pid, {})
        await query.edit_message_text(f"📦 {p.get('nombre')}\n💰 {p.get('precio')} {DATA['moneda']}\n📝 {p.get('desc','')}", reply_markup=lista_productos_menu("ver_producto"))
    elif d.startswith("moneda_"):
        DATA["moneda"] = d.replace("moneda_", ""); save_data()
        await query.edit_message_text(f"Moneda cambiada a {DATA['moneda']} ✅", reply_markup=admin_moneda_menu())
    elif d == "mi_saldo":
        u = DATA["users"].get(uid, {"saldo": 0})
        await query.edit_message_text(f"💰 Tu saldo: {u.get('saldo',0)} {DATA['moneda']}")

async def mensajes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    accion = context.user_data.get("accion", "")
    texto = update.message.text.strip()
    if accion.startswith("add_saldo:") and update.effective_user.id == ADMIN_ID:
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] = DATA["users"][pid].get("saldo", 0) + monto
            save_data()
            await update.message.reply_text(f"✅ Saldo agregado: +{monto}\nNuevo saldo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except: await update.message.reply_text("Poné solo el número, ej: 5000")
    elif accion.startswith("del_saldo:") and update.effective_user.id == ADMIN_ID:
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] = DATA["users"][pid].get("saldo", 0) - monto
            save_data()
            await update.message.reply_text(f"✅ Saldo quitado: -{monto}\nNuevo saldo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except: await update.message.reply_text("Poné solo el número, ej: 5000")

def main():
    threading.Thread(target=lambda: app_flask.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))), daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensajes))
    app.run_polling()

if __name__ == "__main__":
    main()
