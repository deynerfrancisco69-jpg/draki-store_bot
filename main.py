import os
import hmac
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import deque
from aiohttp import web, ClientSession, ClientTimeout

# CONFIGURACIÓN

def env(name):
    value = os.getenv(name, '').strip()
    if not value:
        raise RuntimeError('Falta la variable ' + name)
    return value

TOKEN = env('BOT_TOKEN')
ADMIN = int(env('ADMIN_ID'))
DB = env('SUPABASE_URL').rstrip('/')
KEY = env('SUPABASE_KEY')
HOST = env('RENDER_EXTERNAL_URL').rstrip('/')

if not DB.startswith('https://') or not HOST.startswith('https://'):
    raise RuntimeError('Revisa las direcciones HTTPS de Supabase y Render')

SECRET = hmac.digest(
    TOKEN.encode(),
    b'draki-webhook-v1',
    'sha256'
).hex()

HEADERS = {
    'apikey': KEY,
    'Prefer': 'resolution=merge-duplicates,return=representation'
}

if KEY.startswith('eyJ'):
    HEADERS['Authorization'] = 'Bearer ' + KEY

# IDIOMAS

LANG = {
    'es': '🇪🇸 Español',
    'en': '🇺🇸 English',
    'pt': '🇧🇷 Português'
}

TEXT = {
    'es': 'Productos|Mi saldo|Historial|Soporte|Sobre nosotros|Perfil|Idioma|Moneda|Usuarios|Monedas|Tienda|Idiomas|Configuración|Inicio|Próximamente|Sin productos disponibles|Registro|Total recargado|Manual|Automática|Sin usuario|Categorías|Sin categorías disponibles|Usuarios registrados|Sin movimientos|Sin descripción|Volver|Siguiente',
    'en': 'Products|My balance|History|Support|About us|Profile|Language|Currency|Users|Currencies|Store|Languages|Settings|Home|Coming soon|No products available|Joined|Total added|Manual|Automatic|No username|Categories|No categories available|Registered users|No activity|No description|Back|Next',
    'pt': 'Produtos|Meu saldo|Histórico|Suporte|Sobre nós|Perfil|Idioma|Moeda|Usuários|Moedas|Loja|Idiomas|Configurações|Início|Em breve|Nenhum produto disponível|Cadastro|Total recarregado|Manual|Automática|Sem nome de usuário|Categorias|Nenhuma categoria disponível|Usuários cadastrados|Sem movimentações|Sem descrição|Voltar|Próximo'
}

MENU = [
    'shop',
    'wallet',
    'history',
    'support',
    'about',
    'profile',
    'lang',
    'currency'
]

ICONS = [
    '🛍️',
    '💰',
    '📜',
    '🎧',
    '🏪',
    '👤',
    '🌐',
    '💱'
]

PANEL = [
    ('🛍️', 0),
    ('💰', 1),
    ('👥', 8),
    ('📜', 2),
    ('💱', 9),
    ('🎧', 3),
    ('🏪', 10),
    ('🌐', 11),
    ('🔌', 'APIs'),
    ('⚙️', 12)
]

PROMPT = (
    '🐉 DRAKI STORE\n\n'
    '🇪🇸 Selecciona tu idioma\n'
    '🇺🇸 Choose your language\n'
    '🇧🇷 Escolha seu idioma'
)

LANG_BUTTONS = [
    (label, 'set:' + code)
    for code, label in LANG.items()
]

# CONEXIONES

async def call(session, service, method, url, **kwargs):
    try:
        async with session.request(
            method,
            url,
            allow_redirects=False,
            **kwargs
        ) as r:
            if not 200 <= r.status < 300:
                if service == 'editMessageText':
                    if 'message is not modified' in await r.text():
                        return {}
                if service == 'answerCallbackQuery':
                   return {}
                    
                raise RuntimeError(
                    f'{service} HTTP {r.status}'
                )

            return await r.json()

    except RuntimeError:
        raise

    except Exception:
        raise RuntimeError(
            'Error de conexión con ' + service
        ) from None

async def tg(session, method, **data):
    return await call(
        session,
        method,
        'POST',
        f'https://api.telegram.org/bot{TOKEN}/{method}',
        json=data
    )

async def db(session, table, payload=None, **params):
    return await call(
        session,
        'Supabase ' + table,
        'POST' if payload else 'GET',
        DB + '/rest/v1/' + table,
        headers=HEADERS,
        params=params,
        json=payload
    )

# BOTONES DE DOS COLUMNAS

def keyboard(items):
    buttons = [
        dict(text=t, callback_data=k)
        for t, k in items
    ]

    return {
        'inline_keyboard': [
            buttons[i:i+2]
            for i in range(0, len(buttons), 2)
        ]
    }

# FECHA Y HORA

def date(value):
    return datetime.fromisoformat(
        value.replace('Z', '+00:00')
    ).astimezone(
        ZoneInfo('America/Costa_Rica')
    ).strftime('%d/%m/%Y %H:%M')

# PANTALLAS DEL BOT

async def screen(session, user, action):
    uid = user['id']
    admin = uid == ADMIN

    if action in ('start', 'lang'):
        return PROMPT, LANG_BUTTONS

    # REGISTRO Y SELECCIÓN DE IDIOMA

    if action.startswith('set:') and action[4:] in LANG:
        data = dict(
            telegram_id=uid,
            username=user.get('username'),
            full_name=' '.join(
                user.get(k, '')
                for k in ('first_name', 'last_name')
            ).strip(),
            language=action[4:]
        )

        rows = await db(
            session,
            'profiles',
            data,
            on_conflict='telegram_id'
        )

        action = 'home'

    else:
        rows = await db(
            session,
            'profiles',
            telegram_id=f'eq.{uid}',
            limit='1'
        )

    if not rows:
        return PROMPT, LANG_BUTTONS

    p = rows[0]

    lang = (
        p['language']
        if p['language'] in LANG
        else 'es'
    )

    t = TEXT[lang].split('|')

    home = [
        ('🏠 ' + t[13], 'home')
    ]

    money = f"{p['balance']:.2f} {p['currency']}"

    # PANEL ADMINISTRATIVO

    if admin and (
        action == 'admin'
        or action.startswith('a:')
    ):
        buttons = [
            (
                icon + ' ' + (
                    t[label]
                    if isinstance(label, int)
                    else label
                ),
                f'a:{i}'
            )
            for i, (icon, label) in enumerate(PANEL)
        ]

        if action == 'admin':
            return (
                '🐉 DRAKI ADMIN\n\n'
                '👑 Admin S',
                buttons + home
            )

        back = [
            ('⚙️ Admin', 'admin')
        ] + home

        # LISTA DE USUARIOS

        if action == 'a:2':
            users = await db(
                session,
                'profiles',
                select='telegram_id,username',
                order='id.desc',
                limit='10'
            )

            return (
                '👥 ' + t[23] + ' (≤10)\n\n'
                + '\n'.join(
                    f"{u['telegram_id']} · {u['username'] or '—'}"
                    for u in users
                ),
                back
            )

        # ESTADO DE APIS

        if action == 'a:8':
            await tg(session, 'getMe')

            return (
                '🔌 APIs\n\n'
                '✅ Telegram\n'
                '✅ Supabase\n\n'
                + t[14]
                + '\n\n'
                '⚪ Cloudinary\n'
                '⚪ Frankfurter\n'
                '⚪ Turnstile\n'
                '⚪ LibreTranslate\n'
                '⚪ Discord\n'
                '⚪ Resend',
                back
            )

        # GESTIÓN DE PRODUCTOS

        if action == 'a:0':
            return (
                buttons[0][0],
                [
                    ('📚 ' + t[21], 'shop')
                ] + back
            )

        return (
            next(
                (
                    name
                    for name, k in buttons
                    if k == action
                ),
                'Admin'
            ) + ' · ' + t[14],
            back
        )

    # PERFIL

    if action == 'profile':
        name = (
            '@' + p['username']
            if p.get('username')
            else t[20]
        )

        return (
            f"👤 {name}\n\n"
            f"🆔 ID · {uid}\n"
            f"💰 {money}\n"
            f"💱 {t[7]} · {p['currency']}\n"
            f"📅 {t[16]} · {date(p['created_at'])}\n"
            f"📊 {t[17]} · "
            f"{p['total_recharged']:.2f} {p['currency']}",
            home
        )

    # CARTERA

    if action == 'wallet':
        return (
            '💰 ' + t[1] + '\n\n' + money,
            home
        )

    # HISTORIAL

    if action == 'history':
        lines = []

        for table, icon, col in [
            ('orders', '🛍️', 'total'),
            ('topups', '💰', 'claimed_amount')
        ]:
            records = await db(
                session,
                table,
                telegram_id=f'eq.{uid}',
                order='created_at.desc',
                select='id,created_at,currency,' + col,
                limit='10'
            )

            for row in records:
                ts = row['created_at']

                lines.append(
                    (
                        ts,
                        f"{icon} #{row['id']} · "
                        f"{date(ts)} · "
                        f"{row[col]} {row['currency']}"
                    )
                )

        return (
            '📜 ' + t[2] + '\n\n'
            + (
                '\n'.join(
                    x[1]
                    for x in sorted(
                        lines,
                        reverse=True
                    )[:10]
                )
                or t[24]
            ),
            home
        )

    # TRADUCCIÓN DE PRODUCTOS

    def local(row, key):
        return (
            row.get(key + '_' + lang)
            or row.get(key + '_es')
            or t[25]
        )

    # CATEGORÍAS Y PRODUCTOS

    if action == 'shop':
        action = 'list:0:0'

    parts = action.split(':')

    if (
        len(parts) == 3
        and parts[0] == 'list'
        and all(x.isdigit() for x in parts[1:])
    ):
        cat, page = map(int, parts[1:])
        if cat:
            return await lista_familias(session, cat, page, lang)

        query = dict(
            active='eq.true',
            select='id,name_es,name_en,name_pt',
            order='id.asc',
            limit='9',
            offset=str(page * 8)
        )

        if cat:
            query['category_id'] = f'eq.{cat}'

        items = await db(
            session,
            'products' if cat else 'categories',
            **query
        )

        buttons = [
            (
                local(x, 'name')[:50],
                f"item:{x['id']}"
                if cat
                else f"list:{x['id']}:0"
            )
            for x in items[:8]
        ]

        if page:
            buttons.append(
                (
                    '◀️ ' + t[26],
                    f'list:{cat}:{page-1}'
                )
            )

        if len(items) > 8:
            buttons.append(
                (
                    t[27] + ' ▶️',
                    f'list:{cat}:{page+1}'
                )
            )

        if cat:
            buttons.append(
                ('📚 ' + t[21], 'shop')
            )

        return (
            t[0 if cat else 21]
            if items
            else t[15 if cat else 22],
            buttons + home
        )

    # FICHA INDIVIDUAL DEL PRODUCTO

    if action.startswith('item:') and action[5:].isdigit():
        items = await db(
            session,
            'products',
            id='eq.' + action[5:],
            active='eq.true',
            select=(
                'category_id,name_es,name_en,name_pt,'
                'description_es,description_en,description_pt,'
                'price,currency,delivery_type'
            )
        )

        if not items:
            return t[15], home

        x = items[0]

        return (
            f"🛍️ {local(x, 'name')[:100]}\n\n"
            f"{local(x, 'description')[:1600]}\n\n"
            f"💵 {x['price']:.2f} {x['currency']}\n"
            f"📦 {t[18 if x['delivery_type'] == 'manual' else 19]}",
            [
                (
                    '◀️ ' + t[26],
                    f"list:{x['category_id']}:0"
                )
            ] + home
        )

    # FUNCIONES PENDIENTES

    if action in ('support', 'about', 'currency'):
        return (
            t[MENU.index(action)] + ' · ' + t[14],
            home
        )

    # MENÚ PRINCIPAL

    buttons = [
        (
            ICONS[i] + ' ' + t[i],
            key
        )
        for i, key in enumerate(MENU)
    ]

    if admin:
        buttons.append(
            ('⚙️ Admin', 'admin')
        )

    return (
        '🐉 DRAKI STORE\n\n'
        '━━━━━━━━━━━━━━━━\n'
        f'💰 {money}\n'
        '━━━━━━━━━━━━━━━━',
        buttons
    )

# PROCESAMIENTO DE MENSAJES

async def handle(session, update):
    cb = update.get('callback_query', {})

    msg = (
        cb.get('message')
        or update.get('message', {})
    )

    user = (
        cb.get('from')
        or msg.get('from', {})
    )

    chat = msg.get('chat', {})

    if (
        chat.get('type') != 'private'
        or chat.get('id') != user.get('id')
    ):
        return

    if cb:
        if user["id"] == ADMIN:
            try:
                await tg(
                    session,
                    'answerCallbackQuery',
                    callback_query_id=cb['id']
                )

            except RuntimeError:
                pass

        action = cb.get('data') or 'home'

    else:
        command = (
            msg.get('text', '').split()
            or ['']
        )[0].split('@')[0]

        action = {
            '/start': 'start',
            '/admin': 'admin',
            '/idioma': 'lang'
        }.get(command, 'home')

    text, buttons = await screen(
        session,
        user,
        action
    )

    data = dict(
        chat_id=chat['id'],
        text=text,
        reply_markup=keyboard(buttons)
    )

    if cb:
        data['message_id'] = msg['message_id']

    try:
        await tg(
            session,
            'editMessageText' if cb else 'sendMessage',
            **data
        )

    except RuntimeError as exc:
        if (
            not cb
            or str(exc) != "editMessageText HTTP 400"
        ):
            raise

        data.pop("message_id", None)

        await tg(
            session,
            "sendMessage",
            **data
        )
# SEGURIDAD DEL WEBHOOK

seen = deque(maxlen=1024)
lock = asyncio.Lock()

SESSION = web.AppKey('session', ClientSession)

async def webhook(request):
    received = request.headers.get(
        'X-Telegram-Bot-Api-Secret-Token',
        ''
    )

    if not hmac.compare_digest(
        received.encode(),
        SECRET.encode()
    ):
        raise web.HTTPForbidden()

    update = await request.json()

    async with lock:
        if update['update_id'] not in seen:
            try:
                await handle(
                    request.app[SESSION],
                    update
                )

            except RuntimeError as e:
                print(str(e), flush=True)
                raise web.HTTPServiceUnavailable() from None

            seen.append(update['update_id'])

    return web.Response(text='ok')

# INICIO AUTOMÁTICO

async def startup(app):
    async with ClientSession(
        timeout=ClientTimeout(total=8)
    ) as session:
        app[SESSION] = session

        await db(
            session,
            'profiles',
            select='id',
            limit='1'
        )

        await tg(
            session,
            'setWebhook',
            url=HOST + '/telegram',
            secret_token=SECRET,
            allowed_updates=[
                'message',
                'callback_query'
            ],
            max_connections=1
        )

        print(
            'Draki Store · Supabase OK · Webhook OK',
            flush=True
        )

        yield

async def health(request):
    return web.Response(
        text='Draki Store OK'
    )

app = web.Application(
    client_max_size=1024 * 1024
)

app.cleanup_ctx.append(startup)
app.router.add_get('/', health)
app.router.add_post('/telegram', webhook)
# DRAKI STORE V2 - ADMINISTRACIÓN

from admin_products import (
    admin_action,
    admin_text,
    clear_state
)

original_handle = handle


async def handle(session, update):
    cb = update.get("callback_query", {})

    msg = (
        cb.get("message")
        or update.get("message", {})
    )

    user = (
        cb.get("from")
        or msg.get("from", {})
    )

    chat = msg.get("chat", {})

    if (
        user.get("id") != ADMIN
        or chat.get("type") != "private"
        or chat.get("id") != ADMIN
    ):
        return await original_handle(
            session,
            update
        )

    result = None

    if cb:
        action = cb.get("data", "")

        if action == "a:0" or action.startswith("p:"):
            try:
                await tg(
                    session,
                    "answerCallbackQuery",
                    callback_query_id=cb["id"]
                )
            except RuntimeError:
                pass

            result = await admin_action(
                session,
                user,
                action
            )

        else:
            await clear_state(session)

    else:
        text = msg.get("text", "").strip()

        if text.startswith("/"):
            await clear_state(session)

        elif text:
            result = await admin_text(
                session,
                user,
                text
            )

    if result is None:
        return await original_handle(
            session,
            update
        )

    text, buttons = result

    data = {
        "chat_id": chat["id"],
        "text": text,
        "reply_markup": keyboard(buttons)
    }

    if cb:
        data["message_id"] = msg["message_id"]

    await tg(
        session,
        "editMessageText" if cb else "sendMessage",
        **data
    )
    # DRAKI STORE V3 - GESTIÓN DE USUARIOS

from admin_users import (
    users_action,
    users_text,
    check_access
)

handle_v2 = handle


async def handle(session, update):
    cb = update.get("callback_query", {})

    msg = (
        cb.get("message")
        or update.get("message", {})
    )

    user = (
        cb.get("from")
        or msg.get("from", {})
    )

    chat = msg.get("chat", {})

    if (
        chat.get("type") != "private"
        or chat.get("id") != user.get("id")
    ):
        return

    uid = user["id"]

    if uid != ADMIN:

        if cb:
            try:
                await tg(
                    session,
                    "answerCallbackQuery",
                    callback_query_id=cb["id"]
                )

            except RuntimeError:
                pass

        blocked_message = await check_access(
            session,
            user
        )

        if blocked_message:
            await tg(
                session,
                "sendMessage",
                chat_id=uid,
                text=blocked_message
            )

            return

        return await handle_v2(
            session,
            update
        )
    # ADMINISTRADOR

    result = None

    if cb:
        action = cb.get("data", "")

        if (
            action == "a:2"
            or action.startswith("u:")
        ):
            try:
                await tg(
                    session,
                    "answerCallbackQuery",
                    callback_query_id=cb["id"]
                )

            except RuntimeError:
                pass

            result = await users_action(
                session,
                user,
                action
            )

        else:
            return await handle_v2(
                session,
                update
            )

    else:
        text = msg.get("text", "").strip()

        if text and not text.startswith("/"):
            result = await users_text(
                session,
                user,
                text
            )

    if result is None:
        return await handle_v2(
            session,
            update
        )

    text, buttons = result

    data = {
        "chat_id": uid,
        "text": text,
        "reply_markup": keyboard(buttons)
    }

    if cb:
        data["message_id"] = msg["message_id"]

    await tg(
        session,
        "editMessageText" if cb else "sendMessage",
        **data
    )
    # DRAKI STORE V4 - MONEDAS

from admin_currencies import (
    currencies_action,
    currencies_text,
    customer_currency,
    select_currency,
    get_rates,
    money
)

screen_v3 = screen

users_text_v3 = users_text


async def users_text(session, user, text):
    result = await currencies_text(
        session,
        user,
        text
    )

    if result is not None:
        return result

    return await users_text_v3(
        session,
        user,
        text
    )


async def screen(session, user, action):
    uid = user["id"]

    # ADMINISTRACIÓN DE MONEDAS

    if action == "a:4" or action.startswith("c:"):
        if uid != ADMIN:
            return await screen_v3(
                session,
                user,
                "home"
            )

        return await currencies_action(
            session,
            user,
            action
        )

    # CONSERVAR SELECCIÓN DE IDIOMA

    if action in ["start", "lang"]:
        return await screen_v3(
            session,
            user,
            action
        )

    if action.startswith("set:"):
        await screen_v3(
            session,
            user,
            action
        )

        action = "home"

    # CARGAR PERFIL PARA MONEDAS

    needs_currency = (
        action in [
            "home",
            "wallet",
            "profile",
            "currency"
        ]
        or action.startswith("fx:")
        or action.startswith("item:")
    )

    if not needs_currency:
        return await screen_v3(
            session,
            user,
            action
        )

    profiles = await db(
        session,
        "profiles",
        telegram_id=f"eq.{uid}",
        limit="1"
    )

    if not profiles:
        return PROMPT, LANG_BUTTONS

    profile = profiles[0]

    # MENÚ DE MONEDAS

    if action == "currency":
        return await customer_currency(
            session,
            profile
        )

    if action.startswith("fx:page:"):
        raw_page = action.split(":")[2]

        page = (
            int(raw_page)
            if raw_page.isdecimal()
            else 0
        )

        return await customer_currency(
            session,
            profile,
            page
        )

    if action.startswith("fx:set:"):
        code = action.split(":")[2]

        return await select_currency(
            session,
            profile,
            code
        )

    # CONVERSIONES

    rates = await get_rates(session)

    target = profile.get(
        "display_currency",
        "USD"
    )

    if not rates.get(target, {}).get("active"):
        target = "USD"

    source = profile["currency"]

    balance = money(
        profile["balance"],
        source,
        target,
        rates
    )

    if uid == ADMIN and action in ("home", "wallet"):
        try:
            _, data = await admin_web.read(session)
            amount = admin_web.funds(data, target, rates)
            balance = f"Saldo: {amount} {target}"
        except (RuntimeError, ValueError):
            balance = "Saldo no disponible"

    total = money(
        profile["total_recharged"],
        source,
        target,
        rates
    )

    lang = profile.get("language", "es")

    if lang not in TEXT:
        lang = "es"

    t = TEXT[lang].split("|")

    home_button = [
        ("🏠 " + t[13], "home")
    ]

    if action in ("home", "wallet", "profile"):

        info = await demo(
            session,
            uid,
            "balance"
        )

        balance = money(
            info["balance"],
            "USD",
            target,
            rates
        )

        total = money(
            info["total"],
            "USD",
            target,
            rates
        )
    # MENÚ PRINCIPAL

    if action == "home":
        buttons = [
            (
                ICONS[i] + " " + t[i],
                key
            )
            for i, key in enumerate(MENU)
        ]

        if uid == ADMIN:
            buttons.append(
                ("⚙️ Admin", "admin")
            )

        return (
            "🐉 DRAKI STORE\n\n"
            "━━━━━━━━━━━━━━━━\n"
            f"💰 {balance}\n"
            "━━━━━━━━━━━━━━━━",
            buttons
        )

    # CARTERA

    if action == "wallet":

        buttons = [
            ("💱 " + t[7], "currency")
        ]

        if uid == ADMIN:

            buttons.append(
                (
                    "➕ Solicitar saldo",
                    "lab:view"
                )
            )

        buttons.append(
            ("🏠 " + t[13], "home")
        )

        return (
            f"💰 {t[1]}\n\n"
            f"💵 {balance}\n"
            f"💱 {t[7]}: {target}",
            buttons
        )
    # PERFIL

    if action == "profile":
        name = (
            "@" + profile["username"]
            if profile.get("username")
            else t[20]
        )

        return (
            f"👤 {name}\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"🆔 ID: {uid}\n"
            f"💰 {balance}\n"
            f"💱 {t[7]}: {target}\n"
            f"📅 {t[16]}: "
            f"{date(profile['created_at'])}\n"
            f"📊 {t[17]}: {total}",
            home_button
        )

    # FICHA DE PRODUCTO

    if (
        action.startswith("item:")
        and action[5:].isdigit()
    ):
        items = await db(
            session,
            "products",
            id="eq." + action[5:],
            active="eq.true",
            select=(
                "category_id,name_es,name_en,name_pt,"
                "description_es,description_en,"
                "description_pt,price,currency,"
                "delivery_type,stock"
            )
        )

        if not items:
            return t[15], home_button

        product = items[0]

        categories = await db(
            session,
            "categories",
            id=f"eq.{product['category_id']}",
            active="eq.true",
            select="id"
        )

        if not categories:
            return t[15], home_button

        name = (
            product.get("name_" + lang)
            or product["name_es"]
        )

        description = (
            product.get("description_" + lang)
            or product.get("description_es")
            or t[25]
        )

        price = money(
            product["price"],
            product["currency"],
            target,
            rates
        )

        delivery = (
            t[18]
            if product["delivery_type"] == "manual"
            else t[19]
        )

        try:
            _, datos = await admin_web.combined(session)

            stock = admin_web.available(
                datos,
                action[5:],
                product
            )

        except (
            RuntimeError,
            TypeError,
            ValueError,
            KeyError,
            AttributeError
        ):
            stock = None

        etiqueta, elegir, error, agotado = {
            "es": (
                "Disponibles",
                "Elige una variante",
                "No disponible",
                "Agotado"
            ),
            "en": (
                "Available",
                "Choose a variant",
                "Unavailable",
                "Sold out"
            ),
            "pt": (
                "Disponíveis",
                "Escolha uma variante",
                "Indisponível",
                "Esgotado"
            )
        }[lang]

        visible_stock = (
            error if stock is None else stock
        )

        if stock == 0:
            visible_stock = "0 · " + agotado

        botones = await opciones_ficha(
            session,
            product["category_id"],
            action[5:],
            lang
        )

        if len(botones) == 1:
            return t[15], botones

        name = nombre_local(product, lang)

        pie = "\n\n" + elegir if len(botones) > 2 else ""

        return (
            f"🛍️ {name[:100]}\n"
            "━━━━━━━━━━━━━━━━\n\n"
            f"📝 {description[:1500]}\n\n"
            f"💵 {price}\n"
            f"📦 {etiqueta}: {visible_stock}\n"
            f"🚚 {delivery}{pie}",
            botones
        )
    return await screen_v3(
        session,
        user,
        action
    )
    # DRAKI STORE V5 - CARTERA

from admin_wallet import (
    wallet_action,
    wallet_text,
    customer_movements
)

import admin_users

screen_v4 = screen
users_action_v4 = users_action
users_text_v4 = users_text
user_details_v4 = admin_users.user_details


# AGREGAR CARTERA A LOS PERFILES

async def user_details_v5(session, uid):
    text, buttons = await user_details_v4(
        session,
        uid
    )

    if "🐉" in text:

        b = await demo(
            session,
            int(uid),
            "balance"
        )

        text = (
            f"🧪 Saldo: {b['balance']} USD\n"
            "Datos del sistema anterior\n\n"
            + text
        )

        buttons = [
            ("💰 Cartera", f"u:w:pick:view:{uid}"),
            ("📊 Movimientos", f"u:w:userlogs:{uid}:0")
        ] + buttons

    return text, buttons


admin_users.user_details = user_details_v5


# BOTONES ADMINISTRATIVOS

async def users_action(session, user, action):
    if action.startswith("u:w:"):
        return await wallet_action(
            session,
            user,
            action
        )

    return await users_action_v4(
        session,
        user,
        action
    )


# TEXTOS ADMINISTRATIVOS

async def users_text(session, user, text):
    result = await wallet_text(
        session,
        user,
        text
    )

    if result is not None:
        return result

    return await users_text_v4(
        session,
        user,
        text
    )


# PANTALLAS DE CARTERA

async def screen(session, user, action):
    uid = user["id"]

    if action == "a:1":
        if uid != ADMIN:
            return await screen_v4(
                session,
                user,
                "home"
            )

        return await wallet_action(
            session,
            user,
            action
        )

    if action.startswith("mov:"):
        profiles = await db(
            session,
            "profiles",
            telegram_id=f"eq.{uid}",
            limit="1"
        )

        if not profiles:
            return PROMPT, LANG_BUTTONS

        try:
            page = int(action.split(":")[1])
            page = max(0, page)
        except (ValueError, IndexError):
            page = 0

        return await customer_movements(
            session,
            profiles[0],
            page
        )

    if action in ["wallet", "history"]:
        profiles = await db(
            session,
            "profiles",
            telegram_id=f"eq.{uid}",
            limit="1"
        )

        if not profiles:
            return PROMPT, LANG_BUTTONS

        profile = profiles[0]

        labels = {
            "es": "📜 Movimientos",
            "en": "📜 Transactions",
            "pt": "📜 Movimentações"
        }

        label = labels.get(
            profile.get("language"),
            labels["es"]
        )

        text, buttons = await screen_v4(
            session,
            user,
            action
        )

        buttons = [
            (label, "mov:0")
        ] + buttons

        return text, buttons

    return await screen_v4(
        session,
        user,
        action
    )
    # DRAKI STORE V6 - PEDIDOS

from admin_orders import (
    orders_action,
    orders_text
)

screen_v5 = screen
users_action_v5 = users_action
users_text_v5 = users_text
admin_action_v5 = admin_action


async def users_action(session, user, action):
    if action.startswith("u:o:"):
        return await orders_action(
            session,
            user,
            action
        )

    return await users_action_v5(
        session,
        user,
        action
    )


async def users_text(session, user, text):
    result = await orders_text(
        session,
        user,
        text
    )

    if result is not None:
        return result

    return await users_text_v5(
        session,
        user,
        text
    )


async def admin_action(session, user, action):
    if (
        user["id"] == ADMIN
        and action == "p:orders"
    ):
        return await orders_action(
            session,
            user,
            "u:o:menu"
        )

    return await admin_action_v5(
        session,
        user,
        action
    )


async def screen(session, user, action):
    text, buttons = await screen_v5(
        session,
        user,
        action
    )

    if (
        user["id"] == ADMIN
        and action.startswith("item:")
        and action[5:].isdigit()
        and "🚚" in text
    ):
        product_id = action[5:]

        buttons = [
            (
                "🛒 compra",
                f"lab:item:{product_id}"
            ),
            (
                "📦 Pedidos",
                "lab:history"
            )
        ] + buttons

    return text, buttons

# DRAKI STORE V7 - CONFIGURACIÓN

import admin_settings as cfg

keyboard = cfg.keyboard

screen_v6 = screen
users_text_v6 = users_text


# MENSAJES DE CONFIGURACIÓN

async def users_text(session, user, text):

    result = await cfg.edit(
        session,
        user,
        text
    )

    if result is not None:
        return result

    return await users_text_v6(
        session,
        user,
        text
    )


# PANTALLAS DE LA TIENDA

async def screen(session, user, action):

    owner = user["id"] == ADMIN

    if action in ["start", "lang"]:
        return await screen_v6(
            session,
            user,
            action
        )

    result = None


    # SELECCIÓN DE IDIOMA

    if (
        action.startswith("set:")
        and action[4:] in cfg.LANGS
    ):

        result = await screen_v6(
            session,
            user,
            action
        )

        action = "home"


    # OBTENER CONFIGURACIÓN

    c = await cfg.config(session)


    # PANEL ADMINISTRATIVO

    if owner and action in [
        "a:6",
        "a:9",
        "s:menu"
    ]:
        return cfg.menu(c)


    # VERIFICAR MANTENIMIENTO

    closed = (
        c["maintenance"]
        and not owner
    )

    special = (
        action in [
            "about",
            "hours",
            "terms",
            "support",
            "home",
            "a:5"
        ]
        or action.startswith("s:")
    )

    if action.startswith("lab:"):
        return await admin_web.screen(session, user, action)

    if owner and not closed and action.startswith("demo:"):

        methods = c.get("demo_methods") or []

        options = sorted(
            enumerate(methods),
            key=lambda x: x[1]["pos"]
        )

        active = {
            str(i): m
            for i, m in options
            if m.get("on")
        }

        notice = "no enviar comprobantes falsos."
        note = c.get("demo_note") or ""

        back = [
            ("⬅️ Mi saldo", "wallet")
        ]

        key = action[5:]

        if key not in active:

            buttons = [
                (m["name"], "demo:"+i)
                for i, m in active.items()
            ]

            title = (
                "Elige un método"
                if buttons
                else "Sin métodos activos"
            )

            return (
                f"💰 {title}\n\n"
                f"{notice}\n"
                f"{note}",
                buttons + back
            )

        m = active[key]

        msg = (
            f"{m['name']}\n\n"
            f"{notice}\n"
            f"{note}\n\n"
            f"Referencia: DEMO-{m['ref']}\n\n"
            f"{m['info']}"
        )

        if m.get("logo"):

            try:

                await tg(
                    session,
                    "sendPhoto",
                    chat_id=user["id"],
                    photo=m["logo"]
                )

            except RuntimeError:

                msg += "\n\nLogo no disponible."

        return (
            msg,
            [
                ("⬅️ Métodos", "demo:list")
            ] + back
        )

    if not closed and not special:
        return await screen_v6(
            session,
            user,
            action
        )


    # OBTENER IDIOMA DEL USUARIO

    rows = await db(
        session,
        "profiles",
        telegram_id=f"eq.{user['id']}",
        limit="1"
    )

    if not rows:
        return PROMPT, LANG_BUTTONS

    lang = rows[0]["language"]

    if lang not in cfg.LANGS:
        lang = "es"


    # MANTENIMIENTO PARA CLIENTES

    if closed and action != "support":
        return cfg.public(
            c,
            user,
            lang,
            "closed"
        )


    # SOPORTE ADMINISTRATIVO

    if (
        action == "a:5"
        or action.startswith("s:")
    ):
        return await cfg.admin(
            session,
            user,
            c,
            action,
            lang
        )


    # SOBRE NOSOTROS Y SOPORTE

    if action != "home":
        return cfg.public(
            c,
            user,
            lang,
            action
        )


    # MENÚ PRINCIPAL PERSONALIZADO

    text, buttons = (
        result
        or await screen_v6(
            session,
            user,
            "home"
        )
    )

    welcome = (
        c.get("welcome_" + lang)
        or c.get("welcome_es")
        or ""
    )

    body = text.partition("\n")[2]

    return (
        "🐉 "
        + c["store_name"]
        + "\n\n"
        + welcome
        + "\n"
        + body,
        buttons
    )

# DRAKI STORE V8 - GESTIÓN DE APIS

import admin_apis as integrations

screen_v7 = screen
get_rates_v7 = get_rates
currencies_action_v7 = currencies_action


# TASAS AUTOMÁTICAS OPCIONALES

async def get_rates(session):
    return await integrations.display_rates(
        session,
        get_rates_v7
    )


# ACTUALIZAR INDICADOR DE MONEDAS

async def currencies_action(
    session,
    user,
    action
):
    text, buttons = await currencies_action_v7(
        session,
        user,
        action
    )

    if (
        user["id"] == ADMIN
        and action in ["a:4", "c:menu"]
    ):

        settings = await integrations.read(
            session,
            "fx"
        )

        if settings["enabled"]:

            text = text.replace(
                "⚙️ Conversión: Manual",
                "⚙️ Conversión: Automática con respaldo manual"
            )

            text = text.replace(
                "🔴 Frankfurter: Desactivada",
                "🟢 Frankfurter: Habilitada"
            )

    return text, buttons


# PANEL DE INTEGRACIONES

async def screen(session, user, action):

    if (
        action == "a:8"
        or action.startswith("api:")
    ):

        if user["id"] != ADMIN:
            return await screen_v7(
                session,
                user,
                "home"
            )

        return await integrations.panel(
            session,
            user,
            action
        )

    return await screen_v7(
        session,
        user,
        action
    )

# DRAKI STORE V9 - PANEL WEB

import admin_v10 as admin_web

admin_web.send = tg
admin_web.rates_fn = get_rates
admin_web.install(
    app,
    SESSION
)

handle_v8 = handle


async def handle(session, update):

    message = update.get(
        "message",
        {}
    )

    user = message.get(
        "from",
        {}
    )

    chat = message.get(
        "chat",
        {}
    )

    text = message.get(
        "text",
        ""
    ).strip()

         # COMANDO PRIVADO DEL ADMINISTRADOR
    from time import monotonic
    import re

    cb = update.get("callback_query") or {}
    origen = cb.get("message") or message

    emisor = (
        cb or message
    ).get("from", {}).get("id")

    canal = origen.get("chat", {})

    if (
        not emisor
        or canal.get("type") != "private"
        or canal.get("id") != emisor
    ):
        return

    if (
        cb
        and not cb.get("data", "").startswith("lab:ok:")
        and cb.get("from", {}).get("id") == ADMIN
    ):
        admin_web.draft.clear()

    if (
        user.get("id") == ADMIN
        and chat.get("id") == ADMIN
        and chat.get("type") == "private"
    ):

        b = admin_web.draft

        if text.startswith("/"):
            b.clear()

        elif b and b.get("step") in (
            "amount",
            "proof",
            "qty",
            "answer"
        ):

            if admin_web.v.clock() >= b["until"]:

                b.clear()

                result, buttons = (
                    "Tiempo agotado.",
                    [("Inicio", "home")]
                )

            else:

                result, buttons = await admin_web.screen(
                    session,
                    user,
                    message
                )

            await tg(
                session,
                "sendMessage",
                chat_id=ADMIN,
                text=result,
                reply_markup=keyboard(buttons)
            )

            return

    if cb.get("from", {}).get("id") == ADMIN:
        admin_web.amount_until = 0

    if (
        user.get("id") == ADMIN
        and chat.get("id") == ADMIN
        and chat.get("type") == "private"
        and text
    ):

        waiting = monotonic() < getattr(
            admin_web,
            "amount_until",
            0
        )

        admin_web.amount_until = 0

        if text.split()[0] == "/saldo":
            raw = text[6:].strip()

        elif waiting and re.fullmatch(
            r"[0-9]+([.,][0-9]+)?",
            text
        ):
            raw = text

        else:
            raw = None

        if raw is not None:

            result, buttons = await admin_web.screen(
                session,
                user,
                "lab:set:" + raw
            )

            await tg(
                session,
                "sendMessage",
                chat_id=ADMIN,
                text=result,
                reply_markup=keyboard(buttons)
            )

            return

    if (
        text == "/panel"
        and user.get("id") == ADMIN
        and chat.get("id") == ADMIN
        and chat.get("type") == "private"
    ):

        await admin_web.issue(
            session,
            tg
        )

        return

    return await handle_v8(
        session,
        update
    )

# DRAKI STORE - MAQUETA VISUAL

from decimal import Decimal as D
from time import monotonic as reloj
import re

pantalla_base = screen
entrada_base = handle
ensayos = {}


async def screen(session, user, action):
    if user["id"] != ADMIN and (
        action == "admin"
        or action.startswith((
            "a:", "s:", "lab:", "api:", "demo:",
            "p:", "u:", "c:"
        ))
    ):
        filas = await db(
            session,
            "profiles",
            telegram_id=f"eq.{user['id']}",
            select="language",
            limit="1"
        )

        lang = filas[0].get("language") if filas else "es"

        msg = {
            "es": "Acceso privado",
            "en": "Private access",
            "pt": "Acesso privado"
        }

        lang = lang if lang in msg else "es"

        return (
            "🔒 " + msg[lang],
            [("🏠 " + TEXT[lang].split("|")[13], "home")]
        )

    try:
        texto, botones = await pantalla_base(
            session, user, action
        )

    except RuntimeError:
        if not action.startswith(
            ("item:", "list:")
        ) and action != "shop":
            raise

        print(
            "Draki Store · Error de catálogo",
            flush=True
        )

        try:
            filas = await db(
                session,
                "profiles",
                telegram_id=f"eq.{user['id']}",
                select="language",
                limit="1"
            )

            lang = (
                filas[0].get("language")
                if filas else "es"
            )

        except RuntimeError:
            lang = "es"

        if lang not in LANG:
            lang = "es"

        msg, retry = {
            "es": (
                "No se pudo cargar la pantalla.",
                "Reintentar"
            ),
            "en": (
                "Could not load this screen.",
                "Try again"
            ),
            "pt": (
                "Não foi possível carregar a tela.",
                "Tentar novamente"
            )
        }[lang]

        return msg, [
            ("🔄 " + retry, action),
            ("🏠 " + TEXT[lang].split("|")[13], "home")
        ]

    if action == "wallet" and any(
        k == "currency" for _, k in botones
    ):
        botones = botones + [
            ("Solicitar Saldo", "vista:inicio")
        ]

    return texto, botones

    cb = update.get("callback_query") or {}

    m = (
        cb.get("message")
        or update.get("message")
        or {}
    )

    uid = (cb or m).get("from", {}).get("id")
    chat = m.get("chat", {})

    if (
        not uid
        or chat.get("type") != "private"
        or chat.get("id") != uid
    ):
        return await entrada_base(session, update)

    raw = "" if cb else m.get("text", "").strip()
    boton = cb.get("data", "")

    if cb or raw.startswith("/"):
        ensayos.pop(uid, None)

    if not (
        boton.startswith("vista:")
        or raw == "/simular"
        or uid in ensayos
    ):
        return await entrada_base(session, update)

    if cb:
        await tg(
            session,
            "answerCallbackQuery",
            callback_query_id=cb["id"]
        )

    for k, datos in list(ensayos.items()):
        if k != uid and datos[0] <= reloj():
            ensayos.pop(k, None)

    aviso = (
        "No enviar comprobantes falsos.\n\n"
    )

    opciones = [
        ("🔄 Volver a empezar", "vista:inicio"),
        ("❌ Salir", "vista:fin")
    ]

    bancos = {
        "vista:a": "🏦 Transferencia MXN",
        "vista:b": "🏦 Binance"
    }

    ejemplos = {
        "vista:a": (
            "👤 Titular: Suarez A\n"
            "🔢 Cuenta UID: 1218754647\n"
            "📝 Referencia: AM"
        ),
        "vista:b": (
            "👤 Titular: Suarez\n"
            "🔢 Cuenta: 646180401630780123\n"
            "📝 Referencia: AM"
        )
    }

    if raw == "/recargar" or boton == "vista:inicio":

        texto = (
            "🐉 DRAKI STORE\n\n"
            "Elige.\n"
            "No hay cuentas ni pagos."
        )

        opciones = [
            (v, k)
            for k, v in bancos.items()
        ] + [
            ("❌ Salir", "vista:fin")
        ]

    elif boton in bancos:

        filas = await db(
            session,
            "profiles",
            telegram_id=f"eq.{uid}",
            select="display_currency",
            limit="1"
        )

        tasas = await get_rates(session)

        moneda = (
            filas[0].get("display_currency")
            if filas else None
        )

        if not tasas.get(moneda, {}).get("active"):
            moneda = "USD"

        if not all(
            tasas.get(c, {}).get("manual_rate")
            for c in ("MXN", moneda)
        ):

            texto = "Falta una tasa de conversión."

        else:

            minimo = money(
                50,
                "MXN",
                moneda,
                tasas
            )

            dec = int(tasas[moneda]["decimals"])

            ensayos[uid] = (
                reloj() + 180,
                moneda,
                minimo,
                dec,
                bancos[boton]
            )
            texto = (
                f"{bancos[boton]}\n"
                "━━━━━━━━━━━━━━━━\n\n"
                f"{ejemplos[boton]}\n"
                f"💱 Moneda: {moneda}\n\n"
                "━━━━━━━━━━━━━━━━\n\n"
                "💰 ¿Cuánto deseas recargar?\n\n"
                f"📥 Mínimo: {minimo}\n"
                "✏️ Escribe únicamente el importe.\n\n"
                "⏳ Tienes 3 minutos.\n"
                "⚠️ No enviar comprobantes falsos."
            )


    elif boton == "vista:fin":

        texto = (
            "Tiempo acabado.\n"
            "Tu saldo sigue igual."
        )

        opciones = [
            ("💰 Mi saldo", "wallet")
        ]
       
    elif uid in ensayos:

        fin, moneda, minimo, dec, banco = ensayos[uid]

        valor = raw.replace(",", ".")

        if reloj() >= fin:

            ensayos.pop(uid)

            texto = (
                "⏳ Tiempo agotado.\n"
                "Vuelve a empezar."
            )

        elif (
            not re.fullmatch(
                r"[0-9]{1,12}(\.[0-9]+)?",
                valor
            )
            or len(valor.partition(".")[2]) > dec
            or D(valor) <= 0
            or D(valor) < D(minimo.split()[0])
        ):

            texto = (
                f"❌ Escribe un número desde {minimo}.\n"
                f"Máximo {dec} decimales."
            )

        else:

            ensayos.pop(uid)

            texto = (
                f"🏦 {banco}\n"
                f"💰 Importe: "
                f"{D(valor):.{dec}f} {moneda}\n\n"
                "📄 Comprobante · DEMO-000\n\n"
                "Así se verían los dos resultados:\n\n"
                f"✅ Aprobada · +{D(valor):.{dec}f} "
                f"{moneda} \n\n"
                "❌ Rechazada · ilegible. "
                "Sin cambios.\n\n"
                "No se creó ninguna solicitud."
            )

    else:

        texto = "Vuelve a iniciar."

    await tg(
        session,
        "sendMessage",
        chat_id=uid,
        text=aviso + texto,
        reply_markup=keyboard(opciones)
    )


# VARIANTES DEL CATÁLOGO
def separar(nombre):
    base, _, opcion = (nombre or "").partition(" | ")
    return base.strip(), opcion.strip()

def nombre_local(row, lang):
    base, opcion = separar(row.get("name_es"))

    titulo, local = separar(
        row.get("name_" + lang)
    )

    if not opcion:
        return row.get("name_" + lang) or base

    if not local:
        titulo, local = base, opcion

    import re

    meses = re.fullmatch(
        r"([0-9]+)\s+(mes|meses|mês|month|months)",
        local,
        re.I
    )

    if meses:
        n = meses[1]

        palabras = {
            "es": ("mes", "meses"),
            "en": ("month", "months"),
            "pt": ("mês", "meses")
        }

        local = n + " " + palabras[lang][n != "1"]

    return (titulo or base) + " | " + local


async def familias(s, cat, lang):
    grupos = {}
    ultimo = 0

    while True:
        lote = await db(
            s, "products",
            category_id=f"eq.{cat}",
            active="eq.true",
            id=f"gt.{ultimo}",
            select="id,name_es,name_en,name_pt",
            order="id.asc",
            limit="100"
        )

        if not lote:
            break

        for r in lote:
            pid = str(r["id"])
            base, variante = separar(r["name_es"])
            nombre, opcion = separar(nombre_local(r, lang))

            clave = (
                ("grupo", base.casefold())
                if variante else ("id", pid)
            )

            titulo = (
                nombre
                if nombre and (opcion or not variante)
                else base
            )

            grupo = grupos.setdefault(
                clave, [titulo, []]
            )

            grupo[1].append(
                (opcion or variante or titulo, pid)
            )

        ultimo = int(lote[-1]["id"])

        if len(lote) < 100:
            break

    return list(grupos.values())


async def lista_familias(s, cat, page, lang):
    t = TEXT[lang].split("|")

    activa = await db(
        s, "categories",
        id=f"eq.{cat}",
        active="eq.true",
        select="id"
    )

    grupos = await familias(
        s, cat, lang
    ) if activa else []

    page = min(page, max(0, (len(grupos)-1)//8))
    botones = []

    for titulo, opciones in grupos[page*8:page*8+8]:
        extra = (
            f" ({len(opciones)})"
            if len(opciones) > 1 else ""
        )

        botones.append(
            (titulo[:48]+extra, "item:"+opciones[0][1])
        )

    if page:
        botones.append(
            ("◀️ "+t[26], f"list:{cat}:{page-1}")
        )

    if len(grupos) > (page+1)*8:
        botones.append(
            (t[27]+" ▶️", f"list:{cat}:{page+1}")
        )

    botones += [
        ("📚 "+t[21], "shop"),
        ("🏠 "+t[13], "home")
    ]

    return t[0] if grupos else t[15], botones


async def opciones_ficha(s, cat, pid, lang):
    t = TEXT[lang].split("|")
    grupos = await familias(s, cat, lang)

    for i, (_, opciones) in enumerate(grupos):
        ids = [k for _, k in opciones]

        if pid not in ids:
            continue

        j = ids.index(pid)
        botones = []

        if len(ids) > 1:
            inicio = (j//8)*8

            for etiqueta, k in opciones[inicio:inicio+8]:
                marca = "✅ " if k == pid else ""

                botones.append(
                    (marca+etiqueta[:48], "item:"+k)
                )

            if inicio:
                botones.append(
                    ("◀️ "+t[26], "item:"+ids[inicio-1])
                )

            if inicio+8 < len(ids):
                botones.append(
                    (t[27]+" ▶️", "item:"+ids[inicio+8])
                )

        return botones + [
            ("⬅️ "+t[26], f"list:{cat}:{i//8}"),
            ("🏠 "+t[13], "home")
        ]

    return [("📚 "+t[21], "shop")]


# =====================================
# DRAKI STORE - SISTEMA DE PRUEBAS
# =====================================

from admin_products import api as demo_api


async def demo(s, uid, op, **data):

    if op in ("yes", "no", "queue") and uid != ADMIN:
        return {"error": "Solo administrador."}

    return await demo_api(
        s,
        "rpc/demo_bot",
        "POST",
        {
            "u": uid,
            "op": op,
            "a": data
        }
    )


old_screen = screen
old_handle = handle


async def screen(s, user, action):

    text, buttons = await old_screen(
        s,
        user,
        action
    )

    # MI SALDO

    if action == "wallet" and any(
        k == "currency" for _, k in buttons
    ):

        buttons = [
            ("➕ Solicitar saldo", "pr:help"),
            ("📦 Pedidos", "pr:list"),
            ("💱 Moneda", "currency"),
            ("🏠 Inicio", "home")
        ]

    # PRODUCTOS

    if action.startswith("item:") and "🚚" in text:

        buttons = [
            (t, k)
            for t, k in buttons
            if not k.startswith("lab:")
        ]

        buttons.insert(
            0,
            (
                "🛒 Comprar ",
                "pr:quote:" + action[5:]
            )
        )

    # ADMINISTRADOR

    if action == "home":

        buttons = buttons + [
            ("🔒 Privacidad", "priv:show")
        ]
    
    if action in ("home", "admin") and user["id"] == ADMIN:

        buttons = [
            ("🧪 Pendientes", "pr:queue"),
            ("🏦 Métodos", "pr:methods")
        ] + buttons

    return text, [
        (
            "📦 Pedidos"
            if k == "history" else t,
            k
        )
        for t, k in buttons
    ]


async def handle(s, update):

    w = admin_web

    cb = update.get("callback_query") or {}

    m = (
        cb.get("message")
        or update.get("message")
        or {}
    )

    user = (cb or m).get("from", {})

    uid = user.get("id")

    chat = m.get("chat", {})

    if (
        not uid
        or chat.get("type") != "private"
        or chat.get("id") != uid
    ):
        return

    raw = (
        ""
        if cb
        else m.get("text", "").strip()
    )

    cmd, _, arg = raw.partition(" ")

    key = cb.get("data", "")

    if cmd == "priv:yes":
        cmd = "/borrar"

    if key in (
        "priv:show",
        "priv:ask",
        "priv:yes"
    ):

        await tg(
            s,
            "answerCallbackQuery",
            callback_query_id=cb["id"]
        )

        cmd = {
            "priv:show": "/privacy",
            "priv:ask": "/borrar",
            "priv:yes": "priv:yes"
        }[key]

    if cmd in (
        "/privacy",
        "/privacidad",
        "/borrar",
        "priv:yes",
        "/borrados",
        "/envios",
        "/reintentar",
        "/recibido",
        "/habilitar"
    ):

        w.flows.pop(uid, None)

        try:

            return await w.ayuda(
                s,
                uid,
                cmd,
                arg
            )

        except ValueError as err:

            return await w.notify(
                s,
                uid,
                str(err)
            )

        except RuntimeError:

            return await w.notify(
                s,
                uid,
                "No pude verificar el resultado. "
                "Revisá antes de repetir."
            )
    
    f = w.flows.get(uid, {})
    
    if (
        not key
        and not cmd.startswith("/")
        and f.get("step") == "confirm"
    ):

        return await w.notify(
            s,
            uid,
            "Confirmá con el botón de compra."
        )

    if key or cmd.startswith("/"):

        if not key.startswith("lab:ok:"):
            w.flows.pop(uid, None)

        # MÉTODOS DE RECARGA

    if (
        key == "pr:methods"
        or cmd in (
            "/metodos",
            "/aviso",
            "/banco",
            "/pausar",
            "/activar",
            "/eliminar"
        )
    ):

        if cb:

            await tg(
                s,
                "answerCallbackQuery",
                callback_query_id=cb["id"]
            )

        if uid != ADMIN:

            return await w.notify(
                s,
                uid,
                "Solo administrador."
            )

        try:

            return await w.bank_admin(
                s,
                cmd,
                arg
            )

        except ValueError as err:

            return await w.notify(
                s,
                uid,
                str(err)
            )

        except RuntimeError:

            return await w.notify(
                s,
                uid,
                "Revisá /metodos antes de repetir el cambio."
            )
    # HISTORIAL ADMINISTRATIVO

    if key.startswith("u:history:") and uid == ADMIN:

        bits = key.split(":")

        if (
            len(bits) == 5
            and bits[2] in ("topups", "orders")
        ):

            key = (
                "ap:find:"
                + bits[3]
                + ":"
                + bits[2]
                + ":"
                + bits[4]
            )

    # NAVEGACIÓN

    if (
        key in ("history", "pr:list")
        or key.startswith("mov:")
        or cmd == "/pedidos"
    ):

        key = "lab:history"

    elif key in ("pr:help", "vista:inicio"):

        key = "lab:view"

    elif key.startswith("pr:quote:"):

        key = "lab:item:" + key[9:]

    elif cmd == "/recargar":

        key = (
            "lab:set:" + arg
            if arg
            else "lab:view"
        )

    elif cmd == "/saldo":

        key = "wallet"

    elif (
        cmd == "/pendientes"
        or key in (
            "a:3",
            "pr:queue",
            "p:orders"
        )
    ):

        key = "ap:0"

    elif (
        not key
        and not cmd.startswith("/")
        and f
    ):

        key = "input"

    elif not key.startswith(
        ("ap:", "lab:", "pr:")
    ):

        return await old_handle(
            s,
            update
        )

    if cb:

        await tg(
            s,
            "answerCallbackQuery",
            callback_query_id=cb["id"]
        )

    async def reply(text, keys=None):

        await w.notify(
            s,
            uid,
            text,
            keys
        )

    try:

        if key == "wallet":

            text, keys = await screen(
                s,
                user,
                "wallet"
            )

            return await reply(
                text,
                keys
            )

        # PANEL ADMINISTRATIVO

        if (
            key.startswith("ap:")
            or (
                key == "input"
                and "decision" in f
            )
        ):

            w.check(
                uid == ADMIN,
                "Solo administrador."
            )

            if key == "input":

                w.check(
                    w.v.clock() < f["until"],
                    "Tiempo agotado."
                )

                await w.resolve(
                    s,
                    f["id"],
                    f["decision"],
                    raw
                )

                w.flows.pop(uid, None)

                return

            parts = key.split(":")

            op = parts[1]

            # PEDIDOS DE UN USUARIO

            if op == "find":

                target, kind, page = parts[2:5]

                w.check(
                    target.isdigit()
                    and int(target) > 0
                    and page.isdigit(),
                    "Revisá el usuario."
                )

                rows = [
                    x for x in await w.records(
                        s,
                        int(target)
                    )
                    if ("product" in x)
                    == (kind == "orders")
                ]

                i = int(page)

                base = (
                    f"ap:find:{target}:{kind}:"
                )

                keys = []

                if i:

                    keys.append(
                        (
                            "⬅️ Anterior",
                            base + str(i-1)
                        )
                    )

                if i + 1 < len(rows):

                    keys.append(
                        (
                            "Siguiente ➡️",
                            base + str(i+1)
                        )
                    )

                return await reply(
                    w.detail(rows[i])
                    if i < len(rows)
                    else "Sin registros.",
                    keys + [
                        ("⚙️ Admin", "admin")
                    ]
                )

            # LISTA DE PENDIENTES

            if op.isdigit():

                rows = [
                    x for x in await w.records(s)
                    if x["status"] in (
                        "Pendiente",
                        "Por entregar"
                    )
                ]

                i = int(op)

                if not rows:

                    return await reply(
                        "✅ Sin pendientes."
                    )

                i = min(i, len(rows)-1)

                x = rows[i]

                k = x["id"]

                keys = []

                if x.get("fid"):

                    keys += [
                        (
                            "📎 Comprobante",
                            "ap:proof:" + k
                        ),
                        (
                            "✅ Aprobar",
                            "ap:yes:" + k
                        )
                    ]

                if "product" in x:

                    keys += [
                        (
                            "📦 Entregar",
                            "ap:deliver:" + k
                        ),
                        (
                            "❌ Cancelar",
                            "ap:refund:" + k
                        )
                    ]

                else:

                    keys += [
                        (
                            "❌ Rechazar",
                            "ap:no:" + k
                        )
                    ]

                if i:

                    keys.append(
                        (
                            "⬅️ Anterior",
                            f"ap:{i-1}"
                        )
                    )

                if i + 1 < len(rows):

                    keys.append(
                        (
                            "Siguiente ➡️",
                            f"ap:{i+1}"
                        )
                    )

                return await reply(
                    w.detail(x),
                    keys + [
                        ("🏠 Inicio", "home")
                    ]
                )

            k = parts[2]

            # VER COMPROBANTE

            if op == "proof":

                x = next(
                    (
                        z for z in await w.records(s)
                        if z["id"] == k
                    ),
                    {}
                )

                w.check(
                    x.get("fid"),
                    "Sin comprobante."
                )

                photo = x.get("photo")

                return await tg(
                    s,
                    "sendPhoto"
                    if photo
                    else "sendDocument",
                    chat_id=ADMIN,
                    **{
                        (
                            "photo"
                            if photo
                            else "document"
                        ): x["fid"]
                    }
                )

            # APROBAR SOLICITUD

            if op == "yes":

                return await w.resolve(
                    s,
                    k,
                    op
                )

            # ENTREGAR O RECHAZAR

            w.check(
                op in (
                    "deliver",
                    "no",
                    "refund"
                ),
                "Acción inválida."
            )

            w.flows[uid] = dict(
                decision=op,
                id=k,
                until=w.v.clock() + 300
            )

            return await reply(
                "📦 Escribí la entrega ficticia."
                if op == "deliver"
                else "📝 Escribí el motivo."
            )

        # OPERACIONES DEL CLIENTE

        if key == "input":

            action = m

        else:

            w.check(
                key.startswith(
                    (
                         "lab:item:",
                        "lab:history",
                        "lab:ok:",
                        "lab:bank:",
                        "lab:set:"
                    )
                )
                or key in (
                    "lab:view",
                    "lab:cancel"
                ),
                "Abrí el menú de nuevo."
            )

            action = key

        text, keys = await w.private(
            s,
            user,
            action,
            update["update_id"]
        )

        if (
            "Adjunta foto" in text
            or "Attach photo" in text
            or "Envie foto" in text
        ):

            pass

        await reply(
            text,
            keys
        )

    except ValueError as err:

        await reply(str(err))

    except (
        RuntimeError,
        KeyError,
        IndexError,
        ArithmeticError
    ):

        await reply(
            "Revisá el historial antes "
            "de repetir la operación."
        )
if __name__ == '__main__':
    web.run_app(
        app,
        host='0.0.0.0',
        port=int(os.getenv('PORT', '10000')),
        access_log=None
    )
