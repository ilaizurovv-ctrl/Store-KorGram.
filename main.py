import os
import time
import json
import hmac
from pathlib import Path

import requests

TOKEN = os.getenv("BOT_TOKEN") or input("Вставь токен бота (не отправляй его никому): ").strip()
ADMIN_ID = os.getenv("ADMIN_ID") or input("Твой Telegram ID (число, или 0): ").strip() or "0"
ADMIN_ACCOUNTS = {
    os.getenv("ADMIN_LOGIN_1", "KorGram_01"): os.getenv("ADMIN_PASSWORD_1", "KGstore#7319"),
    os.getenv("ADMIN_LOGIN_2", "KorGram_02"): os.getenv("ADMIN_PASSWORD_2", "Premium#8426"),
    os.getenv("ADMIN_LOGIN_3", "KorGram_03"): os.getenv("ADMIN_PASSWORD_3", "Stars#9164"),
}
for account_number in range(4, 101):
    extra_login = os.getenv(f"ADMIN_LOGIN_{account_number}")
    extra_password = os.getenv(f"ADMIN_PASSWORD_{account_number}")
    if extra_login and extra_password:
        ADMIN_ACCOUNTS[extra_login] = extra_password

ADMIN_ACCOUNTS_FILE = Path(__file__).with_name("admin_accounts.json")
try:
    file_accounts = json.loads(ADMIN_ACCOUNTS_FILE.read_text(encoding="utf-8"))
    if isinstance(file_accounts, dict):
        ADMIN_ACCOUNTS.update({
            str(login): str(password)
            for login, password in file_accounts.items()
            if login and password
        })
except (OSError, json.JSONDecodeError):
    pass

if not TOKEN:
    raise RuntimeError("Не указан токен бота.")

API = f"https://api.telegram.org/bot{TOKEN}/"
BANNER_FILE = Path(__file__).with_name("banner_file_id.txt")
PRODUCTS_FILE = Path(__file__).with_name("products.json")
CATALOG_BANNER_FILE = Path(__file__).with_name("catalog_banner_file_id.txt")
ADMIN_PANEL_BANNER_FILE = Path(__file__).with_name("admin_panel_banner_file_id.txt")
AUTH_FILE = Path(__file__).with_name("authorized_admins.json")

MENU = {"inline_keyboard": [[
    {"text": "🛍 Магазин", "callback_data": "shop"},
    {"text": "🔐 Админ панель", "callback_data": "admin"}
]]}

WELCOME = (
    "👋 Хай! Ты залетел в Store KorGram! ❤️\n\n"
    "Выбирай свой товар, а если есть доступ к админ-панели — переходи в неё. 😉"
)

awaiting_banner = set()
awaiting_catalog_banner = set()
awaiting_admin_panel_banner = set()
auth_state = {}
order_state = {}

def load_authorized_admins():
    try:
        data = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}

authorized_admins = load_authorized_admins()

def save_authorized_admin(user_id, login):
    authorized_admins[str(user_id)] = login
    AUTH_FILE.write_text(
        json.dumps(authorized_admins, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def api(method, **data):
    response = requests.post(API + method, data=data, timeout=50)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(payload)
    return payload["result"]

def is_admin(user_id):
    return (
        (ADMIN_ID != "0" and str(user_id) == ADMIN_ID)
        or str(user_id) in authorized_admins
    )

def load_products():
    if not PRODUCTS_FILE.exists():
        return []
    try:
        products = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
        return products if isinstance(products, list) else []
    except (json.JSONDecodeError, OSError):
        return []

def send_shop(chat_id):
    text = "🛍 Это каталог магазина, выбирай что душа желает ❤️"
    keyboard = {"inline_keyboard": [
        [{"text": "Number", "callback_data": "cat:Number"},
         {"text": "Premium", "callback_data": "cat:Premium"}],
        [{"text": "Stars", "callback_data": "cat:Stars"},
         {"text": "Admins", "callback_data": "cat:Admins"}]
    ]}
    markup = json.dumps(keyboard, ensure_ascii=False)
    if CATALOG_BANNER_FILE.exists():
        file_id = CATALOG_BANNER_FILE.read_text(encoding="utf-8").strip()
        if file_id:
            api("sendPhoto", chat_id=chat_id, photo=file_id,
                caption=text, reply_markup=markup)
            return
    api("sendMessage", chat_id=chat_id, text=text, reply_markup=markup)

def send_category(chat_id, category):
    products = [p for p in load_products()
                if p.get("active", True) and p.get("category", "Другое") == category]
    if not products:
        api("sendMessage", chat_id=chat_id, text="В этой категории пока нет товаров.")
        return
    keyboard = []
    for product in products:
        product_id = str(product.get("id", ""))
        name = str(product.get("name", "Товар"))
        price = str(product.get("price", "Уточняйте"))
        keyboard.append([{"text": f"{name} — {price}", "callback_data": "item:" + product_id}])
    keyboard.append([{"text": "⬅️ Категории", "callback_data": "shop"}])
    api("sendMessage", chat_id=chat_id, text=f"📂 {category}:",
        reply_markup=json.dumps({"inline_keyboard": keyboard}, ensure_ascii=False))

def send_product(chat_id, product_id):
    product = next((p for p in load_products()
                    if str(p.get("id")) == product_id and p.get("active", True)), None)
    if not product:
        api("sendMessage", chat_id=chat_id, text="Товар не найден или уже недоступен.")
        return
    name = str(product.get("name", "Товар"))
    description = str(product.get("description", "Описание пока не добавлено."))
    price = str(product.get("price", "Уточняйте"))
    category = str(product.get("category", "Другое"))
    message = f"🛍 {name}\n\n{description}\n\n💰 Цена: {price}\n📂 Категория: {category}"
    api("sendMessage", chat_id=chat_id, text=message,
        reply_markup=json.dumps({"inline_keyboard": [
            [{"text": "⬅️ Назад к категории", "callback_data": "cat:" + category}],
            [{"text": "🏠 В каталог", "callback_data": "shop"}]
        ]}, ensure_ascii=False))

def send_admin_panel(chat_id):
    caption = "Привет! Ты купил админ-панель. Выбери уровень, который купил 👇"
    keyboard = {"inline_keyboard": [[
        {"text": "Медиум", "callback_data": "adminlevel:medium"},
        {"text": "2Lvl", "callback_data": "adminlevel:2"},
        {"text": "3Lvl", "callback_data": "adminlevel:3"}
    ]]}
    markup = json.dumps(keyboard, ensure_ascii=False)
    if ADMIN_PANEL_BANNER_FILE.exists():
        file_id = ADMIN_PANEL_BANNER_FILE.read_text(encoding="utf-8").strip()
        if file_id:
            api("sendPhoto", chat_id=chat_id, photo=file_id, caption=caption, reply_markup=markup)
            return
    api("sendMessage", chat_id=chat_id, text=caption, reply_markup=markup)

def send_welcome(chat_id):
    markup = json.dumps(MENU, ensure_ascii=False)
    if BANNER_FILE.exists():
        file_id = BANNER_FILE.read_text(encoding="utf-8").strip()
        if file_id:
            api("sendPhoto", chat_id=chat_id, photo=file_id,
                caption=WELCOME, reply_markup=markup)
            return
    api("sendMessage", chat_id=chat_id, text=WELCOME, reply_markup=markup)

def main():
    print("Store KorGram запущен.")
    if ADMIN_ID == "0":
        print("ВНИМАНИЕ: ADMIN_ID=0, команда /banner будет недоступна, пока не задашь свой Telegram ID.")
    offset = 0
    while True:
        try:
            result = requests.get(API + "getUpdates",
                params={"offset": offset, "timeout": 30}, timeout=40).json()
            if not result.get("ok"):
                raise RuntimeError(result)
            for update in result.get("result", []):
                offset = update["update_id"] + 1
                if "message" not in update:
                    continue

                msg = update["message"]
                chat_id = msg["chat"]["id"]
                user_id = msg["from"]["id"]
                text = msg.get("text", "").strip()
                command = text.split()[0].split("@")[0].lower() if text else ""
                if user_id not in auth_state:
                    print(f"Получено сообщение от {user_id}: {text[:80]!r}")

                if user_id in auth_state:
                    auth = auth_state[user_id]
                    stage = auth["stage"]
                    if msg.get("message_id"):
                        try:
                            api("deleteMessage", chat_id=chat_id, message_id=msg["message_id"])
                        except Exception:
                            pass
                    if stage == "login":
                        matched_login = next((name for name in ADMIN_ACCOUNTS if hmac.compare_digest(text, name)), None)
                        if matched_login:
                            auth_state[user_id] = {"stage": "password", "login": matched_login}
                            api("sendMessage", chat_id=chat_id, text="🔑 Логин верный. Теперь введи пароль:")
                        else:
                            auth_state.pop(user_id, None)
                            api("sendMessage", chat_id=chat_id, text="❌ Неверный логин. Нажми «Админ панель», чтобы попробовать снова.")
                    elif stage == "password":
                        auth_state.pop(user_id, None)
                        selected_login = auth["login"]
                        if hmac.compare_digest(text, ADMIN_ACCOUNTS[selected_login]):
                            save_authorized_admin(user_id, selected_login)
                            send_admin_panel(chat_id)
                        else:
                            api("sendMessage", chat_id=chat_id, text="⛔ Неверные данные или у аккаунта нет прав администратора.")
                    continue

                if user_id in order_state:
                    order = order_state[user_id]
                    if command == "/cancel":
                        order_state.pop(user_id, None)
                        api("sendMessage", chat_id=chat_id, text="Заявка отменена.")
                        continue
                    value = text.strip()
                    if order == "number":
                        digits = "".join(ch for ch in value if ch.isdigit())
                        if not value.startswith("+888") or len(digits) < 10:
                            api("sendMessage", chat_id=chat_id, text="❌ Введи полный номер в формате: +888 9678 5547. Для отмены — /cancel.")
                            continue
                        label = "Номер +888"
                    elif order == "nft":
                        username = value.lstrip("@")
                        if not username or any(ch.isspace() for ch in username) or len(username) > 64:
                            api("sendMessage", chat_id=chat_id, text="❌ Введи корректный NFT username без пробелов. Для отмены — /cancel.")
                            continue
                        value = "@" + username
                        label = "NFT username"
                    elif order == "stars":
                        if not value.isdigit() or not 1 <= int(value) <= 1000:
                            api("sendMessage", chat_id=chat_id, text="❌ Укажи число от 1 до 1000 🌟. Для отмены — /cancel.")
                            continue
                        value = str(int(value)) + " Stars"
                        label = "Stars"
                    else:
                        order_state.pop(user_id, None)
                        continue
                    order_state.pop(user_id, None)
                    sender = msg.get("from", {})
                    customer = sender.get("username")
                    customer_text = "@" + customer if customer else "не указан"
                    admin_message = (
                        "🆕 Новая заявка Store KorGram\n\n"
                        f"📦 Тип: {label}\n"
                        f"📝 Данные: {value}\n"
                        f"👤 Клиент: {customer_text}\n"
                        f"🆔 Telegram ID: {user_id}"
                    )
                    if ADMIN_ID == "0":
                        api("sendMessage", chat_id=chat_id, text="⚠️ Заявка заполнена, но ADMIN_ID не настроен. Свяжитесь с администратором.")
                    else:
                        api("sendMessage", chat_id=ADMIN_ID, text=admin_message)
                        api("sendMessage", chat_id=chat_id, text="✅ Заявка отправлена администратору! Ожидай ответа.")
                    continue

                if command == "/start":
                    send_welcome(chat_id)
                    continue

                if command == "/banner":
                    if not is_admin(user_id):
                        api("sendMessage", chat_id=chat_id,
                            text="⛔ Команда доступна только администратору. Проверь ADMIN_ID при запуске.")
                    else:
                        awaiting_banner.add(user_id)
                        api("sendMessage", chat_id=chat_id,
                            text="🖼 Отправь следующим сообщением фотографию баннера. Я сохраню её для всех новых /start.")
                    continue

                if command == "/adminbanner":
                    if not is_admin(user_id):
                        api("sendMessage", chat_id=chat_id, text="⛔ Команда доступна только администратору.")
                    else:
                        awaiting_admin_panel_banner.add(user_id)
                        api("sendMessage", chat_id=chat_id, text="🖼 Отправь фото для баннера админ-панели. Для отмены — /cancel.")
                    continue

                if command == "/catalogbanner":
                    if not is_admin(user_id):
                        api("sendMessage", chat_id=chat_id,
                            text="⛔ Команда доступна только администратору. Проверь ADMIN_ID.")
                    else:
                        awaiting_catalog_banner.add(user_id)
                        api("sendMessage", chat_id=chat_id,
                            text="🖼 Отправь следующим сообщением фотографию баннера каталога.")
                    continue

                if command == "/cancel" and (user_id in awaiting_banner or user_id in awaiting_catalog_banner or user_id in awaiting_admin_panel_banner):
                    awaiting_banner.discard(user_id)
                    awaiting_catalog_banner.discard(user_id)
                    awaiting_admin_panel_banner.discard(user_id)
                    api("sendMessage", chat_id=chat_id, text="Загрузка баннера отменена.")
                    continue

                if user_id in awaiting_admin_panel_banner and msg.get("photo"):
                    file_id = msg["photo"][-1]["file_id"]
                    ADMIN_PANEL_BANNER_FILE.write_text(file_id, encoding="utf-8")
                    awaiting_admin_panel_banner.discard(user_id)
                    api("sendMessage", chat_id=chat_id, text="✅ Баннер админ-панели сохранён!")
                    continue

                if user_id in awaiting_admin_panel_banner and text:
                    api("sendMessage", chat_id=chat_id, text="Жду фото или /cancel.")
                    continue

                if user_id in awaiting_catalog_banner and msg.get("photo"):
                    file_id = msg["photo"][-1]["file_id"]
                    CATALOG_BANNER_FILE.write_text(file_id, encoding="utf-8")
                    awaiting_catalog_banner.discard(user_id)
                    api("sendMessage", chat_id=chat_id,
                        text="✅ Баннер каталога сохранён! Он будет показываться при входе в магазин.")
                    continue

                if user_id in awaiting_catalog_banner and text:
                    api("sendMessage", chat_id=chat_id,
                        text="Жду фотографию баннера каталога. Отправь фото или /cancel для отмены.")
                    continue

                if user_id in awaiting_banner and msg.get("photo"):
                    file_id = msg["photo"][-1]["file_id"]
                    BANNER_FILE.write_text(file_id, encoding="utf-8")
                    awaiting_banner.discard(user_id)
                    api("sendMessage", chat_id=chat_id,
                        text="✅ Баннер сохранён! Теперь он будет показываться над приветствием при каждом /start.")
                    continue

                if user_id in awaiting_banner and text:
                    api("sendMessage", chat_id=chat_id,
                        text="Жду именно фотографию. Отправь фото или /cancel для отмены.")
                    continue

                if command == "/admin":
                    if str(user_id) in authorized_admins and is_admin(user_id):
                        send_admin_panel(chat_id)
                    else:
                        auth_state[user_id] = {"stage": "login"}
                        api("sendMessage", chat_id=chat_id, text="👤 Введи логин админ-панели:")
                    continue

                if "callback_query" in update:
                    pass

            for update in result.get("result", []):
                if "callback_query" in update:
                    cb = update["callback_query"]
                    data = cb.get("data")
                    chat_id = cb["message"]["chat"]["id"]
                    user_id = cb["from"]["id"]
                    if data == "shop":
                        api("answerCallbackQuery", callback_query_id=cb["id"])
                        send_shop(chat_id)
                    elif data and data.startswith("cat:"):
                        api("answerCallbackQuery", callback_query_id=cb["id"])
                        send_category(chat_id, data[4:])
                    elif data and data.startswith("item:"):
                        api("answerCallbackQuery", callback_query_id=cb["id"])
                        send_product(chat_id, data[5:])
                    elif data == "admin":
                        api("answerCallbackQuery", callback_query_id=cb["id"])
                        if str(user_id) in authorized_admins and is_admin(user_id):
                            send_admin_panel(chat_id)
                        else:
                            auth_state[user_id] = {"stage": "login"}
                            api("sendMessage", chat_id=chat_id, text="👤 Введи логин админ-панели:")
                    elif data == "adminlevel:medium":
                        api("answerCallbackQuery", callback_query_id=cb["id"], text="Медиум выбран!")
                        options = {"inline_keyboard": [[
                            {"text": "Номер +888", "callback_data": "medium:number"},
                            {"text": "NFT username", "callback_data": "medium:nft"},
                            {"text": "Stars", "callback_data": "medium:stars"}
                        ]]}
                        api("sendMessage", chat_id=chat_id,
                            text="Выберите, что вы хотите 👇",
                            reply_markup=json.dumps(options, ensure_ascii=False))
                    elif data in ("medium:number", "medium:nft", "medium:stars"):
                        api("answerCallbackQuery", callback_query_id=cb["id"], text="Выбор принят!")
                        prompts = {
                            "medium:number": ("number", "📱 Введите полный номер в формате: +888 9678 5547"),
                            "medium:nft": ("nft", "💎 Введите NFT username:"),
                            "medium:stars": ("stars", "🌟 Укажите количество Stars (от 1 до 1000):")
                        }
                        stage, prompt = prompts[data]
                        order_state[user_id] = stage
                        api("sendMessage", chat_id=chat_id, text=prompt + "\nДля отмены — /cancel.")
                    elif data in ("adminlevel:2", "adminlevel:3"):
                        api("answerCallbackQuery", callback_query_id=cb["id"], text="Уровень выбран!")
                        level = data.split(":")[1]
                        api("sendMessage", chat_id=chat_id, text=f"✅ Ты выбрал уровень {level}Lvl.")
        except Exception as error:
            print("Ошибка:", error)
            time.sleep(5)

if __name__ == "__main__":
    main()
