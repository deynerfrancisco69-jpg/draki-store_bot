import os, json, threading, time
from datetime import datetime
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 8034693788

app_flask = Flask(__name__)
@app_flask.route('/')
def home(): return "Bot Live!"

# ===== DB =====
DATA_FILE = "data.json"
def load():
    try:
        with open(DATA_FILE) as f: return json.load(f)
    except:
        return {"categorias":["Cuentas","Recargas","Juegos"],
        "productos":{"1":{"nombre":"Netflix 1 Mes","categoria":"Cuentas","precio":3500,"desc":"Cuenta completa","stock":10},
                     "2":{"nombre":"Recarga Free Fire 100","categoria":"Recargas","precio":2500,"desc":"Por ID","stock":50}},
        "users":{},"moneda":"CRC","whatsapp":"https://wa.me/50664699145","canal":"https://t.me/draki_store",
        "pago_movil":"BCR - SINPE Movil: 64699145\nNombre: GALLO GUEVARA ELIETH CARMEN\nCedula: 206880541",
        "pedidos":[],"recargas":[],"cupones":{"DRAKI10":10},"tasas":{"CRC":1,"USD":500,"MXN":30}}
def save():
    tmp = DATA_FILE+".tmp"
    with open(tmp,"w") as f: json.dump(DATA,f,indent=2)
    os.replace(tmp, DATA_FILE)
DATA = load()

# ===== IDIOMA =====
T = {
"es": {"menu":"🏠 Menú Principal - Draki Store","productos":"🛍️ Productos","cartera":"👛 Cartera / Mi Saldo","historial":"📜 Historial","soporte":"🆘 Soporte","sobre":"ℹ️ Sobre Nosotros","perfil":"👤 Perfil","idioma":"🌐 Idioma","moneda":"💱 Moneda","admin":"🛠️ Panel Admin","volver":"⬅️ Volver","tienda":"🛍️ Tienda\nElegí categoría:","saldo":"💰 Tu saldo:","sin_saldo":"❌ No tenés saldo suficiente. Recargá en Cartera.","comprar_ok":"✅ Compra exitosa! Se descontó de tu saldo.","pedido_creado":"📦 Pedido creado - Pendiente de entrega","recargar":"➕ Solicitar Recarga","ver_carrito":"🛒 Ver Carrito","agregar":"➕ Agregar al Carrito","sobre_txt":"ℹ️ Draki Store\nTienda digital rápida y segura.\nPagos por SINPE Móvil y saldo interno."},
"en": {"menu":"🏠 Main Menu - Draki Store","productos":"🛍️ Products","cartera":"👛 Wallet / My Balance","historial":"📜 History","soporte":"🆘 Support","sobre":"ℹ️ About Us","perfil":"👤 Profile","idioma":"🌐 Language","moneda":"💱 Currency","admin":"🛠️ Admin Panel","volver":"⬅️ Back","tienda":"🛍️ Shop\nChoose category:","saldo":"💰 Your balance:","sin_saldo":"❌ Not enough balance. Recharge in Wallet.","comprar_ok":"✅ Purchase successful! Deducted from balance.","pedido_creado":"📦 Order created - Pending delivery","recargar":"➕ Request Recharge","ver_carrito":"🛒 View Cart","agregar":"➕ Add to Cart","sobre_txt":"ℹ️ Draki Store\nFast and safe digital store.\nPayments via SINPE Movil and internal balance."}
}
def lang(uid):
    u = DATA["users"].get(str(uid),{})
    return u.get("lang","es")
def tr(uid, k):
    return T[lang(uid)].get(k,k)
def precio_en_moneda(monto_crc, moneda):
    # monto guardado en CRC, convertir
    tasa = DATA["tasas"].get(moneda,1)
    if moneda=="CRC": return monto_crc
    return round(monto_crc / tasa,2)

# ===== MENUS =====
def main_menu(uid):
    t = T[lang(uid)]
    kb=[
        [InlineKeyboardButton(t["productos"], callback_data="tienda")],
        [InlineKeyboardButton(t["cartera"], callback_data="cartera")],
        [InlineKeyboardButton(t["historial"], callback_data="historial")],
        [InlineKeyboardButton(t["soporte"], callback_data="soporte")],
        [InlineKeyboardButton(t["sobre"], callback_data="sobre")],
        [InlineKeyboardButton(t["perfil"], callback_data="perfil")],
        [InlineKeyboardButton(t["idioma"], callback_data="idioma_menu")],
        [InlineKeyboardButton(t["moneda"], callback_data="moneda_menu")],
    ]
    if uid==ADMIN_ID: kb.append([InlineKeyboardButton(t["admin"], callback_data="admin")])
    return InlineKeyboardMarkup(kb)

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Gestión de Productos", callback_data="admin_productos")],
        [InlineKeyboardButton("💱 Moneda / Tasas", callback_data="admin_moneda")],
        [InlineKeyboardButton("🆘 Soporte y Redes", callback_data="admin_soporte")],
        [InlineKeyboardButton("👥 Perfiles", callback_data="admin_perfiles")],
        [InlineKeyboardButton("📊 Estadísticas", callback_data="admin_stats")],
        [InlineKeyboardButton("📣 Mensaje a Todos", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🎟️ Cupones", callback_data="admin_cupones")],
        [InlineKeyboardButton("📦 Pedidos Pendientes", callback_data="admin_pedidos")],
        [InlineKeyboardButton("💳 Recargas Pendientes", callback_data="admin_recargas")],
        [InlineKeyboardButton("🔙 Volver", callback_data="back_main")],
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if str(u.id) not in DATA["users"]:
        DATA["users"][str(u.id)] = {"nombre":u.first_name,"username":u.username or "","saldo":0,"lang":"es","moneda":"CRC","pais":"Costa Rica","carrito":[],"historial":[]}
        save()
    await update.message.reply_text(T[lang(u.id)]["menu"], reply_markup=main_menu(u.id))

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; await q.answer(); d=q.data; uid=q.from_user.id; suid=str(uid); u=DATA["users"].get(suid)
    if not u:
        DATA["users"][suid]={"nombre":q.from_user.first_name,"username":q.from_user.username or "","saldo":0,"lang":"es","moneda":"CRC","pais":"Costa Rica","carrito":[],"historial":[]}; save(); u=DATA["users"][suid]
    t=T[lang(uid)]; moneda=u.get("moneda","CRC")

    if d=="back_main":
        await q.edit_message_text(t["menu"], reply_markup=main_menu(uid))
    elif d=="tienda":
        kb=[[InlineKeyboardButton(f"📂 {c}", callback_data=f"cat:{c}")] for c in DATA["categorias"]]
        kb.append([InlineKeyboardButton(f"🛒 Ver Carrito ({len(u.get('carrito',[]))})", callback_data="ver_carrito")])
        kb.append([InlineKeyboardButton(t["volver"], callback_data="back_main")])
        await q.edit_message_text(t["tienda"], reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("cat:"):
        cat=d.split(":",1)[1]
        kb=[]
        for pid,p in DATA["productos"].items():
            if p["categoria"]==cat:
                pr=precio_en_moneda(p["precio"], moneda)
                kb.append([InlineKeyboardButton(f"{p['nombre']} - {pr} {moneda} | Stock:{p.get('stock',0)}", callback_data=f"prod:{pid}")])
        kb.append([InlineKeyboardButton(t["volver"], callback_data="tienda")])
        await q.edit_message_text(f"📂 {cat}", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("prod:"):
        pid=d.split(":")[1]; p=DATA["productos"].get(pid,{})
        pr=precio_en_moneda(p.get("precio",0), moneda)
        kb=InlineKeyboardMarkup([[InlineKeyboardButton(t["agregar"], callback_data=f"add_cart:{pid}")],[InlineKeyboardButton("🛒 Comprar Ahora", callback_data=f"buy_now:{pid}")],[InlineKeyboardButton(t["volver"], callback_data=f"cat:{p.get('categoria','')}")]])
        await q.edit_message_text(f"📦 {p.get('nombre')}\n💰 {pr} {moneda}\n📝 {p.get('desc','')}\n📦 Stock: {p.get('stock',0)}", reply_markup=kb)
    elif d.startswith("add_cart:"):
        pid=d.split(":")[1]; u.setdefault("carrito",[]).append(pid); save()
        await q.edit_message_text(f"✅ Agregado al carrito!\nCarrito: {len(u['carrito'])} productos", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["ver_carrito"], callback_data="ver_carrito")],[InlineKeyboardButton("Seguir Comprando", callback_data="tienda")]]))
    elif d=="ver_carrito":
        cart=u.get("carrito",[])
        if not cart:
            await q.edit_message_text("🛒 Carrito vacío", reply_markup=main_menu(uid)); return
        total_crc=sum(DATA["productos"][pid].get("precio",0) for pid in cart if pid in DATA["productos"])
        total=precio_en_moneda(total_crc, moneda)
        txt="🛒 *Carrito:*\n"
        for pid in cart:
            p=DATA["productos"].get(pid,{})
            txt+=f"- {p.get('nombre')} - {precio_en_moneda(p.get('precio',0),moneda)} {moneda}\n"
        txt+=f"\n💰 Total: {total} {moneda}\n💳 Tu saldo: {u.get('saldo',0)} {moneda if moneda=='CRC' else 'CRC (saldo en CRC)'}"
        # saldo guardado en CRC, convertir para comparar
        saldo_crc=u.get("saldo",0)
        kb=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Pagar Todo con Saldo", callback_data="checkout")],[InlineKeyboardButton("🗑️ Vaciar Carrito", callback_data="clear_cart")],[InlineKeyboardButton(t["volver"], callback_data="tienda")]])
        await q.edit_message_text(txt, reply_markup=kb, parse_mode="Markdown")
    elif d=="clear_cart":
        u["carrito"]=[]; save(); await q.edit_message_text("🗑️ Carrito vaciado", reply_markup=main_menu(uid))
    elif d=="checkout" or d.startswith("buy_now:"):
        if d.startswith("buy_now:"):
            pid=d.split(":")[1]; cart=[pid]
        else: cart=u.get("carrito",[])
        if not cart: await q.edit_message_text("Carrito vacío", reply_markup=main_menu(uid)); return
        total_crc=sum(DATA["productos"][pid].get("precio",0) for pid in cart if pid in DATA["productos"])
        if u.get("saldo",0) < total_crc:
            await q.edit_message_text(f"{t['sin_saldo']}\nNecesitas: {total_crc} CRC\nTenés: {u.get('saldo',0)} CRC", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["recargar"], callback_data="cartera")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]])); return
        # descontar
        u["saldo"]-=total_crc
        for pid in cart:
            if pid in DATA["productos"]:
                DATA["productos"][pid]["stock"]=max(0, DATA["productos"][pid].get("stock",0)-1)
                DATA["pedidos"].append({"id":len(DATA["pedidos"])+1,"user":suid,"nombre":u["nombre"],"producto":DATA["productos"][pid]["nombre"],"monto":DATA["productos"][pid]["precio"],"estado":"Pendiente","fecha":datetime.now().strftime("%d/%m %H:%M")})
                u.setdefault("historial",[]).append(f"Compra: {DATA['productos'][pid]['nombre']} - {DATA['productos'][pid]['precio']} CRC - {datetime.now().strftime('%d/%m')}")
        u["carrito"]=[]; save()
        await q.edit_message_text(f"{t['comprar_ok']}\n{t['pedido_creado']}\n📦 Pedido #{len(DATA['pedidos'])}", reply_markup=main_menu(uid))
        # avisar admin
        try: await context.bot.send_message(ADMIN_ID, f"🔔 Nuevo pedido #{len(DATA['pedidos'])}\nUsuario: {u['nombre']} @{u.get('username')}\nTotal: {total_crc} CRC\nEstado: Pendiente")
        except: pass
    elif d=="cartera":
        saldo_crc=u.get("saldo",0); saldo=precio_en_moneda(saldo_crc, moneda) if moneda=="CRC" else saldo_crc
        await q.edit_message_text(f"👛 *Cartera*\n{t['saldo']} {saldo_crc} CRC\nMoneda vista: {moneda}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["recargar"], callback_data="solicitar_recarga")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]]), parse_mode="Markdown")
    elif d=="solicitar_recarga":
        context.user_data["accion"]="recarga_monto"
        await q.edit_message_text("💳 ¿Cuánto querés recargar? Escribí solo el número en CRC, ej: 5000")
    elif d=="historial":
        h=u.get("historial",[])
        txt="📜 *Historial:*\n" + ("\n".join(h) if h else "Sin movimientos todavía")
        # pedidos
        for p in DATA["pedidos"]:
            if p["user"]==suid: txt+=f"\n📦 Pedido #{p['id']} - {p['producto']} - {p['estado']}"
        await q.edit_message_text(txt, reply_markup=main_menu(uid), parse_mode="Markdown")
    elif d=="soporte":
        await q.edit_message_text("🆘 *Soporte*", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📱 WhatsApp", url=DATA["whatsapp"])],[InlineKeyboardButton("📢 Canal", url=DATA["canal"])],[InlineKeyboardButton("💳 Pago Móvil", callback_data="ver_pago")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]]), parse_mode="Markdown")
    elif d=="ver_pago":
        await q.edit_message_text(f"💳 *Pago Móvil:*\n{DATA['pago_movil']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(t["volver"], callback_data="soporte")]]), parse_mode="Markdown")
    elif d=="sobre":
        await q.edit_message_text(t["sobre_txt"], reply_markup=main_menu(uid))
    elif d=="perfil":
        await q.edit_message_text(f"👤 *{u['nombre']}*\n@{u.get('username')}\nID: {suid}\n💰 Saldo: {u.get('saldo',0)} CRC\n🌍 País: {u.get('pais')}\n💱 Moneda: {u.get('moneda')}\n🌐 Idioma: {u.get('lang')}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Saldo", callback_data="solicitar_recarga")],[InlineKeyboardButton("✏️ Editar País", callback_data="edit_pais")],[InlineKeyboardButton("💱 Cambiar Moneda", callback_data="moneda_menu")],[InlineKeyboardButton("📜 Ver Historial", callback_data="historial")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]]), parse_mode="Markdown")
    elif d=="edit_pais":
        context.user_data["accion"]="edit_pais"; await q.edit_message_text("🌍 Escribí tu país, ej: Costa Rica")
    elif d=="idioma_menu":
        await q.edit_message_text("🌐 Elegí idioma / Choose language:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🇪🇸 Español", callback_data="lang:es")],[InlineKeyboardButton("🇺🇸 English", callback_data="lang:en")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]]))
    elif d.startswith("lang:"):
        u["lang"]=d.split(":")[1]; save(); await q.edit_message_text(T[u["lang"]]["menu"], reply_markup=main_menu(uid))
    elif d=="moneda_menu":
        await q.edit_message_text("💱 Elegí moneda:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💵 USD", callback_data="set_moneda:USD")],[InlineKeyboardButton("₡ CRC", callback_data="set_moneda:CRC")],[InlineKeyboardButton("🇲🇽 MXN", callback_data="set_moneda:MXN")],[InlineKeyboardButton(t["volver"], callback_data="back_main")]]))
    elif d.startswith("set_moneda:"):
        u["moneda"]=d.split(":")[1]; save(); await q.edit_message_text(f"✅ Moneda: {u['moneda']}", reply_markup=main_menu(uid))
    # ADMIN
    elif d=="admin" and uid==ADMIN_ID:
        await q.edit_message_text("🛠️ Panel Admin", reply_markup=admin_menu())
    elif d=="admin_back":
        await q.edit_message_text("🛠️ Panel Admin", reply_markup=admin_menu())
    elif d=="admin_productos":
        await q.edit_message_text("📦 Gestión Productos", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Categoría", callback_data="add_categoria")],[InlineKeyboardButton("🗑️ Eliminar Categoría", callback_data="list_del_categoria")],[InlineKeyboardButton("➕ Agregar Producto", callback_data="add_producto")],[InlineKeyboardButton("🗑️ Eliminar Producto", callback_data="list_del_producto")],[InlineKeyboardButton("📋 Ver Productos", callback_data="list_ver_productos")],[InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d=="admin_moneda":
        await q.edit_message_text(f"💱 Moneda global: {DATA['moneda']}\nTasas: {DATA['tasas']}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("💵 USD", callback_data="moneda_USD")],[InlineKeyboardButton("₡ CRC", callback_data="moneda_CRC")],[InlineKeyboardButton("🇲🇽 MXN", callback_data="moneda_MXN")],[InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d=="admin_soporte":
        await q.edit_message_text("🆘 Soporte", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📱 Editar WhatsApp", callback_data="edit_whatsapp")],[InlineKeyboardButton("📢 Editar Canal", callback_data="edit_canal")],[InlineKeyboardButton("💳 Editar Pago Móvil", callback_data="edit_pago_movil")],[InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d=="admin_perfiles":
        kb=[]
        for pid_, uu in DATA["users"].items():
            kb.append([InlineKeyboardButton(f"👤 {uu['nombre']} | {uu.get('saldo',0)} CRC", callback_data=f"perfil_admin:{pid_}")])
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text(f"👥 Perfiles ({len(DATA['users'])})", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("perfil_admin:"):
        pid_=d.split(":")[1]; uu=DATA["users"].get(pid_,{})
        await q.edit_message_text(f"👤 {uu.get('nombre')}\nSaldo: {uu.get('saldo',0)}\nPaís: {uu.get('pais')}\nMoneda: {uu.get('moneda')}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Agregar Saldo", callback_data=f"add_saldo:{pid_}")],[InlineKeyboardButton("➖ Quitar Saldo", callback_data=f"del_saldo:{pid_}")],[InlineKeyboardButton("🗑️ Eliminar", callback_data=f"del_perfil:{pid_}")],[InlineKeyboardButton("⬅️ Volver", callback_data="admin_perfiles")]]))
    elif d.startswith("add_saldo:"):
        context.user_data["accion"]=d; await q.edit_message_text("Monto a AGREGAR (solo número):")
    elif d.startswith("del_saldo:"):
        context.user_data["accion"]=d; await q.edit_message_text("Monto a QUITAR (solo número):")
    elif d.startswith("del_perfil:"):
        DATA["users"].pop(d.split(":")[1],None); save(); await q.edit_message_text("Eliminado ✅", reply_markup=admin_menu())
    elif d=="admin_stats":
        total_ventas=sum(p["monto"] for p in DATA["pedidos"])
        total_saldo=sum(uu.get("saldo",0) for uu in DATA["users"].values())
        await q.edit_message_text(f"📊 *Estadísticas*\n👥 Usuarios: {len(DATA['users'])}\n📦 Pedidos: {len(DATA['pedidos'])}\n💰 Ventas totales: {total_ventas} CRC\n💳 Saldo total usuarios: {total_saldo} CRC\n📦 Productos: {len(DATA['productos'])}", reply_markup=admin_menu(), parse_mode="Markdown")
    elif d=="admin_broadcast":
        context.user_data["accion"]="broadcast"; await q.edit_message_text("📣 Escribí el mensaje que querés mandar a TODOS los usuarios:")
    elif d=="admin_cupones":
        await q.edit_message_text(f"🎟️ Cupones: {DATA['cupones']}\nPara crear: CUPON|DESCUENTO ej: NAVIDAD|20", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("➕ Crear Cupón", callback_data="add_cupon")],[InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")]]))
    elif d=="add_cupon":
        context.user_data["accion"]="add_cupon"; await q.edit_message_text("Escribí: CODIGO|DESCUENTO ej: DRAKI20|20")
    elif d=="admin_pedidos":
        kb=[]
        for p in DATA["pedidos"]:
            if p["estado"]=="Pendiente":
                kb.append([InlineKeyboardButton(f"#{p['id']} {p['producto']} - {p['nombre']}", callback_data=f"entregar:{p['id']}")])
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text("📦 Pedidos Pendientes - Tocá para marcar Entregado:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("entregar:"):
        pid_=int(d.split(":")[1])
        for p in DATA["pedidos"]:
            if p["id"]==pid_: p["estado"]="Entregado"; save()
            # avisar cliente
            try: await context.bot.send_message(int(p["user"]), f"✅ Tu pedido #{pid_} ({p['producto']}) ya fue ENTREGADO 🎉")
            except: pass
        await q.edit_message_text("✅ Marcado como Entregado", reply_markup=admin_menu())
    elif d=="admin_recargas":
        kb=[]
        for r in DATA["recargas"]:
            if r["estado"]=="Pendiente":
                kb.append([InlineKeyboardButton(f"{r['nombre']} - {r['monto']} CRC", callback_data=f"ver_recarga:{r['id']}")])
        kb.append([InlineKeyboardButton("⬅️ Volver", callback_data="admin_back")])
        await q.edit_message_text("💳 Recargas Pendientes:", reply_markup=InlineKeyboardMarkup(kb))
    elif d.startswith("ver_recarga:"):
        rid=int(d.split(":")[1]); r=next((x for x in DATA["recargas"] if x["id"]==rid),None)
        if r: await q.edit_message_text(f"💳 Recarga #{rid}\nUsuario: {r['nombre']}\nMonto: {r['monto']}\nFoto: {'Sí' if r.get('foto') else 'No'}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Aprobar", callback_data=f"aprobar_r
