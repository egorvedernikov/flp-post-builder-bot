# app/handlers/start.py
from __future__ import annotations
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram.enums import ParseMode

HELP_TEXT = (
    "Готов к постингу.\n\n"
    "<b>Основной флоу</b>\n"
    "• /post — начать постинг\n"
    "• пришли фото этикетки → введи %-скидку → пришли фото товара (1–10)\n"
    "• /preview — предпросмотр поста\n"
    "• /publish @канал — публикация (или задай канал в /settings и просто /publish)\n\n"
    "<b>Дополнительно</b>\n"
    "• /sizes M,L,XL — добавить размеры\n"
    "• /ship 15 — временно изменить доставку (€)\n"
    "• /draft — показать расчёты (final/commission/shipping/client)\n"
    "• /settings — глобальные настройки (комиссия, курсы, 2-я строка, watermark, канал)\n"
    "• /cancel — отменить текущий пост\n"
)

async def register(router):
    @router.message(Command("start"))
    async def start(message: Message, state: FSMContext):
        await state.clear()
        await message.answer(HELP_TEXT, parse_mode=ParseMode.HTML)

    @router.message(Command("help"))
    async def help_cmd(message: Message):
        await message.answer(HELP_TEXT, parse_mode=ParseMode.HTML)

    @router.message(Command("reset"))
    async def reset(message: Message, state: FSMContext):
        await state.clear()
        await message.answer("Состояние сброшено. Нажми /post чтобы начать постинг.")
