# app/main.py
from __future__ import annotations
import asyncio
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from app.core.config import settings
from app.logging_conf import setup_logging
from app.handlers import (
    start as h_start,
    settings as h_settings,
    postmode as h_postmode,
)

async def main():
    setup_logging()
    logging.getLogger().setLevel(logging.DEBUG)  # максимум логов
    log = logging.getLogger("postmode")

    token = settings.BOT_TOKEN or settings.tg_token
    if not token:
        raise RuntimeError("BOT_TOKEN пуст — укажи его в .env")

    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    router = Router()

    await h_start.register(router)
    await h_settings.register(router)
    await h_postmode.register(router, bot)  # ← наш флоу

    dp.include_router(router)

    await bot.set_my_commands([
        BotCommand(command="post", description="Начать постинг"),
        BotCommand(command="sizes", description="Добавить размеры"),
        BotCommand(command="ship", description="Поменять доставку"),
        BotCommand(command="preview", description="Предпросмотр"),
        BotCommand(command="publish", description="Публикация"),
        BotCommand(command="draft", description="Показать расчёты"),
        BotCommand(command="settings", description="Глобальные настройки"),
        BotCommand(command="cancel", description="Отменить пост"),
        BotCommand(command="start", description="Сбросить состояние"),
    ])

    me = await bot.get_me()
    log.info("✅ Запущен @%s", me.username)

    try:
        await dp.start_polling(bot, allowed_updates=None)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
