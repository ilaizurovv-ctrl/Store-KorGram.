import os
import time
from pathlib import Path

import requests

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID", "0")

if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN environment variable.")

API = f"https://api.telegram.org/bot{TOKEN}/"
BANNER = Path(__file__).with_name("banner.png")

MENU = {
    "inline_keyboard": [[
        {"text": "🛍 Магазин", "callback_data": "shop"},
        {"text": "🔐 Админ панель", "callback_data": "admin"}
    ]]
}

WELCOME = (
    "👋 Хай! Ты залетел в Store KorGram! ❤️\n\n"
    "Выбирай свой товар, а если есть доступ к админ-панели — переходи в неё. 😉"
)

def api(method, **data):
    response = requests.post(API + method, data=data, timeout=40)
    response.raise_for_status()
    return response.json()

def send_welcome(chat_id):
    if BANNER.is_file():
        with BANNER.open("rb") as photo:
            response = requests.post(
                API + "sendPhoto",
                data={"chat_id": chat_id, "caption": WELCOME, "reply_markup": __import__("json").dumps(MENU, ensure_ascii=False)},
                files={"photo": photo},
                timeout=60,
            )
            response.raise_for_status()
    else:
        api("sendMessage", chat_id=chat_id, text=WELCOME,
            reply_markup=__import__("json").dumps(MENU, ensure_ascii=False))

def main():
    print("Store KorGram запущен.")
    offset = 0
    while True:
        try:
            result = requests.get(
                API + "getUpdates",
                params={"offset": offset, "timeout": 30},
                timeout=40,
            ).json()
            for update in result.get("result", []):
                offset = update["update_id"] + 1
                if "message" in update:
                    msg = update["message"]
                    if msg.get("text") == "/start":
                        send_welcome(msg["chat"]["id"])
                elif "callback_query" in update:
                    cb = update["callback_query"]
                    data = cb.get("data")
                    chat_id = cb["message"]["chat"]["id"]
                    user_id = str(cb["from"]["id"])
                    if data == "shop":
                        api("answerCallbackQuery", callback_query_id=cb["id"])
                        api("sendMessage", chat_id=chat_id,
                            text="🛍 Добро пожаловать в магазин! Скоро здесь появятся товары.")
                    elif data == "admin":
                        if ADMIN_ID != "0" and user_id == ADMIN_ID:
                            api("answerCallbackQuery", callback_query_id=cb["id"])
                            api("sendMessage", chat_id=chat_id,
                                text="🔐 Добро пожаловать в админ-панель!")
                        else:
                            api("answerCallbackQuery", callback_query_id=cb["id"],
                                text="⛔ У тебя нет доступа к админ-панели.",
                                show_alert="true")
        except Exception as error:
            print("Ошибка:", error)
            time.sleep(5)

if __name__ == "__main__":
    main()
