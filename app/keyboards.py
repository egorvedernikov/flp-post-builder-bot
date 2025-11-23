from __future__ import annotations
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def settings_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🅱️ Бренд", callback_data="cfg:brand_name")],
        [InlineKeyboardButton(text="🎯 Дефолтная скидка (%)", callback_data="cfg:def_discount")],
        [InlineKeyboardButton(text="2️⃣ Вторая строка: Retail/Promo/Off", callback_data="cfg:line2_toggle")],
        [
            InlineKeyboardButton(text="🖼 WM: ON/OFF", callback_data="cfg:wm_toggle"),
            InlineKeyboardButton(text="✍️ Текст WM", callback_data="cfg:wm_text"),
        ],
        [
            InlineKeyboardButton(text="💶 Комиссия %", callback_data="cfg:commission_pct"),
            InlineKeyboardButton(text="🧱 Комиссия мин", callback_data="cfg:commission_min"),
        ],
        [
            InlineKeyboardButton(text="₽ Курс RUB", callback_data="cfg:ex_rub"),
            InlineKeyboardButton(text="₮ Курс USDT", callback_data="cfg:ex_usdt"),
        ],
        [
            InlineKeyboardButton(text="📞 Order contact", callback_data="cfg:order_contact"),
            InlineKeyboardButton(text="📢 Канал постинга", callback_data="cfg:post_target"),
        ],
        [InlineKeyboardButton(text="🔁 Обновить", callback_data="cfg:refresh")],
    ])

def back_to_settings_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="cfg:refresh")]
    ])
