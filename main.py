import os, json, threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8034693788

app_flask = Flask(__name__)
@app_flask.route('/')
def home(): return "Bot Live!"

# ===== DATOS =====
def load_data():
    try:
        with open("data.json") as f: return json.load(f)
    except:
        return {
            "categorias": ["Cuentas", "Recargas", "Juegos"],
            "productos": {
                "1": {"nombre": "Netflix 1 Mes", "categoria": "Cuentas", "precio": 3500, "desc": "Cuenta completa 1 mes, perfil privado"},
                "2": {"nombre": "Recarga Free Fire 100 Diamantes", "categoria": "Recargas", "precio": 2500, "desc": "Entrega en 5-10 min por ID"},
            },
            "users": {}, "moneda": "CRC",
            "whatsapp": "https://wa.me/50664699145",
            "canal": "https://t.me/draki_store",
            "pago_movil": "BCR - SINPE Móvil: 64699145\nNombre: GALLO GUEVARA ELIETH CARMEN\nCédula: 206880541"
        }

def save_data():
    with open("data.json", "w") as f: json.dump(DATA, f, indent=2)

DATA = load_data()

# ===== MENÚ PRINCIPAL (EL DE ANTES) =====
def main_menu(user_id):
    kb = [
        [InlineKeyboardButton("🛍️ Tienda", callback_data="tienda")],
        [InlineKeyboardButton("💰 Mi Saldo", callback_data="mi_saldo")],
        [InlineKeyboardButton("🌐 Idioma / Language", callback_data="idioma")],
        [InlineKeyboardButton("🆘 Soporte", callback_data="soporte")],
    ]
    if user_id == ADMIN_ID:
        kb.append([InlineKeyboardButton("🛠️ Panel Admin", callback_data="admin")])
    return InlineKeyboardMarkup(kb)

def tienda_menu():
    kb = []
    for cat in DATA["categorias"]:
        kb.append([InlineKeyboardButton(f"📂 {cat}", callback_data=f"cat:{cat}")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="back_main")])
    return InlineKeyboardMarkup(kb)

def productos_por_cat(cat):
    kb = []
    for pid, p in DATA["productos"].items():
        if p["categoria"] == cat:
            kb.append([InlineKeyboardButton(f"{p['nombre']} - {p['precio']} {DATA['moneda']}", callback_data=f"prod:{pid}")])
    kb.append([InlineKeyboardButton("⬅️ Volver a Tienda", callback_data="tienda")])
    return InlineKeyboardMarkup(kb)

def soporte_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📱 WhatsApp", url=DATA["whatsapp"])],
        [InlineKeyboardButton("📢 Canal de Telegram", url=DATA["canal"])],
        [InlineKeyboardButton("💳 Pago Móvil", callback_data="ver_pago")],
        [InlineKeyboardButton("⬅️ Volver", callback_data="back_main")],
    ])

# ===== ADMIN ORDENADO =====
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

def lista_categorias_menu(accion):
    kb = []
    for cat in DATA["categorias"]:
        kb.append([InlineKeyboardButton(f"📂 {cat}", callback_data=f"{accion}:{cat}")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_productos")])
    return InlineKeyboardMarkup(kb)

def lista_perfiles_menu():
    kb = []
    for uid, u in DATA["users"].items():
        kb.append([InlineKeyboardButton(f"👤 {u['nombre']} | Saldo: {u.get('saldo',0)}", callback_data=f"perfil:{uid}")])
    if not kb:
        kb.append([InlineKeyboardButton("Aún no hay usuarios", callback_data="admin_perfiles")])
    kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
    return InlineKeyboardMarkup(kb)

def perfil_detalle_menu(uid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Agregar Saldo", callback_data=f"add_saldo:{uid}")],
        [InlineKeyboardButton("➖ Quitar Saldo", callback_data=f"del_saldo:{uid}")],
        [InlineKeyboardButton("🗑️ Eliminar Perfil", callback_data=f"del_perfil:{uid}")],
        [InlineKeyboardButton("⬅️ Volver a Perfiles", callback_data="admin_perfiles")],
    ])

# ===== START =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if str(user.id) not in DATA["users"]:
        DATA["users"][str(user.id)] = {"nombre": user.first_name, "username": user.username or "", "saldo": 0}
        save_data()
    await update.message.reply_text(f"Hola {user.first_name} 👋\nBienvenido a *Draki Store*\n\n🛍️ Comprá fácil y rápido", reply_markup=main_menu(user.id), parse_mode="Markdown")

# ===== BOTONES =====
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    d = query.data
    uid = str(query.from_user.id)

    if d == "back_main":
        await query.edit_message_text("🏠 *Menú Principal - Draki Store*", reply_markup=main_menu(query.from_user.id), parse_mode="Markdown")
    elif d == "tienda":
        await query.edit_message_text("🛍️ *Tienda*\nElegí una categoría:", reply_markup=tienda_menu(), parse_mode="Markdown")
    elif d.startswith("cat:"):
        cat = d.split(":", 1)[1]
        await query.edit_message_text(f"📂 *{cat}*", reply_markup=productos_por_cat(cat), parse_mode="Markdown")
    elif d.startswith("prod:"):
        pid = d.split(":")[1]
        p = DATA["productos"].get(pid, {})
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🛒 Comprar", callback_data=f"comprar:{pid}")],
            [InlineKeyboardButton("⬅️ Volver", callback_data=f"cat:{p.get('categoria','')}")]
        ])
        await query.edit_message_text(f"📦 *{p.get('nombre')}*\n💰 Precio: {p.get('precio')} {DATA['moneda']}\n📝 {p.get('desc','')}", reply_markup=kb, parse_mode="Markdown")
    elif d.startswith("comprar:"):
        pid = d.split(":")[1]
        p = DATA["productos"].get(pid, {})
        await query.edit_message_text(f"🛒 *Comprar: {p.get('nombre')}*\n💰 {p.get('precio')} {DATA['moneda']}\n\n💳 *Pago Móvil:*\n{DATA['pago_movil']}\n\nHacé el pago y mandá el comprobante a Soporte.", reply_markup=soporte_menu(), parse_mode="Markdown")
    elif d == "mi_saldo":
        u = DATA["users"].get(uid, {"saldo": 0})
        await query.edit_message_text(f"💰 *Tu saldo:* {u.get('saldo',0)} {DATA['moneda']}", reply_markup=main_menu(query.from_user.id), parse_mode="Markdown")
    elif d == "idioma":
        await query.edit_message_text("🌐 Elegí idioma:\n🇪🇸 Español\n🇺🇸 English", reply_markup=main_menu(query.from_user.id))
    elif d == "soporte":
        await query.edit_message_text("🆘 *Soporte*\nSi tenés dudas escribinos:", reply_markup=soporte_menu(), parse_mode="Markdown")
    elif d == "ver_pago":
        await query.edit_message_text(f"💳 *Pago Móvil:*\n{DATA['pago_movil']}", reply_markup=soporte_menu(), parse_mode="Markdown")

    # ADMIN
    elif d == "admin" and query.from_user.id == ADMIN_ID:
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
    elif d == "list_del_categoria":
        await query.edit_message_text("🗑️ *Tocá la categoría a eliminar:*", reply_markup=lista_categorias_menu("del_categoria"), parse_mode="Markdown")
    elif d.startswith("del_categoria:"):
        cat = d.split(":", 1)[1]
        if cat in DATA["categorias"]: DATA["categorias"].remove(cat)
        save_data()
        await query.edit_message_text("Categoría eliminada ✅", reply_markup=lista_categorias_menu("del_categoria"))
    elif d.startswith("moneda_"):
        DATA["moneda"] = d.replace("moneda_", ""); save_data()
        await query.edit_message_text(f"Moneda cambiada a {DATA['moneda']} ✅", reply_markup=admin_moneda_menu())
    elif d in ["add_categoria", "add_producto", "edit_whatsapp", "edit_canal", "edit_pago_movil"]:
        context.user_data["accion"] = d
        textos = {"add_categoria": "Escribí el nombre de la nueva categoría:", "add_producto": "Escribí el producto así:\n`Nombre | Categoría | Precio | Descripción`\nEj: Netflix 1 Mes | Cuentas | 3500 | Cuenta completa", "edit_whatsapp": "Pegá el nuevo link de WhatsApp:", "edit_canal": "Pegá el nuevo link del Canal:", "edit_pago_movil": "Pegá el nuevo texto de Pago Móvil:"}
        await query.edit_message_text(textos[d])

# ===== MENSAJES =====
async def mensajes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    accion = context.user_data.get("accion", "")
    texto = update.message.text.strip()
    if accion.startswith("add_saldo:"):
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] = DATA["users"][pid].get("saldo", 0) + monto; save_data()
            await update.message.reply_text(f"✅ +{monto} | Nuevo saldo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except: await update.message.reply_text("Solo el número, ej: 5000")
    elif accion.startswith("del_saldo:"):
        pid = accion.split(":")[1]
        try:
            monto = float(texto)
            DATA["users"][pid]["saldo"] = DATA["users"][pid].get("saldo", 0) - monto; save_data()
            await update.message.reply_text(f"✅ -{monto} | Nuevo saldo: {DATA['users'][pid]['saldo']}")
            context.user_data["accion"] = ""
        except: await update.message.reply_text("Solo el número, ej: 5000")
    elif accion == "add_categoria":
        DATA["categorias"].append(texto); save_data()
        await update.message.reply_text(f"✅ Categoría '{texto}' agregada")
        context.user_data["accion"] = ""
    elif accion == "add_producto":
        try:
            nombre, cat, precio, desc = [x.strip() for x in texto.split("|")]
            nid = str(len(DATA["productos"]) + 1)
            DATA["productos"][nid] = {"nombre": nombre, "categoria": cat, "precio": float(precio), "desc": desc}
            save_data()
            await update.message.reply_text(f"✅ Producto '{nombre}' agregado")
            context.user_data["accion"] = ""
        except: await update.message.reply_text("Formato mal. Usá: Nombre | Categoría | Precio | Descripción")
    elif accion == "edit_whatsapp":
        DATA["whatsapp"] = texto; save_data(); await update.message.reply_text("✅ WhatsApp actualizado"); context.user_data["accion"] = ""
    elif accion == "edit_canal":
        DATA["canal"] = texto; save_data(); await update.message.reply_text("✅ Canal actualizado"); context.user_data["accion"] = ""
    elif accion == "edit_pago_movil":
        DATA["pago_movil"] = texto; save_data(); await update.message.reply_text("✅ Pago Móvil actualizado"); context.user_data["accion"] = ""

def main():
    threading.Thread(target=lambda: app_flask.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000))), daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensajes))
    app.run_polling()

if __name__ == "__main__":
    main()
