import os, json, threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ.get("TOKEN")
ADMIN_ID = 8034693788

SETTINGS_FILE = "settings.json"
def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE) as f: return json.load(f)
        except: pass
    return {"whatsapp":"50670734923","channel":"https://wa.me/50670734923"}
SETTINGS = load_settings()
def save_settings():
    try:
        with open(SETTINGS_FILE,"w") as f: json.dump(SETTINGS,f)
    except: pass

RATES = {"USD":1.0,"MXN":19.1552,"CRC":447.3777,"BRL":5.949,"ARS":1568.1257,"CLP":1022.9363,"COP":3507.072,"PEN":3.4241,"EUR":0.9117}
SYMBOLS = {"USD":"$","MXN":"$","CRC":"₡","BRL":"R$","ARS":"$","CLP":"$","COP":"$","PEN":"S/","EUR":"€"}
FLAGS = {"USD":"🇺🇸","MXN":"🇲🇽","CRC":"🇨🇷","BRL":"🇧🇷","ARS":"🇦🇷","CLP":"🇨🇱","COP":"🇨🇴","PEN":"🇵🇪","EUR":"🇪🇺"}

DATA_FILE = "data.json"
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE) as f: return json.load(f)
        except: pass
    return {
        "Free Fire": [{"name":"100 Diamantes","price":2.5,"desc":"Recarga rapida Free Fire"},{"name":"310 Diamantes","price":7.0,"desc":"Recarga rapida Free Fire"}],
        "Streaming": [{"name":"Netflix 1 Mes","price":4.0,"desc":"Cuenta completa 4K"},{"name":"Disney+ 1 Mes","price":3.5,"desc":"Cuenta completa"}],
        "Recargas": [{"name":"Recarga $5","price":5.0,"desc":"Recarga general"}]
    }
DATA = load_data()
def save_data():
    try:
        with open(DATA_FILE,"w") as f: json.dump(DATA,f)
    except: pass

TEXTS = {
    "es": {"welcome":"👋 Bienvenido a *Draki Store* 🔥\nElige una opcion:","products":"🛍️ Categorias:","cats":"Elige una categoria:","back":"⬅️ Volver","admin":"⚙️ Admin","lang":"🌐 Idioma","curr":"💱 Moneda","buy":"📲 Comprar por WhatsApp","admin_title":"⚙️ Panel Admin\nSolo vos podes ver esto.","addcat":"➕ Agregar Categoria","delcat":"🗑️ Eliminar Categoria","addprod":"➕ Agregar Producto","delprod":"🗑️ Eliminar Producto","rate":"💱 Cambiar Tasas","setwa":"📲 Cambiar WhatsApp","setcanal":"📢 Cambiar Canal","choose_lang":"🌐 Elige tu idioma:","choose_curr":"💱 Elige tu moneda:","price":"Precio","wallet":"💰 Cartera","history":"🧾 Historial","support":"🆘 Soporte","about":"👥 Sobre Nosotros","profile":"👤 Perfil"},
    "en": {"welcome":"👋 Welcome to *Draki Store* 🔥\nChoose an option:","products":"🛍️ Categories:","cats":"Choose a category:","back":"⬅️ Back","admin":"⚙️ Admin","lang":"🌐 Language","curr":"💱 Currency","buy":"📲 Buy on WhatsApp","admin_title":"⚙️ Admin Panel\nOnly you can see this.","addcat":"➕ Add Category","delcat":"🗑️ Delete Category","addprod":"➕ Add Product","delprod":"🗑️ Delete Product","rate":"💱 Change Rates","setwa":"📲 Change WhatsApp","setcanal":"📢 Change Channel","choose_lang":"🌐 Choose your language:","choose_curr":"💱 Choose your currency:","price":"Price","wallet":"💰 Wallet","history":"🧾 History","support":"🆘 Support","about":"👥 About Us","profile":"👤 Profile"},
    "pt": {"welcome":"👋 Bem-vindo a *Draki Store* 🔥\nEscolha uma opcao:","products":"🛍️ Categorias:","cats":"Escolha uma categoria:","back":"⬅️ Voltar","admin":"⚙️ Admin","lang":"🌐 Idioma","curr":"💱 Moeda","buy":"📲 Comprar no WhatsApp","admin_title":"⚙️ Painel Admin\nSo voce pode ver isso.","addcat":"➕ Adicionar Categoria","delcat":"🗑️ Excluir Categoria","addprod":"➕ Adicionar Produto","delprod":"🗑️ Excluir Produto","rate":"💱 Alterar Taxas","setwa":"📲 Mudar WhatsApp","setcanal":"📢 Mudar Canal","choose_lang":"🌐 Escolha seu idioma:","choose_curr":"💱 Escolha sua moeda:","price":"Preco","wallet":"💰 Carteira","history":"🧾 Historico","support":"🆘 Suporte","about":"👥 Sobre Nos","profile":"👤 Perfil"}
}

user_lang = {}; user_curr = {}; user_state = {}
def get_lang(uid): return user_lang.get(uid,"es")
def get_curr(uid): return user_curr.get(uid,"USD")
def fmt_price(uid, usd):
    cur = get_curr(uid); return f"{SYMBOLS.get(cur,'$')}{usd*RATES.get(cur,1):,.2f} {cur}"
def wa_link(text=""): return f"https://wa.me/{SETTINGS.get('whatsapp','50670734923')}?text={text}"
def channel_link():
    c = SETTINGS.get('channel','')
    return c if c.startswith("http") else f"https://wa.me/{SETTINGS.get('whatsapp','50670734923')}"

def main_menu(uid):
    t = TEXTS[get_lang(uid)]
    kb = [
        [InlineKeyboardButton("🛍️ Productos", callback_data="cats")],
        [InlineKeyboardButton(t["wallet"], callback_data="wallet"), InlineKeyboardButton(t["history"], callback_data="history")],
        [InlineKeyboardButton(t["support"], callback_data="support"), InlineKeyboardButton(t["about"], callback_data="about")],
        [InlineKeyboardButton(t["profile"], callback_data="profile")],
        [InlineKeyboardButton(f"{t['lang']}", callback_data="langs"), InlineKeyboardButton(f"{t['curr']} ({get_curr(uid)})", callback_data="currs")],
    ]
    if uid == ADMIN_ID:
        kb.append([InlineKeyboardButton(t["admin"], callback_data="admin")])
    kb.append([InlineKeyboardButton("📲 WhatsApp", url=wa_link("Hola Draki Store")), InlineKeyboardButton("📢 Canal", url=channel_link())])
    return InlineKeyboardMarkup(kb)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = [[InlineKeyboardButton("🇪🇸 Español", callback_data="lang_es"), InlineKeyboardButton("🇺🇸 English", callback_data="lang_en"), InlineKeyboardButton("🇧🇷 Português", callback_data="lang_pt")]]
    await update.message.reply_text(TEXTS["es"]["choose_lang"], reply_markup=InlineKeyboardMarkup(kb))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer(); uid = q.from_user.id; data = q.data; t = TEXTS[get_lang(uid)]
    back = [[InlineKeyboardButton(t["back"], callback_data="menu")]]
    if data.startswith("lang_"):
        user_lang[uid] = data.split("_")[1]; t = TEXTS[get_lang(uid)]
        await q.edit_message_text(t["welcome"], reply_markup=main_menu(uid), parse_mode="Markdown")
    elif data == "menu":
        await q.edit_message_text(t["welcome"], reply_markup=main_menu(uid), parse_mode="Markdown")
    elif data == "langs":
        kb = [[InlineKeyboardButton("🇪🇸 Español", callback_data="lang_es"), InlineKeyboardButton("🇺🇸 English", callback_data="lang_en"), InlineKeyboardButton("🇧🇷 Português", callback_data="lang_pt")],[InlineKeyboardButton(t["back"], callback_data="menu")]]
        await q.edit_message_text(t["choose_lang"], reply_markup=InlineKeyboardMarkup(kb))
    elif data == "currs":
        kb=[]; row=[]
        for c in RATES:
            row.append(InlineKeyboardButton(f"{FLAGS.get(c,'')} {c}", callback_data=f"curr_{c}"))
            if len(row)==3: kb.append(row); row=[]
        if row: kb.append(row)
        kb.append([InlineKeyboardButton(t["back"], callback_data="menu")])
        await q.edit_message_text(t["choose_curr"], reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("curr_"):
        user_curr[uid] = data.split("_")[1]
        await q.edit_message_text(t["welcome"], reply_markup=main_menu(uid), parse_mode="Markdown")
    elif data == "wallet":
        await q.edit_message_text(f"💰 *{t['wallet']}*\n\nSaldo: *{fmt_price(uid,0)}*\nUSD: $0.00\n\nRecarga por WhatsApp para agregar saldo.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📲 Recargar", url=wa_link("Hola quiero recargar saldo"))],[InlineKeyboardButton("📢 Canal", url=channel_link())]]+back), parse_mode="Markdown")
    elif data == "history":
        await q.edit_message_text(f"🧾 *{t['history']}*\n\nAun no tienes compras.\nCuando compres algo, aqui va a salir.", reply_markup=InlineKeyboardMarkup(back), parse_mode="Markdown")
    elif data == "support":
        await q.edit_message_text(f"🆘 *{t['support']}*\n\n¿Necesitas ayuda?\nEscribinos por WhatsApp y te atendemos.\n\n📲 WhatsApp: +{SETTINGS.get('whatsapp')}\n📢 Canal: Unete para ofertas y novedades.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📲 WhatsApp Soporte", url=wa_link("Hola necesito ayuda"))],[InlineKeyboardButton("📢 Canal de WhatsApp", url=channel_link())]]+back), parse_mode="Markdown")
    elif data == "about":
        await q.edit_message_text(f"👥 *Sobre Nosotros - Draki Store* 🔥\n\nTienda digital de confianza.\nRecargas, Streaming y mas.\nEntrega rapida y soporte 24/7.\n\n📲 WhatsApp: +{SETTINGS.get('whatsapp')}\n📢 Canal: Unete para no perderte ofertas.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📲 WhatsApp", url=wa_link("Hola Draki Store"))],[InlineKeyboardButton("📢 Canal de WhatsApp", url=channel_link())]]+back), parse_mode="Markdown")
    elif data == "profile":
        u = q.from_user
        await q.edit_message_text(f"👤 *{t['profile']}*\n\nNombre: {u.first_name}\nUsername: @{u.username or 'sin username'}\nID: {uid}\nIdioma: {get_lang(uid).upper()}\nMoneda: {get_curr(uid)}", reply_markup=InlineKeyboardMarkup(back), parse_mode="Markdown")
    elif data == "cats":
        kb=[]
        for cat in DATA: kb.append([InlineKeyboardButton(f"📁 {cat}", callback_data=f"cat_{cat}")])
        kb.append([InlineKeyboardButton(t["back"], callback_data="menu")])
        await q.edit_message_text(t["cats"], reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("cat_"):
        cat = data[4:]; kb=[]
        for p in DATA.get(cat,[]): kb.append([InlineKeyboardButton(f"{p['name']} - {fmt_price(uid,p['price'])}", callback_data=f"prod_{cat}|{p['name']}")])
        kb.append([InlineKeyboardButton(t["back"], callback_data="cats")])
        await q.edit_message_text(f"📁 *{cat}*\n{t['products']}", reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    elif data.startswith("prod_"):
        _, rest = data.split("_",1); cat, name = rest.split("|",1)
        p = next((x for x in DATA.get(cat,[]) if x["name"]==name), None)
        if not p: return
        txt = f"🛍️ *{p['name']}*\n📁 {cat}\n📝 {p.get('desc','')}\n\n💵 {t['price']}: *{fmt_price(uid,p['price'])}*\nUSD: ${p['price']:.2f}"
        kb = [[InlineKeyboardButton(t["buy"], url=wa_link(f"Hola quiero comprar {p['name']}"))],[InlineKeyboardButton("📢 Canal", url=channel_link())],[InlineKeyboardButton(t["back"], callback_data=f"cat_{cat}")]]
        await q.edit_message_text(txt, reply_markup=InlineKeyboardMarkup(kb), parse_mode="Markdown")
    elif data == "admin":
        if uid != ADMIN_ID:
            await q.edit_message_text("⛔ No tienes acceso.", reply_markup=main_menu(uid)); return
        kb = [[InlineKeyboardButton(t["addcat"], callback_data="a_addcat")],[InlineKeyboardButton(t["delcat"], callback_data="a_delcat")],[InlineKeyboardButton(t["addprod"], callback_data="a_addprod")],[InlineKeyboardButton(t["delprod"], callback_data="a_delprod")],[InlineKeyboardButton(t["rate"], callback_data="a_rate")],[InlineKeyboardButton(t["setwa"], callback_data="a_setwa")],[InlineKeyboardButton(t["setcanal"], callback_data="a_setcanal")],[InlineKeyboardButton(t["back"], callback_data="menu")]]
        info = f"\n\nWhatsApp: {SETTINGS.get('whatsapp')}\nCanal: {SETTINGS.get('channel')}\nTasas: " + ", ".join([f"{k}:{v}" for k,v in RATES.items()])
        await q.edit_message_text(t["admin_title"]+info, reply_markup=InlineKeyboardMarkup(kb))
    elif data == "a_addcat":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_cat"; await q.edit_message_text("✍️ Escribi el nombre de la nueva categoria:")
    elif data == "a_delcat":
        if uid!=ADMIN_ID: return
        kb=[[InlineKeyboardButton(f"🗑️ {c}", callback_data=f"delcat_{c}")] for c in DATA]
        kb.append([InlineKeyboardButton(t["back"], callback_data="admin")])
        await q.edit_message_text("Elige categoria a eliminar:", reply_markup=InlineKeyboardMarkup(kb))
    elif data.startswith("delcat_"):
        cat=data[7:]; DATA.pop(cat,None); save_data(); await q.edit_message_text(f"✅ Categoria {cat} eliminada.", reply_markup=main_menu(uid))
    elif data == "a_addprod":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_prod"; await q.edit_message_text("✍️ Escribi asi:\nCategoria | Producto | Precio USD | Descripcion\n\nEjemplo:\nFree Fire | 500 Diamantes | 10 | Recarga rapida")
    elif data == "a_delprod":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_delprod"; await q.edit_message_text("✍️ Escribi asi:\nCategoria | Producto")
    elif data == "a_rate":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_rate"; await q.edit_message_text("✍️ Escribi asi:\nMONEDA NUEVO_VALOR\nEjemplo:\nMXN 20")
    elif data == "a_setwa":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_wa"; await q.edit_message_text(f"✍️ Nuevo WhatsApp sin + ni espacios.\nActual: {SETTINGS.get('whatsapp')}")
    elif data == "a_setcanal":
        if uid!=ADMIN_ID: return
        user_state[uid]="wait_canal"; await q.edit_message_text(f"✍️ Pegá el link del Canal.\nActual: {SETTINGS.get('channel')}")

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID: return
    st = user_state.get(uid); txt = update.message.text.strip()
    if st=="wait_cat":
        if txt not in DATA: DATA[txt]=[]; save_data()
        user_state.pop(uid,None); await update.message.reply_text(f"✅ Categoria {txt} creada.", reply_markup=main_menu(uid))
    elif st=="wait_prod":
        try:
            parts=[p.strip() for p in txt.split("|")]
            cat, name, price, desc = parts[0], parts[1], float(parts[2]), parts[3] if len(parts)>3 else ""
            if cat not in DATA: DATA[cat]=[]
            DATA[cat].append({"name":name,"price":price,"desc":desc}); save_data()
            user_state.pop(uid,None); await update.message.reply_text(f"✅ Producto {name} agregado a {cat}.", reply_markup=main_menu(uid))
        except: await update.message.reply_text("❌ Formato mal. Usa: Categoria | Producto | Precio | Descripcion")
    elif st=="wait_delprod":
        try:
            cat,name=[p.strip() for p in txt.split("|")]
            DATA[cat]=[p for p in DATA.get(cat,[]) if p["name"]!=name]; save_data()
            user_state.pop(uid,None); await update.message.reply_text(f"✅ Producto {name} eliminado.", reply_markup=main_menu(uid))
        except: await update.message.reply_text("❌ Formato mal.")
    elif st=="wait_rate":
        try:
            cur,val=txt.split(); RATES[cur.upper()]=float(val); user_state.pop(uid,None)
            await update.message.reply_text(f"✅ Tasa {cur.upper()} = {val}", reply_markup=main_menu(uid))
        except: await update.message.reply_text("❌ Usa: MXN 20")
    elif st=="wait_wa":
        num = txt.replace("+","").replace(" ","").strip(); SETTINGS["whatsapp"]=num; save_settings(); user_state.pop(uid,None)
        await update.message.reply_text(f"✅ WhatsApp cambiado a +{num}", reply_markup=main_menu(uid))
    elif st=="wait_canal":
        SETTINGS["channel"]=txt; save_settings(); user_state.pop(uid,None)
        await update.message.reply_text(f"✅ Canal actualizado: {txt}", reply_markup=main_menu(uid))

app_flask = Flask(__name__)
@app_flask.route("/")
def home(): return "Bot Live!"
def run_flask():
    port=int(os.environ.get("PORT",10000)); app_flask.run(host="0.0.0.0", port=port)
def main():
    threading.Thread(target=run_flask, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()
if __name__=="__main__": main()
