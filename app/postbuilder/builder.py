# app/postbuilder/builder.py
from __future__ import annotations
from typing import List

from app.core.config import settings
from app.models import Item
from app.pricing.service import client_conversions


def _with_dots(n: int | float | None) -> str:
    """12345 -> '12.345' (разделитель тысяч — точка). Безопасно для None/строк."""
    try:
        return f"{int(round(float(n or 0))):,}".replace(",", ".")
    except (ValueError, TypeError):
        return "0"


def build_post_text_etalon_snapshot(item: Item) -> str:
    """
    Формат:

    {name_ru} {brand} — {final_price_eur}€
    Retail price — {retail_price}€

    Цена с доставкой  -  {rub_with_dots}₽ | {usd_with_dots}$
    Order: {order_contact}
    """
    # 1) строки 1–2
    name_ru = (item.name_ru or "товар").strip()
    brand = (item.brand or "").strip()

    final_eur = item.final_price_eur or 0
    retail = item.retail_price or 0

    line1 = f"{name_ru} {brand} — {_with_dots(final_eur)}€".strip()
    line2 = f"Retail price — {_with_dots(retail)}€" if retail else None

    # 2) конверсии для строки "Цена с доставкой"
    conv = client_conversions(item) or {}
    rub = conv.get("rub") or conv.get("client_price_rub") or 0
    usd_like = conv.get("usd") or conv.get("usdt") or 0

    empty = ""  # пустая строка
    rub_part = f"{_with_dots(rub)}₽"
    usd_segment = f" | {_with_dots(usd_like)}$" if usd_like else ""
    line_delivery = f"Цена с доставкой  -  {rub_part}{usd_segment}"

    order_contact = str(getattr(settings, "order_contact", "@Olga_Filippovich"))
    line_order = f"Order: {order_contact}"

    parts = [line1]
    if line2:
        parts.append(line2)
    parts += [empty, line_delivery, line_order]

    return "\n".join(parts)