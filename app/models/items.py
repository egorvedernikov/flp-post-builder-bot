# app/models/items.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict, Any
import re

_COLOR_RE = re.compile(r"\bV\d{3,4}\b", re.I)

def _num(v) -> Optional[float]:
    if v is None:
        return None
    s = str(v).replace(",", ".")
    try:
        return float(re.sub(r"[^\d.]", "", s))
    except Exception:
        return None

def _clean(s) -> Optional[str]:
    if not s:
        return None
    ss = str(s).strip()
    return ss or None

@dataclass
class LabelItem:
    артикул: Optional[str]
    код_цвета: Optional[str]
    товар: Optional[str]
    размер: Optional[str]
    цена_outlet: Optional[float]
    бренд: Optional[str] = None
    розничная_цена: Optional[float] = None
    валюта: Optional[str] = "EUR"

    @classmethod
    def from_raw(cls, obj: Dict[str, Any]) -> "LabelItem":
        # маппинг ключей из разных возможных названий
        art = _clean(obj.get("артикул") or obj.get("article") or obj.get("art") or obj.get("model") or obj.get("sku"))
        color = _clean(obj.get("код_цвета") or obj.get("color_code") or obj.get("код") or obj.get("color"))
        name = _clean(obj.get("товар") or obj.get("name") or obj.get("название"))
        size = _clean(obj.get("размер") or obj.get("size"))
        outlet = _num(obj.get("цена_outlet") or obj.get("outlet_price") or obj.get("outlet"))
        retail = _num(obj.get("розничная_цена") or obj.get("retail_price") or obj.get("retail"))
        brand = _clean(obj.get("бренд") or obj.get("brand"))
        curr = _clean(obj.get("валюта") or obj.get("currency") or "EUR")

        # если нет color_code — попробуем вытащить Vxxxx из склеенной строки
        if not color:
            glue = " ".join(x for x in [name or "", art or "", str(size or "")] if x)
            m = _COLOR_RE.search(glue)
            if m:
                color = m.group(0).upper()

        return cls(art, color, name, size, outlet, бренд=brand, розничная_цена=retail, валюта=curr)
