import os, json, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from flask import Flask
import threading

TOKEN = os.environ.get("TOKEN")
ADMIN_ID = 8034693788
BINANCE_ID = "1218754647"
CLABE = "646180401630780123"

logging.basicConfig(level=logging.INFO)

# --- Archivos de guardado ---
def load(file, default):
    try:
        with open(file, "r") as f:
            return json.load(f)
    except:
        return default

def save(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=2)

def get_users():
    return load("users.json", {})
def get_products():
    prods = load("products.json", [])
    if not prods:
        prods = [
            {"id": 1, "name": "Producto 1", "price": 10, "desc": "Completa aquí la descripción del producto 1."},
            {"id": 2, "name": "Producto 2", "price": 15, "desc": "Completa aquí la descripción del producto 2."},
            {"id": 3, "name": "Producto 3", "price": 20, "desc": "Completa aquí la descripción del producto 3."},
            {"id": 4, "name": "Producto 4", "price": 5, "desc": "Completa aquí la descripción del producto 4."},
        ]
        save("products.json", prods)
    return prods

def main_menu():
    kb = [
        [InlineKeyboardButton("📦 Productos", callback_data="productos")],
        [InlineKeyboardButton("💰 Cartera", callback_data="cartera")],
        [InlineKeyboardButton("📜 Historial", callback_data="historial")],
        [InlineKeyboardButton("🆘 Soporte", callback_data="soporte")],
        [InlineKeyboardButton("👥 Sobre nosotros", callback_data="about")],
        [InlineKeyboardButton("👤 Perfil", callback_data="perfil")],
    ]
    return InlineKeyboardMarkup(kb)

def back_menu():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver al menú", callback_data="menu")]])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    users = get_users()
    uid = str(user.id)
    if uid not in users:
        users[uid] = {"first_name": user.first_name or "", "username": user.username or "", "balance": 0, "history": []}
        save("users.json", users)
    await update.message.reply_text(f"👋 ¡Bienvenido a DrakiStore 🤖 {user.first_name}!", reply_markup=main_menu())

async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    user = q.from_user
    users = get_users()
    uid = str(user.id)
    if uid not in users:
        users[uid] = {"first_name": user.first_name or "", "username": user.username or "", "balance": 0, "history": []}
        save("users.json", users)
    balance = users[uid]["balance"]

    if data == "menu":
        await q.edit_message_text("Elige una opción:", reply_markup=main_menu())
    elif data == "productos":
        prods = get_products()
        kb = []
        for p in prods:
            kb.append([InlineKeyboardButton(f"{p['name']} - {p['price']} USD", callback_data=f"prod_{p['id']}")])
        kb.append([InlineKeyboardButton("⬅️ Volver al menú", callback_data="menu")])
        await q.edit_message_text("📦 Productos:", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("prod_"):
        pid = int(data.split("_")[1])
        prods = get_products()
        p = next((x for x in prods if x["id"] == pid), None)
        if not p:
            await q.edit_message_text("Producto no encontrado.", reply_markup=back_menu())
            return
        kb = [[InlineKeyboardButton("🛒 Comprar con saldo", callback_data=f"buy_{pid}")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="productos")]]
        await q.edit_message_text(f"{p['name']}\nPrecio: {p['price']} USD\n\n{p['desc']}", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("buy_"):
        pid = int(data.split("_")[1])
        prods = get_products()
        p = next((x for x in prods if x["id"] == pid), None)
        if balance < p["price"]:
            await q.edit_message_text("❌ No tienes saldo suficiente. Ve a Cartera > Solicitar recarga.", reply_markup=back_menu())
            return
        users[uid]["balance"] -= p["price"]
        users[uid]["history"].append(f"Compró {p['name']} -{p['price']} USD")
        save("users.json", users)
        await context.bot.send_message(ADMIN_ID, f"🛒 Nueva compra: {user.first_name} (@{user.username}) compró {p['name']} por {p['price']} USD")
        await q.edit_message_text(f"✅ Compraste {p['name']} por {p['price']} USD. Saldo restante: {users[uid]['balance']} USD. Un admin te contactará.", reply_markup=back_menu())
    elif data == "cartera":
        kb = [[InlineKeyboardButton("💳 Solicitar recarga", callback_data="recarga_metodo")],
              [InlineKeyboardButton("⬅️ Volver al menú", callback_data="menu")]]
        await q.edit_message_text(f"💰 Cartera\nTu saldo es: {balance} USD.", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "recarga_metodo":
        kb = [[InlineKeyboardButton("🟡 Binance - USDT", callback_data="rec_binance")],
              [InlineKeyboardButton("🏦 Transferencia MXN", callback_data="rec_mxn")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="cartera")]]
        await q.edit_message_text("¿Cómo quieres recargar?", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "rec_binance":
        kb = [[InlineKeyboardButton("Ya pagué, enviar comprobante", callback_data="rec_amount_Binance")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="recarga_metodo")]]
        await q.edit_message_text(f"🟡 Binance - USDT\nBinance ID: {BINANCE_ID}\nMoneda: USDT\nConcepto / Referencia: MP\nManda el pago y luego manda comprobante.", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "rec_mxn":
        kb = [[InlineKeyboardButton("Ya pagué, enviar comprobante", callback_data="rec_amount_MXN")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="recarga_metodo")]]
        await q.edit_message_text(f"🏦 Transferencia MXN\nClave: {CLABE}\nTitular: Neyda Mercado Ramirez\nEntidad: OpenBank / STP\nConcepto / Referencia: MP", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("rec_amount_"):
        context.user_data["rec_method"] = data.replace("rec_amount_", "")
        context.user_data["waiting"] = "rec_amount"
        await q.edit_message_text("¿Cuánto recargaste en USD? Escribe solo el número, ejemplo: 10", reply_markup=back_menu())
    elif data == "historial":
        h = users[uid]["history"]
        txt = "📜 Historial:\n" + ("\n".join(h) if h else "Aún no tienes movimientos.")
        await q.edit_message_text(txt, reply_markup=back_menu())
    elif data == "soporte":
        context.user_data["waiting"] = "soporte"
        await q.edit_message_text("🆘 Escríbenos tu mensaje y te ayudaremos.", reply_markup=back_menu())
    elif data == "about":
        await q.edit_message_text("👥 Sobre nosotros - Somos DrakiStore, estamos aquí para ayudarte.", reply_markup=back_menu())
    elif data == "perfil":
        kb = [[InlineKeyboardButton("🔐 Panel Admin", callback_data="admin_check")],
              [InlineKeyboardButton("⬅️ Volver al menú", callback_data="menu")]]
        await q.edit_message_text(f"👤 Perfil\nNombre: {user.first_name}\nUsuario: @{user.username}\nTu ID es: {user.id}", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "admin_check":
        if user.id != ADMIN_ID:
            await q.edit_message_text("❌ No tienes permiso.", reply_markup=back_menu())
            return
        kb = [[InlineKeyboardButton("👥 Ver usuarios", callback_data="admin_users")],
              [InlineKeyboardButton("➕ Agregar producto", callback_data="admin_add_prod")],
              [InlineKeyboardButton("✏️ Editar / Eliminar producto", callback_data="admin_edit_list")],
              [InlineKeyboardButton("💰 Poner saldo", callback_data="admin_saldo_list")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="menu")]]
        await q.edit_message_text("🔐 Panel Admin", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "admin_users":
        if user.id != ADMIN_ID:
            return
        txt = "👥 Usuarios registrados:\n\n"
        for uid2, u in users.items():
            txt += f"@{u['username'] or 'sin user'} | ID: {uid2} | Saldo: {u['balance']} USD\n"
        if len(users) == 0:
            txt = "Aún no hay usuarios."
        await q.edit_message_text(txt, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data="admin_check")]]))
    elif data == "admin_saldo_list":
        if user.id != ADMIN_ID:
            return
        kb = []
        for uid2, u in list(users.items())[:8]:
            kb.append([InlineKeyboardButton(f"@{u['username'] or uid2} - {u['balance']} USD", callback_data=f"saldo_user_{uid2}")])
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_check")])
        await q.edit_message_text("Elige un usuario para ponerle saldo:", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("saldo_user_"):
        context.user_data["saldo_target"] = data.replace("saldo_user_", "")
        context.user_data["waiting"] = "saldo_monto"
        await q.edit_message_text("¿Cuánto saldo le quieres poner? Escribe solo el número, ejemplo: 20")
    elif data == "admin_add_prod":
        context.user_data["waiting"] = "prod_name"
        await q.edit_message_text("Escribe el nombre del nuevo producto:")
    elif data == "admin_edit_list":
        prods = get_products()
        kb = []
        for p in prods:
            kb.append([InlineKeyboardButton(f"✏️ {p['name']}", callback_data=f"edit_prod_{p['id']}")])
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_check")])
        await q.edit_message_text("Elige un producto para editar o eliminar:", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("edit_prod_"):
        pid = int(data.split("_")[2])
        context.user_data["edit_pid"] = pid
        kb = [[InlineKeyboardButton("✏️ Cambiar descripción", callback_data="edit_desc")],
              [InlineKeyboardButton("💲 Cambiar precio", callback_data="edit_price")],
              [InlineKeyboardButton("🗑️ Eliminar producto", callback_data="delete_prod")],
              [InlineKeyboardButton("⬅️ Volver", callback_data="admin_edit_list")]]
        await q.edit_message_text("¿Qué quieres cambiar?", reply_markup=InlineKeyboardMarkup(kb))
    elif data == "edit_desc":
        context.user_data["waiting"] = "edit_desc"
        await q.edit_message_text("Escribe la nueva descripción:")
    elif data == "edit_price":
        context.user_data["waiting"] = "edit_price"
        await q.edit_message_text("Escribe el nuevo precio, solo número:")
    elif data == "delete_prod":
        pid = context.user_data.get("edit_pid")
        prods = [p for p in get_products() if p["id"] != pid]
        save("products.json", prods)
        await q.edit_message_text("🗑️ Producto eliminado.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data="admin_check")]]))
    elif data.startswith("approve_") or data.startswith("reject_"):
        # approve_<user_id>_<amount>
        parts = data.split("_")
        action = parts[0]
        target = parts[1]
        amount = int(parts[2])
        users = get_users()
        if target in users:
            if action == "approve":
                users[target]["balance"] += amount
                users[target]["history"].append(f"Recarga +{amount} USD")
                save("users.json", users)
                await context.bot.send_message(int(target), f"✅ Saldo acreditado +{amount} USD. Tu saldo actual es: {users[target]['balance']} USD.")
                await q.edit_message_text(f"✅ Aprobado. Le pusiste +{amount} USD a {target}.")
            else:
                await context.bot.send_message(int(target), "❌ Tu recarga fue rechazada. Contacta a soporte.")
                await q.edit_message_text("❌ Recarga rechazada.")
        else:
            await q.edit_message_text("Usuario no encontrado.")

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text or ""
    waiting = context.user_data.get("waiting")
    users = get_users()
    uid = str(user.id)
    if uid not in users:
        users[uid] = {"first_name": user.first_name or "", "username": user.username or "", "balance": 0, "history": []}
        save("users.json", users)

    if waiting == "rec_amount":
        try:
            amount = int(text.strip())
        except:
            await update.message.reply_text("Escribe solo el número, ejemplo: 10")
            return
        context.user_data["rec_amount"] = amount
        context.user_data["waiting"] = "rec_proof"
        await update.message.reply_text("Ahora manda la captura o el folio del pago.")
    elif waiting == "rec_proof":
        amount = context.user_data.get("rec_amount", 0)
        method = context.user_data.get("rec_method", "")
        kb = [[InlineKeyboardButton("✅ Aprobar", callback_data=f"approve_{uid}_{amount}"),
               InlineKeyboardButton("❌ Rechazar", callback_data=f"reject_{uid}_{amount}")]]
        await context.bot.send_message(ADMIN_ID, f"💳 Nueva recarga\nUsuario: {user.first_name} (@{user.username}) ID: {uid}\nMétodo: {method}\nMonto: {amount} USD\nComprobante: {text}", reply_markup=InlineKeyboardMarkup(kb))
        context.user_data["waiting"] = None
        await update.message.reply_text("✅ Solicitud enviada. Un admin la revisará.", reply_markup=main_menu())
    elif waiting == "soporte":
        await context.bot.send_message(ADMIN_ID, f"🆘 Soporte de {user.first_name} (@{user.username}): {text}")
        context.user_data["waiting"] = None
        await update.message.reply_text("✅ Gracias, tu mensaje fue enviado.", reply_markup=main_menu())
    elif waiting == "saldo_monto":
        try:
            amount = int(text.strip())
        except:
            await update.message.reply_text("Escribe solo el número.")
            return
        target = context.user_data.get("saldo_target")
        users = get_users()
        if target in users:
            users[target]["balance"] += amount
            users[target]["history"].append(f"Recarga +{amount} USD")
            save("users.json", users)
            await context.bot.send_message(int(target), f"✅ Saldo acreditado +{amount} USD. Tu saldo actual es: {users[target]['balance']} USD.")
        context.user_data["waiting"] = None
        await update.message.reply_text(f"✅ Saldo acreditado +{amount} USD a {target}.", reply_markup=main_menu())
    elif waiting == "prod_name":
        context.user_data["new_prod_name"] = text
        context.user_data["waiting"] = "prod_price"
        await update.message.reply_text("Ahora escribe el precio, solo número:")
    elif waiting == "prod_price":
        try:
            price = int(text.strip())
        except:
            await update.message.reply_text("Solo número, ejemplo: 10")
            return
        context.user_data["new_prod_price"] = price
        context.user_data["waiting"] = "prod_desc"
        await update.message.reply_text("Ahora escribe la descripción:")
    elif waiting == "prod_desc":
        prods = get_products()
        new_id = max([p["id"] for p in prods], default=0) + 1
        prods.append({"id": new_id, "name": context.user_data.get("new_prod_name"), "price": context.user_data.get("new_prod_price"), "desc": text})
        save("products.json", prods)
        context.user_data["waiting"] = None
        await update.message.reply_text("✅ Producto agregado.", reply_markup=main_menu())
    elif waiting == "edit_desc":
        pid = context.user_data.get("edit_pid")
        prods = get_products()
        for p in prods:
            if p["id"] == pid:
                p["desc"] = text
        save("products.json", prods)
        context.user_data["waiting"] = None
        await update.message.reply_text("✅ Descripción actualizada.", reply_markup=main_menu())
    elif waiting == "edit_price":
        try:
            price = int(text.strip())
        except:
            await update.message.reply_text("Solo número.")
            return
        pid = context.user_data.get("edit_pid")
        prods = get_products()
        for p in prods:
            if p["id"] == pid:
                p["price"] = price
        save("products.json", prods)
        context.user_data["waiting"] = None
        await update.message.reply_text("✅ Precio actualizado.", reply_markup=main_menu())

# --- Para que Render no se duerma ---
app = Flask(__name__)
@app.route("/")
def home():
    return "DrakiStore bot activo"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    app_tg = ApplicationBuilder().token(TOKEN).build()
    app_tg.add_handler(CommandHandler("start", start))
    app_tg.add_handler(CallbackQueryHandler(on_button))
    app_tg.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app_tg.run_polling()
