import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not BOT_TOKEN:
    raise RuntimeError("Set the BOT_TOKEN environment variable.")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🛍 Магазин", callback_data="shop"),
                InlineKeyboardButton(text="🔐 Админ панель", callback_data="admin"),
            ]
        ]
    )


@dp.message(CommandStart())
async def start_handler(message: Message) -> None:
    await message.answer(
        "👋 Хай! Ты залетел в Store KorGram!\n\n"
        "Выбирай свой товар, а если есть доступ к админ-панели — переходи в неё.",
        reply_markup=main_menu(),
    )


@dp.callback_query(F.data == "shop")
async def shop_handler(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.answer("🛍 Добро пожаловать в магазин! Скоро здесь появятся товары.")


@dp.callback_query(F.data == "admin")
async def admin_handler(callback: CallbackQuery) -> None:
    if not ADMIN_ID or callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ У тебя нет доступа к админ-панели.", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer("🔐 Добро пожаловать в админ-панель!")


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
