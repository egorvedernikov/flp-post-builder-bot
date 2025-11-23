from __future__ import annotations
import re
from typing import Optional

_CONNECTORS = {"с", "со", "от", "by", "x", "×", "with"}

def _tokens(s: str | None) -> list[str]:
    if not s:
        return []
    # латиница+кириллица+цифры
    return re.findall(r"[A-Za-zА-Яа-я0-9]+", s, flags=re.UNICODE)

def strip_brand_from_name(name_ru: str, brand: Optional[str]) -> str:
    """
    Убирает упоминание бренда и «соединители» из name_ru.
    Пример: «Пуховая жилетка CP Company» -> «Пуховая жилетка»
            «Шапка с CP Company» -> «Шапка»
    """
    if not name_ru:
        return ""

    brand_tokens = {t.lower() for t in _tokens(brand or "")}
    out: list[str] = []
    for t in _tokens(name_ru):
        tl = t.lower()
        if tl in _CONNECTORS:
            continue
        if tl in brand_tokens:
            continue
        out.append(t)

    name = " ".join(out).strip()
    # гарантируем компактность (2 слова максимум, чтобы не разносило подпись)
    words = [w for w in name.split() if w]
    return " ".join(words[:2]) if words else ""

def clean_hashtag(s: str | None) -> str:
    """
    Делает тег из строки: нижний регистр, без точек/пробелов/мусора.
    Пример: 'C.P. Company' -> '#cpcompany'
    """
    base = (s or "").strip().lower()
    base = base.replace("ё", "е")
    # оставляем латиницу/кириллицу/цифры/подчёркивание и склеиваем
    base = re.sub(r"[^\wА-Яа-я0-9]+", "", base, flags=re.UNICODE)
    return f"#{base}" if base else ""
