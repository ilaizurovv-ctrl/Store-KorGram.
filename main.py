import os
import time
import json
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

TOKEN = os.getenv("BOT_TOKEN") or input("Вставь токен бота (не отправляй его никому): ").strip()
ADMIN_ID = os.getenv("ADMIN_ID") or input("Твой Telegram ID (или 0, чтобы настроить позже): ").strip() or "0"
if not TOKEN:
    raise RuntimeError("Не указан токен бота.")

API = f"https://api.telegram.org/bot{TOKEN}/"
BANNER = Path(__file__).with_name("banner.png")

MENU = {"inline_keyboard": [[
    {"text": "🛍 Магазин", "callback_data": "shop"},
    {"text": "🔐 Админ панель", "callback_data": "admin"}
]]}

WELCOME = (
    "👋 Хай! Ты залетел в Store KorGram! ❤️\n\n"
    "Выбирай свой товар, а если есть доступ к админ-панели — переходи в неё. 😉"
)

def make_banner():
    """Create a branded banner automatically on the phone if no image was supplied."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (12, 12, 20))
    px = img.load()
    for y in range(h):
        for x in range(w):
            glow = max(0, 1 - (((x - 930) / 650) ** 2 + ((y - 300) / 520) ** 2) ** 0.5)
            px[x, y] = (int(12 + 45 * glow), int(10 + 5 * glow), int(22 + 18 * glow))
    d = ImageDraw.Draw(img, "RGBA")

    # Stylized US flag panel in the background
    flag = Image.new("RGBA", (570, 360), (0, 0, 0, 0))
    fd = ImageDraw.Draw(flag)
    stripe_h = 360 / 13
    for i in range(13):
        if i % 2 == 0:
            y0 = int(i * stripe_h)
            fd.rectangle((0, y0, 570, int((i + 1) * stripe_h)), fill=(190, 25, 45, 170))
    fd.rectangle((0, 0, 245, int(stripe_h * 7)), fill=(20, 45, 105, 210))
    for row in range(4):
        for col in range(6):
            cx, cy = 18 + col * 37, 17 + row * 37
            fd.ellipse((cx-4, cy-4, cx+4, cy+4), fill=(255, 255, 255, 220))
    flag = flag.rotate(-9, expand=True)
    img.paste(flag, (690, 105), flag)

    # Dark overlay keeps the title readable
    d.rectangle((0, 0, w, h), fill=(0, 0, 0, 65))
    font_paths = [
        "/system/fonts/Roboto-Bold.ttf",
        "/system/fonts/Roboto-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    font_path = next((p for p in font_paths if Path(p).exists()), None)
    def font(size):
        try:
            return ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()

    # Crown emblem
    cx, cy = 640, 165
    d.polygon([(cx-70,cy+35),(cx-85,cy-28),(cx-35,cy+4),(cx,cy-55),
               (cx+35,cy+4),(cx+85,cy-28),(cx+70,cy+35)],
              fill=(255, 190, 55, 255), outline=(255, 230, 160, 255))
    d.rounded_rectangle((cx-72,cy+35,cx+72,cy+55), radius=7,
                        fill=(255, 190, 55, 255))
    d.text((w//2, 300), "STORE", font=font(76), fill=(255,255,255,255), anchor="mm",
           stroke_width=2, stroke_fill=(120,10,25,255))
    d.text((w//2, 405), "KORGRAM", font=font(112), fill=(255,210,90,255), anchor="mm",
           stroke_width=3, stroke_fill=(70,5,20,255))
    d.rounded_rectangle((330, 500, 950, 570), radius=28,
                        fill=(180, 20, 45, 230), outline=(255, 205, 100, 255), width=3)
    d.text((w//2, 535), "WELCOME TO OUR SHOP", font=font(34),
           fill=(255,255,255,255), anchor="mm")
    img.save(BANNER, "PNG")

def api(method, **data):
    response = requests.post(API + method, data=data, timeout=40)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(payload)
    return payload

def send_welcome(chat_id):
    if not BANNER.is_file():
        make_banner()
    with BANNER.open("rb") as photo:
        response = requests.post(
            API + "sendPhoto",
            data={"chat_id": chat_id, "caption": WELCOME,
                  "reply_markup": json.dumps(MENU, ensure_ascii=False)},
            files={"photo": photo},
            timeout=60,
        )
        response.raise_for_status()

def main():
    if not BANNER.is_file():
        make_banner()
    print("Store KorGram запущен. Баннер создан автоматически.")
    offset = 0
    while True:
        try:
            result = requests.get(API + "getUpdates",
                params={"offset": offset, "timeout": 30}, timeout=40).json()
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
                                text="⛔ У тебя нет доступа к админ-панели.", show_alert="true")
        except Exception as error:
            print("Ошибка:", error)
            time.sleep(5)

if __name__ == "__main__":
    main()
