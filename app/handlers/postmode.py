# app/handlers/postmode.py
from __future__ import annotations

import asyncio
import logging
from io import BytesIO
from types import SimpleNamespace
from typing import List, Tuple

from aiogram import F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, InputMediaPhoto, BufferedInputFile
from aiogram.exceptions import TelegramNetworkError

from PIL import Image

from app.core.config import settings
from app.services.parsing import parse_label
from app.services.classify import classify_product
from app.media.watermark import apply_watermark
from app.pricing.service import apply_pricing_snapshot, client_conversions
from app.utils.text import strip_brand_from_name  # хэштеги выпилены

log = logging.getLogger(__name__)

# =========================
# FSM helpers
# =========================
async def _set_stage(state: FSMContext, v: str) -> None:
    await state.update_data(pm_stage=v)

async def _get_stage(state: FSMContext) -> str | None:
    return (await state.get_data()).get("pm_stage")

async def _set_item(state: FSMContext, item: SimpleNamespace) -> None:
    await state.update_data(pm_item=item.__dict__)

async def _get_item(state: FSMContext) -> SimpleNamespace | None:
    d = (await state.get_data()).get("pm_item")
    return SimpleNamespace(**d) if d else None

async def _add_photo(state: FSMContext, file_id: str) -> None:
    data = await state.get_data()
    photos: List[str] = data.get("pm_photos") or []
    photos.append(file_id)
    data["pm_photos"] = photos
    await state.set_data(data)

async def _get_photos(state: FSMContext) -> List[str]:
    return (await state.get_data()).get("pm_photos") or []

async def _set_draft_shown(state: FSMContext, v: bool) -> None:
    await state.update_data(pm_draft_shown=bool(v))

async def _is_draft_shown(state: FSMContext) -> bool:
    return bool((await state.get_data()).get("pm_draft_shown"))

async def _reset(state: FSMContext) -> None:
    await state.update_data(pm_stage=None, pm_item=None, pm_photos=[], pm_draft_shown=False)

# =========================
# Utils (форматирование/изображения)
# =========================
def _with_dots(n: int | float | None) -> str:
    """12345 -> '12.345' (точки как разделители тысяч). Безопасно для None/строк."""
    try:
        return f"{int(round(float(n or 0))):,}".replace(",", ".")
    except Exception:
        return "0"

def _compress_image_jpeg(img_bytes: bytes, max_side: int = 2000, quality: int = 85) -> bytes:
    """
    Сжимает изображение:
    - конвертирует в JPEG (RGB)
    - ограничивает длинную сторону до max_side
    - сохраняет с quality, optimize=True, progressive=True
    """
    try:
        im = Image.open(BytesIO(img_bytes))
        im = im.convert("RGB")
        w, h = im.size
        if max(w, h) > max_side:
            if w >= h:
                new_w = max_side
                new_h = int(h * (max_side / w))
            else:
                new_h = max_side
                new_w = int(w * (max_side / h))
            im = im.resize((new_w, new_h), Image.LANCZOS)
        out = BytesIO()
        im.save(out, format="JPEG", quality=quality, optimize=True, progressive=True, subsampling=1)
        return out.getvalue()
    except Exception:
        return img_bytes

def _build_caption(item: SimpleNamespace) -> str:
    """
    Новый макет подписи (без хэштегов):

    {Название RU (очищенное)} {Бренд} — {final_price_eur}€
    Retail price — {retail_price}€

    Цена с доставкой  -  {rub_with_dots}₽ | {usd_with_dots}$
    Order: {ORDER_CONTACT}
    """
    brand = (item.brand or settings.BRAND_NAME or "").strip()
    clean_name = strip_brand_from_name((item.name_ru or "").strip(), brand) or "Товар"
    title = (f"{clean_name} {brand}".strip()).replace("  ", " ")

    # 1-я строка: EUR с точками
    final_eur = item.final_price_eur or 0
    line1 = f"<b>{title}</b> — <b>{_with_dots(final_eur)}€</b>"

    # 2-я строка: Retail / Promo / Off (цифры с точками)
    mode = (getattr(settings, "POST_LINE2_MODE", "retail") or "retail").lower()
    line2 = ""
    if mode == "retail" and item.retail_price:
        line2 = f"Retail price — {_with_dots(item.retail_price)}€"
    elif mode == "promo":
        rp = float(item.retail_price or 0)
        fp = float(item.final_price_eur or 0)
        if rp > 0 and fp > 0 and fp <= rp:
            off = int(round((1.0 - (fp / rp)) * 100))
            if off > 0:
                line2 = f"🔥 −{off}% от Retail price"

    lines: List[str] = [line1]
    if line2 and mode != "off":
        lines.append(line2)

    # Пустая строка
    lines.append("")

    # (опционально) размеры — как было
    if (item.sizes_text or "").strip():
        lines.append(item.sizes_text.strip())
        lines.append("")

    # Конверсии и строка "Цена с доставкой"
    conv = client_conversions(item) or {}
    rub = conv.get("rub") or 0
    usd_like = conv.get("usd") or conv.get("usdt") or 0

    rub_part = f"{_with_dots(rub)}₽"
    usd_segment = f" | {_with_dots(usd_like)}$" if usd_like else ""
    lines.append(f"Цена с доставкой  -  {rub_part}{usd_segment}")

    # Order
    lines.append(f"Order: {settings.ORDER_CONTACT or '@order'}")

    # НИКАКИХ хэштегов/хвостов
    return "\n".join(lines)

def _snapshot_text(item: SimpleNamespace) -> str:
    data = apply_pricing_snapshot(item)
    conv = client_conversions(item)
    wm_on = "ON" if settings.WM_ON_DEFAULT else "OFF"
    return (
        "<b>Черновик</b>\n"
        f"• Бренд: {(item.brand or settings.BRAND_NAME or '—')} | RU: {item.name_ru or '—'} | Категория: {item.category or '—'}\n"
        f"• Артикул: {item.sku_article or '—'} | Цвет-код: {item.color_code or '—'}\n"
        f"• Outlet: {_with_dots(item.outlet_price or 0)}€ | Retail: {_with_dots(item.retail_price or 0)}€ | Валюта: {item.currency or 'EUR'}\n"
        f"• Скидка: {int(item.extra_discount_pct or 0)}% → Final (закупка): <b>{_with_dots(data['final'])}€</b>\n"
        f"• Комиссия: <b>{_with_dots(data['commission'])}€</b> | Доставка: <b>{_with_dots(data['shipping'])}€</b>\n"
        f"= Клиент (EUR): <b>{_with_dots(data['client'])}€</b> → RUB: <b>{_with_dots(conv.get('rub', 0))}₽</b> | USDT: <b>{_with_dots(conv.get('usd') or conv.get('usdt') or 0)}$</b>\n"
        f"• WM: {wm_on} «{settings.WM_TEXT_DEFAULT}» | 2-я строка: {settings.POST_LINE2_MODE}\n\n"
        "Проверь цифры и доставку. Команды:\n"
        "• /discount 20 — изменить доп. скидку\n"
        "• /ship 15 — изменить доставку\n"
        "• /sizes XS,S,M — добавить размеры\n"
        "• /preview — обновлённый предпросмотр, затем /publish"
    )

async def _send_snapshot_once(message: Message, state: FSMContext) -> None:
    if await _is_draft_shown(state):
        return
    item = await _get_item(state)
    if item:
        await message.answer(_snapshot_text(item), parse_mode="HTML")
        await _set_draft_shown(state, True)

async def _check_admin_permissions(bot, channel: str, user_id: int) -> Tuple[bool, str]:
    try:
        chat_id = channel if channel.startswith("@") else int(channel)
        bot_member = await bot.get_chat_member(chat_id, (await bot.get_me()).id)
        user_member = await bot.get_chat_member(chat_id, user_id)
        if bot_member.status not in {"administrator", "creator"}:
            return False, "❌ Бот не админ в канале."
        if user_member.status not in {"administrator", "creator"}:
            return False, "❌ Ты не админ в канале."
        return True, ""
    except Exception as e:
        return False, f"❌ Ошибка доступа к каналу: {e}"

# =========================
# Handlers
# =========================
async def register(router, bot):
    @router.message(Command("post"))
    @router.message(F.text.regexp(r"^/post(@\w+)?$"))
    async def cmd_post(message: Message, state: FSMContext):
        await _reset(state)
        await _set_stage(state, "label")
        await message.answer("📌 Режим постинга запущен.\nПришли фото <b>этикетки</b>.", parse_mode="HTML")

    @router.message(Command("cancel"))
    async def cmd_cancel(message: Message, state: FSMContext):
        await _reset(state)
        await message.answer("❎ Ок, отменил пост.")

    @router.message(Command("sizes"))
    async def cmd_sizes(message: Message, state: FSMContext):
        item = await _get_item(state)
        if not item:
            return await message.answer("Нет активного поста. Нажми /post.")
        txt = (message.text or "").split(maxsplit=1)
        item.sizes_text = txt[1].strip() if len(txt) > 1 else ""
        await _set_item(state, item)
        await message.answer(f"✅ Размеры: {item.sizes_text or '—'}")

    @router.message(Command("ship"))
    async def cmd_ship(message: Message, state: FSMContext):
        item = await _get_item(state)
        if not item:
            return await message.answer("Нет активного поста. Нажми /post.")
        try:
            n = int(float((message.text or "0").split(maxsplit=1)[1]))
        except Exception:
            return await message.answer("Укажи число: /ship 15")
        item.shipping_eur = n
        apply_pricing_snapshot(item)
        await _set_item(state, item)
        await message.answer(f"🚚 Доставка установлена: <b>{_with_dots(n)}€</b>", parse_mode="HTML")

    @router.message(Command("discount"))
    async def cmd_discount(message: Message, state: FSMContext):
        item = await _get_item(state)
        if not item:
            return await message.answer("Нет активного поста. Нажми /post.")
        try:
            pct = int(float((message.text or "0").split(maxsplit=1)[1]))
            if not (0 <= pct <= 90):
                raise ValueError
        except Exception:
            return await message.answer("Укажи целое число 0–90: /discount 20")
        item.extra_discount_pct = pct
        apply_pricing_snapshot(item)
        await _set_item(state, item)
        await message.answer(f"🎯 Скидка установлена: <b>{pct}%</b>", parse_mode="HTML")

    @router.message(Command("preview"))
    async def cmd_preview(message: Message, state: FSMContext):
        item = await _get_item(state)
        if not item:
            return await message.answer("Нет активного поста. Нажми /post.")
        caption = _build_caption(item)
        await message.answer(f"📄 Предпросмотр:\n\n{caption}", parse_mode="HTML")

    @router.message(Command("publish"))
    async def cmd_publish(message: Message, state: FSMContext):
        item = await _get_item(state)
        if not item:
            return await message.answer("Нет активного поста. Нажми /post.")
        photos = await _get_photos(state)
        if not photos:
            return await message.answer("Нужны фото товара. Отправь 1–10 фото и /preview, затем /publish.")

        parts = (message.text or "").split(maxsplit=1)
        target = (parts[1].strip() if len(parts) > 1 else "") or settings.POST_TARGET
        if not target:
            return await message.answer("Не указан канал. Либо /publish @channel, либо задай в /settings → Канал постинга.")

        ok, err = await _check_admin_permissions(message.bot, target, message.from_user.id)
        if not ok:
            return await message.answer(err)

        caption = _build_caption(item)

        # Если одно фото — быстрее и надёжнее send_photo
        if len(photos) == 1:
            fid = photos[0]
            if settings.WM_ON_DEFAULT:
                f = await message.bot.get_file(fid)
                bio = await message.bot.download_file(f.file_path)
                wm_bytes = apply_watermark(bio.read(), text=settings.WM_TEXT_DEFAULT)
                wm_bytes = _compress_image_jpeg(wm_bytes, max_side=2000, quality=85)
                try:
                    await message.bot.send_photo(
                        chat_id=target,
                        photo=BufferedInputFile(wm_bytes, filename="wm.jpg"),
                        caption=caption,
                        parse_mode="HTML",
                        request_timeout=180,
                    )
                except TelegramNetworkError:
                    await message.bot.send_photo(
                        chat_id=target,
                        photo=BufferedInputFile(wm_bytes, filename="wm.jpg"),
                        caption=caption,
                        parse_mode="HTML",
                        request_timeout=240,
                    )
            else:
                try:
                    await message.bot.send_photo(
                        chat_id=target, photo=fid, caption=caption, parse_mode="HTML", request_timeout=180
                    )
                except TelegramNetworkError:
                    await message.bot.send_photo(
                        chat_id=target, photo=fid, caption=caption, parse_mode="HTML", request_timeout=240
                    )
            await message.answer("✅ Опубликовано.")
            return await _reset(state)

        # Альбом (до 10): вотермарк и сжатие
        media: List[InputMediaPhoto] = []
        for idx, fid in enumerate(photos[:10]):
            if settings.WM_ON_DEFAULT:
                f = await message.bot.get_file(fid)
                bio = await message.bot.download_file(f.file_path)
                wm_bytes = apply_watermark(bio.read(), text=settings.WM_TEXT_DEFAULT)
                wm_bytes = _compress_image_jpeg(wm_bytes, max_side=2000, quality=85)
                if idx == 0:
                    media.append(InputMediaPhoto(
                        media=BufferedInputFile(wm_bytes, filename="wm.jpg"),
                        caption=caption,
                        parse_mode="HTML"
                    ))
                else:
                    media.append(InputMediaPhoto(
                        media=BufferedInputFile(wm_bytes, filename=f"wm{idx}.jpg")
                    ))
            else:
                if idx == 0:
                    media.append(InputMediaPhoto(media=fid, caption=caption, parse_mode="HTML"))
                else:
                    media.append(InputMediaPhoto(media=fid))

        # Отправка альбома с увеличенным таймаутом и ретраем
        try:
            await message.bot.send_media_group(chat_id=target, media=media, request_timeout=180)
        except TelegramNetworkError:
            try:
                await message.bot.send_media_group(chat_id=target, media=media, request_timeout=240)
            except TelegramNetworkError:
                return await message.answer("⏳ Telegram не принял альбом (таймаут). Попробуй ещё раз позже или отправь меньше/полегче фото.")

        await message.answer("✅ Опубликовано.")
        await _reset(state)

    # =========================
    # Фото
    # =========================
    @router.message(F.photo)
    async def on_photo(message: Message, state: FSMContext):
        stage = await _get_stage(state)
        if not stage:
            return await message.answer("Я не в режиме постинга. Нажми /post.")

        current_item = await _get_item(state)

        # Шаг 1: этикетка
        if stage == "label" and not current_item:
            await message.answer("📎 Получил фото бирки, начинаю распознавание…")
            try:
                f = await message.bot.get_file(message.photo[-1].file_id)
                url = f"https://api.telegram.org/file/bot{message.bot.token}/{f.file_path}"
                try:
                    obj = await asyncio.wait_for(parse_label(url), timeout=25)
                except asyncio.TimeoutError:
                    obj = None
                    await message.answer("⌛️ Долго распознаётся. Идём дальше без доп. скидки (можно позже /discount).")
            except Exception as e:
                log.exception("label parse failed: %s", e)
                obj = None
                await message.answer("❌ Ошибка распознавания бирки. Продолжаем без доп. скидки (можно позже /discount).")

            item = SimpleNamespace(
                brand=(getattr(obj, "бренд", None) if obj else None) or (settings.BRAND_NAME or None),
                name_ru=None,  # позже по фото товара
                sku_article=getattr(obj, "артикул", None) if obj else None,
                color_code=getattr(obj, "код_цвета", None) if obj else None,
                retail_price=getattr(obj, "розничная_цена", None) if obj else None,
                outlet_price=getattr(obj, "цена_outlet", None) if obj else None,
                currency=(getattr(obj, "валюта", None) or "EUR") if obj else "EUR",
                extra_discount_pct=int(settings.DEFAULT_EXTRA_DISCOUNT_PCT or 0),  # дефолтная скидка
                final_price_eur=None,
                commission_pct=None,
                commission_min=None,
                shipping_eur=None,
                client_price_eur=None,
                category="apparel",
                sizes_text="",
            )
            apply_pricing_snapshot(item)
            await _set_item(state, item)
            await _set_stage(state, "photos")
            return await message.answer("Ок. Пришли фото товара (первая фото — для определения типа и авто-доставки).")

        # Шаг 2: фото товара
        await _add_photo(state, message.photo[-1].file_id)
        photos = await _get_photos(state)
        item = await _get_item(state)

        if item and len(photos) == 1:
            # первая фото → классификация + авто-доставка
            try:
                f = await message.bot.get_file(message.photo[-1].file_id)
                url = f"https://api.telegram.org/file/bot{message.bot.token}/{f.file_path}"
                cls = await asyncio.wait_for(classify_product(url), timeout=20)
                pred_name = cls.get("name_ru") or item.name_ru
                item.name_ru = strip_brand_from_name(pred_name, item.brand or settings.BRAND_NAME)
                item.category = cls.get("category") or item.category
                item.shipping_eur = settings.shipping_eur_for(item.category)
                apply_pricing_snapshot(item)
                await _set_item(state, item)
                await message.answer(
                    f"🧠 Определил: {item.name_ru} (категория: {item.category}, доставка {int(item.shipping_eur or 0)}€)"
                )
            except Exception as e:
                log.warning("classify failed: %s", e)

            # показать черновик ОДИН РАЗ
            await _send_snapshot_once(message, state)

        await message.answer(f"📸 Фото товара добавлено ({len(photos)}). Можешь отправить ещё или /preview → /publish.")

    # Документ-изображение обрабатываем как фото
    @router.message(F.document & F.document.mime_type.startswith("image/"))
    async def on_image_file(message: Message, state: FSMContext):
        return await on_photo(message, state)