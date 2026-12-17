import os
import time
import json
from pathlib import Path

import requests

TOKEN = os.getenv("BOT_TOKEN") or input("Вставь токен бота (не отправляй его никому): ").strip()
ADMIN_ID = os.getenv("ADMIN_ID") or input("Твой Telegram ID (число, или 0): ").strip() or "0"
if not TOKEN:
    raise RuntimeError("Не указан токен бота.")

API = f"https://api.telegram.org/bot{TOKEN}/"
BANNER_FILE = Path(__file__).with_name("banner_file_id.txt")

MENU = {"inline_keyboard": [[
    {"text": "🛍 Магазин", "callback_data": "shop"},
    {"text": "🔐 Админ панель", "callback_data": "admin"}
]]}

WELCOME = (
    "👋 Хай! Ты залетел в Store KorGram! ❤️\n\n"
    "Выбирай свой товар, а если есть доступ к админ-панели — переходи в неё. 😉"
)

awaiting_banner = set()

def api(method, **data):
    response = requests.post(API + method, data=data, timeout=50)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(payload)
    return payload["result"]

def is_admin(user_id):
    return ADMIN_ID != "0" and str(user_id) == ADMIN_ID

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
                print(f"Получено сообщение от {user_id}: {text[:80]!r}")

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

                if command == "/cancel" and user_id in awaiting_banner:
                    awaiting_banner.discard(user_id)
                    api("sendMessage", chat_id=chat_id, text="Загрузка баннера отменена.")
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
                    if is_admin(user_id):
                        api("sendMessage", chat_id=chat_id, text="🔐 Добро пожаловать в админ-панель!")
                    else:
                        api("sendMessage", chat_id=chat_id, text="⛔ Нет доступа к админ-панели.")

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
                        api("sendMessage", chat_id=chat_id,
                            text="🛍 Добро пожаловать в магазин! Скоро здесь появятся товары.")
                    elif data == "admin":
                        if is_admin(user_id):
                            api("answerCallbackQuery", callback_query_id=cb["id"])
                            api("sendMessage", chat_id=chat_id, text="🔐 Добро пожаловать в админ-панель!")
                        else:
                            api("answerCallbackQuery", callback_query_id=cb["id"],
                                text="⛔ У тебя нет доступа к админ-панели.", show_alert="true")
        except Exception as error:
            print("Ошибка:", error)
            time.sleep(5)

if __name__ == "__main__":
    main()
