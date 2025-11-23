# app/ai/vision.py
from __future__ import annotations

import asyncio
import base64
import json
import logging
from typing import Any, Dict, List, Literal, Optional, Union

from openai import OpenAI

from app.core.config import settings
from app.prompts import CLASSIFY_SYSTEM, LABEL_SYSTEM, CAPTION_SYSTEM_RU

log = logging.getLogger(__name__)


def _json_from_text(raw: str) -> Union[dict, list]:
    """
    Аккуратно вырезает JSON-объект/массив из ответа модели.
    Поддерживает: чистый JSON, JSON в «болтушке», массив/объект.
    """
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("empty response")

    if raw[0] in "{[":
        return json.loads(raw)

    l, r = raw.find("{"), raw.rfind("}")
    la, ra = raw.find("["), raw.rfind("]")
    if la != -1 and ra != -1 and (l == -1 or la < l):
        return json.loads(raw[la : ra + 1])
    if l != -1 and r != -1:
        return json.loads(raw[l : r + 1])

    raise ValueError("no json found")


def _to_data_url(img: bytes, mime_hint: str | None = None) -> str:
    """
    Делает data:URL для chat.completions (vision).
    По умолчанию считаем JPEG; если нужно — передай mime_hint="image/png".
    """
    mime = mime_hint or "image/jpeg"
    b64 = base64.b64encode(img).decode("ascii")
    return f"data:{mime};base64,{b64}"


class Vision:
    """
    Тонкая обёртка вокруг OpenAI Chat Completions (gpt-4o-mini) для vision-задач.
    Все методы синхронные; при необходимости вызывать из async-хэндлеров — оберни через asyncio.to_thread.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-mini"):
        self.client = OpenAI(api_key=(api_key or settings.openai_api_key or settings.openai_key or ""))
        self.model = model

    # ------------- низкоуровневый вызов -------------
    def _chat_json(self, system: str, content: List[Dict[str, Any]], *, max_tokens: int = 2000) -> Union[dict, list, None]:
        """
        Делает 3 попытки получить и распарсить JSON.
        content: [{"type":"text","text":...}, {"type":"image_url","image_url":{"url": ...}}]
        """
        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    temperature=0,
                    max_tokens=max_tokens,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": content},
                    ],
                )
                raw = (resp.choices[0].message.content or "").strip()
                return _json_from_text(raw)
            except Exception as e:
                last_err = e
                log.warning("Vision._chat_json attempt %d failed: %s", attempt + 1, e)
                # небольшая ступенчатая пауза
                try:
                    asyncio.sleep(0.0)  # если вызвали в sync-коде — просто no-op
                except Exception:
                    pass
        if last_err:
            log.error("Vision._chat_json failed: %s", last_err)
        return None

    # ------------- публичные методы (BYTES) -------------
    def classify_kind_from_bytes(self, img: bytes, *, mime_hint: Optional[str] = None) -> Literal["label", "product"]:
        """
        Вернёт 'label' (этикетка) или 'product' (товар) по одному кадру.
        """
        data_url = _to_data_url(img, mime_hint)
        content = [
            {"type": "text", "text": "Определи тип изображения."},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
        obj = self._chat_json(CLASSIFY_SYSTEM, content) or {}
        kind = (obj.get("kind") if isinstance(obj, dict) else None) or "product"
        return "label" if kind == "label" else "product"

    def extract_from_bytes(self, img: bytes, *, mime_hint: Optional[str] = None) -> Dict[str, Any]:
        """
        Распознаёт бирку (ЛЮБОГО бренда) и возвращает dict под LabelItem.from_raw(...).
        Ключи: артикул, код_цвета, товар, размер, цена_outlet, цена_retail, валюта
        """
        data_url = _to_data_url(img, mime_hint)
        content = [
            {"type": "text", "text": "Извлеки ключевые поля этикетки."},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
        obj = self._chat_json(LABEL_SYSTEM, content) or {}
        if not isinstance(obj, dict):
            obj = {}
        # нормализуем ключи на всякий случай
        safe = {
            "артикул": obj.get("артикул"),
            "код_цвета": obj.get("код_цвета"),
            "товар": obj.get("товар"),
            "размер": obj.get("размер"),
            "цена_outlet": obj.get("цена_outlet"),
            "цена_retail": obj.get("цена_retail"),
            "валюта": (obj.get("валюта") or "EUR"),
        }
        return safe

    def caption_ru_from_bytes(self, img: bytes, *, mime_hint: Optional[str] = None) -> str:
        """
        Даёт короткое русское название по фото товара. Возвращает строку (1–3 слова).
        """
        data_url = _to_data_url(img, mime_hint)
        content = [
            {"type": "text", "text": "Дай короткое русское название."},
            {"type": "image_url", "image_url": {"url": data_url}},
        ]
        obj = self._chat_json(CAPTION_SYSTEM_RU, content) or {}
        if isinstance(obj, dict):
            name = (obj.get("name_ru") or "").strip()
            return name or ""
        return ""

    # ------------- публичные методы (URL) -------------
    def classify_kind_from_url(self, image_url: str) -> Literal["label", "product"]:
        content = [
            {"type": "text", "text": "Определи тип изображения."},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]
        obj = self._chat_json(CLASSIFY_SYSTEM, content) or {}
        kind = (obj.get("kind") if isinstance(obj, dict) else None) or "product"
        return "label" if kind == "label" else "product"

    def extract_from_url(self, image_url: str) -> Dict[str, Any]:
        content = [
            {"type": "text", "text": "Извлеки ключевые поля этикетки."},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]
        obj = self._chat_json(LABEL_SYSTEM, content) or {}
        if not isinstance(obj, dict):
            obj = {}
        return {
            "артикул": obj.get("артикул"),
            "код_цвета": obj.get("код_цвета"),
            "товар": obj.get("товар"),
            "размер": obj.get("размер"),
            "цена_outlet": obj.get("цена_outlet"),
            "цена_retail": obj.get("цена_retail"),
            "валюта": (obj.get("валюта") or "EUR"),
        }

    def caption_ru_from_url(self, image_url: str) -> str:
        content = [
            {"type": "text", "text": "Дай короткое русское название."},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]
        obj = self._chat_json(CAPTION_SYSTEM_RU, content) or {}
        if isinstance(obj, dict):
            name = (obj.get("name_ru") or "").strip()
            return name or ""
        return ""
