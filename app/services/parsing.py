# app/services/parsing.py
from __future__ import annotations
from app.services.openai_client import chat_json
from app.models.items import LabelItem

_LABEL_SYSTEM = (
    "Ты извлекаешь данные с фото БИРКИ одежды/обуви/аксессуаров любых брендов. "
    "Верни СТРОГО один JSON-объект без пояснений вида: "
    "{"
    "\"артикул\": str|null, "
    "\"код_цвета\": str|null, "
    "\"товар\": str|null, "
    "\"размер\": str|null, "
    "\"цена_outlet\": number|null, "
    "\"розничная_цена\": number|null, "
    "\"бренд\": str|null, "
    "\"валюта\": \"EUR\"|\"USD\"|\"GBP\"|null"
    "}. "
    "Правила: основной код модели, при наличии Vxxxx как код цвета; outlet/retail как числа; валюта, если видно."
)

async def parse_label(image_url: str) -> LabelItem:
    content = [
        {"type": "text", "text": "Извлеки поля строго по правилам."},
        {"type": "image_url", "image_url": {"url": image_url}},
    ]
    obj = await chat_json(_LABEL_SYSTEM, content) or {}
    return LabelItem.from_raw(obj)
