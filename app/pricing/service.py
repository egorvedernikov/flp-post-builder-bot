# app/pricing/service.py
from __future__ import annotations
from math import ceil
from typing import Any, Dict, Optional

from app.core.config import settings
from app.shipping.service import guess_shipping_eur


# ---------- helpers ----------

def _ceil(x: float | int | None) -> int:
    try:
        return int(ceil(float(x or 0)))
    except Exception:
        return 0

def _num(x: Any) -> float:
    try:
        return float(x)
    except Exception:
        return 0.0

def _pick_base_from_label(item: Any) -> float:
    """
    База для 1-й строки (final): берем OUTLET, если есть, иначе RETAIL.
    """
    outlet = getattr(item, "outlet_price", None)
    retail = getattr(item, "retail_price", None)
    if outlet is not None:
        return float(outlet)
    if retail is not None:
        return float(retail)
    return 0.0


# ---------- public API ----------

def apply_pricing_snapshot(
    item: Any,
    *,
    shipping_default_eur: Optional[int] = None,
    commission_pct_default: Optional[float] = None,
    commission_min_default: Optional[float] = None,
) -> Dict[str, int]:
    """
    Считает и ЗАПИСЫВАЕТ в item:
      - final_price_eur = ceil( base * (1 - extra_discount%) )
      - commission_pct / commission_min: из item либо из аргументов/настроек
      - shipping_eur: из item.shipping_eur, иначе умная «угадайка» по типу товара
      - client_price_eur = ceil( final + commission + shipping )

    Возвращает словарь с разбивкой (евро, целые).
    """
    # 1) Финал по этикетке (+ возможная доп.скидка)
    base = _pick_base_from_label(item)
    extra_discount_pct = _num(getattr(item, "extra_discount_pct", 0))
    if extra_discount_pct:
        base *= (1.0 - extra_discount_pct / 100.0)
    item.final_price_eur = _ceil(base)

    # 2) Комиссия (процент/минималка)
    pct = getattr(item, "commission_pct", None)
    if pct is None:
        pct = _num(commission_pct_default if commission_pct_default is not None else settings.commission_pct)

    mn = getattr(item, "commission_min", None)
    if mn is None:
        mn = _num(commission_min_default if commission_min_default is not None else settings.commission_min)

    commission = 0
    if item.final_price_eur:
        commission = max(_ceil(item.final_price_eur * pct), _ceil(mn))

    item.commission_pct = pct
    item.commission_min = mn

    # 3) Доставка (€)
    ship_val = getattr(item, "shipping_eur", None)
    if not ship_val:
        if shipping_default_eur is not None:
            ship = int(shipping_default_eur)
        else:
            ship = guess_shipping_eur(item)  # умный дефолт по name_ru/category/brand
        item.shipping_eur = _ceil(ship)
    shipping = int(getattr(item, "shipping_eur", 0) or 0)

    # 4) Клиентская цена
    item.client_price_eur = _ceil((item.final_price_eur or 0) + commission + shipping)

    return {
        "final": int(item.final_price_eur or 0),
        "commission": int(commission),
        "shipping": int(shipping),
        "client": int(item.client_price_eur or 0),
    }


def client_conversions(item: Any) -> Dict[str, int]:
    """
    Конверсии от client_price_eur — целые вверх.
    RUB: 1 EUR = settings.EX_RUB (по умолчанию 100)
    USDT: 1 EUR = settings.EX_USDT (по умолчанию 1.190476 — т.е. 1 USDT = 0.84 EUR)
    """
    eur = int(getattr(item, "client_price_eur", 0) or 0)
    rub = _ceil(eur * _num(settings.ex_rub))
    usdt = _ceil(eur * _num(settings.ex_usdt))
    return {"eur": eur, "rub": rub, "usdt": usdt}
