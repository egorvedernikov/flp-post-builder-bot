from __future__ import annotations
from aiogram import F
from aiogram.filters import Command, BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from app.core.config import settings
from app.keyboards import settings_kb, back_to_settings_kb

def _summary_text() -> str:
    return (
        "<b>Глобальные настройки (runtime)</b>\n"
        f"• Бренд: {settings.BRAND_NAME or '—'}\n"
        f"• Дефолтная доп. скидка: {int(settings.DEFAULT_EXTRA_DISCOUNT_PCT)}%\n"
        f"• 2-я строка: {settings.POST_LINE2_MODE}\n"
        f"• WM: {'ON' if settings.WM_ON_DEFAULT else 'OFF'} | «{settings.WM_TEXT_DEFAULT}»\n"
        f"• Комиссия: {settings.COMMISSION_PCT:.2f} | мин: {int(settings.COMMISSION_MIN)}€\n"
        f"• Курсы: RUB={settings.EX_RUB} | USDT={settings.EX_USDT}\n"
        f"• Order: {settings.ORDER_CONTACT}\n"
        f"• Канал: {settings.POST_TARGET or '—'}\n\n"
        "Доставка подбирается автоматически по типу товара. "
        "В постинге можно временно поменять: <code>/ship 15</code>."
    )

class HasCfgAction(BaseFilter):
    async def __call__(self, message: Message, state: FSMContext) -> bool:
        data = await state.get_data()
        return bool(data.get("cfg_action"))

async def register(router):
    @router.message(Command("settings"))
    async def open_settings(message: Message, state: FSMContext):
        await state.update_data(cfg_action=None)
        await message.answer(_summary_text(), reply_markup=settings_kb(), parse_mode="HTML")

    @router.callback_query(F.data.startswith("cfg:"))
    async def cfg_click(call: CallbackQuery, state: FSMContext):
        action = (call.data or "cfg:refresh").split(":")[1]

        if action == "brand_name":
            await state.update_data(cfg_action="brand_name")
            await call.message.edit_text("Введи название бренда (латиницей/как в теге).", reply_markup=back_to_settings_kb())

        elif action == "def_discount":
            await state.update_data(cfg_action="def_discount")
            await call.message.edit_text("Введи дефолтную доп. скидку в % (0–90).", reply_markup=back_to_settings_kb())

        elif action == "line2_toggle":
            m = (settings.POST_LINE2_MODE or "retail").lower()
            settings.POST_LINE2_MODE = {"retail":"promo", "promo":"off"}.get(m, "retail")
            await call.message.edit_text(_summary_text(), reply_markup=settings_kb(), parse_mode="HTML")

        elif action == "wm_toggle":
            settings.WM_ON_DEFAULT = not bool(settings.WM_ON_DEFAULT)
            await call.message.edit_text(_summary_text(), reply_markup=settings_kb(), parse_mode="HTML")

        elif action == "wm_text":
            await state.update_data(cfg_action="wm_text")
            await call.message.edit_text("Введи текст водяного знака (1–12 символов).", reply_markup=back_to_settings_kb())

        elif action in {"commission_pct", "commission_min", "ex_rub", "ex_usdt", "order_contact", "post_target"}:
            await state.update_data(cfg_action=action)
            prompts = {
                "commission_pct": "Введи комиссию, как десятичную дробь (напр. 0.10 для 10%).",
                "commission_min": "Введи минимальную комиссию в евро (целое).",
                "ex_rub": "Введи курс RUB за 1 EUR (число).",
                "ex_usdt": "Введи курс USDT за 1 EUR (число).",
                "order_contact": "Введи @username для заказа.",
                "post_target": "Введи @channelusername или числовой chat_id.",
            }
            await call.message.edit_text(prompts[action], reply_markup=back_to_settings_kb())

        else:
            await call.message.edit_text(_summary_text(), reply_markup=settings_kb(), parse_mode="HTML")

        await call.answer()

    @router.message(HasCfgAction())
    async def cfg_value_input(message: Message, state: FSMContext):
        data = await state.get_data()
        action = data.get("cfg_action")
        txt = (message.text or "").strip()

        try:
            if action == "brand_name":
                settings.BRAND_NAME = txt
            elif action == "def_discount":
                val = int(float(txt))
                if not (0 <= val <= 90):
                    raise ValueError("0–90")
                settings.DEFAULT_EXTRA_DISCOUNT_PCT = val
            elif action == "wm_text":
                if not (1 <= len(txt) <= 12):
                    raise ValueError("1–12 символов")
                settings.WM_TEXT_DEFAULT = txt
            elif action == "commission_pct":
                settings.COMMISSION_PCT = float(txt)
            elif action == "commission_min":
                settings.COMMISSION_MIN = int(float(txt))
            elif action == "ex_rub":
                settings.EX_RUB = float(txt)
            elif action == "ex_usdt":
                settings.EX_USDT = float(txt)
            elif action == "order_contact":
                settings.ORDER_CONTACT = txt
            elif action == "post_target":
                settings.POST_TARGET = txt
            else:
                return
            await state.update_data(cfg_action=None)
            await message.answer("✅ Сохранено.")
        except Exception as e:
            await message.answer(f"❌ Ошибка: {e}. Введи корректное значение.")

        await message.answer(_summary_text(), reply_markup=settings_kb(), parse_mode="HTML")
