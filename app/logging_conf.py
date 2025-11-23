# app/logging_conf.py
from __future__ import annotations
import logging
import os
from logging.handlers import RotatingFileHandler
from app.core.config import settings

def setup_logging() -> None:
    os.makedirs(settings.LOG_DIR, exist_ok=True)

    log_level = getattr(logging, (settings.LOG_LEVEL or "INFO").upper(), logging.INFO)
    log_fmt = "[%(asctime)s] %(levelname)s %(name)s: %(message)s"
    date_fmt = "%Y-%m-%d %H:%M:%S"

    # консоль
    console = logging.StreamHandler()
    console.setLevel(log_level)
    console.setFormatter(logging.Formatter(fmt=log_fmt, datefmt=date_fmt))

    # файл
    file_path = os.path.join(settings.LOG_DIR, "app.log")
    file_handler = RotatingFileHandler(file_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
    file_handler.setLevel(log_level)
    file_handler.setFormatter(logging.Formatter(fmt=log_fmt, datefmt=date_fmt))

    root = logging.getLogger()
    root.setLevel(log_level)
    # очистим дубли (если пересоздаём конфиг)
    for h in list(root.handlers):
        root.removeHandler(h)
    root.addHandler(console)
    root.addHandler(file_handler)

    # немного приглушим болтливые логгеры
    for noisy in ("aiogram", "httpx", "aiohttp", "asyncio"):
        logging.getLogger(noisy).setLevel(max(log_level, logging.INFO))
