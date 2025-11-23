from __future__ import annotations
from typing import Dict
from app.services.openai_client import chat_json
from app.core.config import settings
from app.utils.text import strip_brand_from_name

_SYSTEM = (
    "По фото ТОВАРА определи короткое русское имя (максимум 2 слова) и точную категорию доставки. "
    "Верни СТРОГО JSON без пояснений:\n"
    '{ "name_ru": str, "category": str }\n'
    "name_ru — по-русски и предельно точно: «Пуховая жилетка», «Пуховик», «Худи», "
    "«Свитшот», «Футболка», «Кепка», «Шапка», «Кошелёк», «Сумка», «Кроссовки», «Куртка», «Джинсы», «Рубашка», «Шорты».\n"
    "category ∈ { 'accessory_small','tshirt','shorts','lightknit','apparel','pants','jacket','down','down_vest','shoes','bag_m','bag_l' }.\n"
    "Если это безрукавное пуховое изделие — обязательно 'down_vest'. "
    "Шапки/кепки/кошельки — 'accessory_small'. "
    "Не включай бренд и слова-предлоги («с/со/от/by/x/×») в name_ru."
)

async def classify_product(image_url: str) -> Dict[str, str]:
    content = [
        {"type": "text", "text": "Определи name_ru и category."},
        {"type": "image_url", "image_url": {"url": image_url}},
    ]
    obj = await chat_json(_SYSTEM, content) or {}
    raw_name = (obj.get("name_ru") or "Товар").strip()
    # чистим от бренда/соединителей (бренд берём из глобальных настроек)
    name_ru = strip_brand_from_name(raw_name, settings.BRAND_NAME)

    category = (obj.get("category") or "apparel").strip().lower()
    allowed = {
        "accessory_small","tshirt","shorts","lightknit","apparel",
        "pants","jacket","down","down_vest","shoes","bag_m","bag_l"
    }
    if category not in allowed:
        category = "apparel"

    return {"name_ru": name_ru or "Товар", "category": category}
