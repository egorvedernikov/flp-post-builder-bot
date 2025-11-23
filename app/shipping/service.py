from __future__ import annotations
from typing import Optional, Any

from app.core.config import settings

KW = {
    "tee": ["t-shirt", "tshirt", "tee", "футболка"],
    "shorts": ["short", "shorts", "шорты"],
    "lightknit": ["лонгслив", "longsleeve", "long sleeve", "light knit", "лёгкий свитер", "легкий свитер", "джемпер легкий"],
    "apparel": ["свитшот", "худи", "hoodie", "sweatshirt", "кофта", "толстовка", "рубашка", "shirt", "sweater"],
    "jacket": ["jacket", "куртка", "ветровка", "парка"],
    "pants": ["брюки", "штаны", "джинсы", "jeans", "chinos", "cargo"],
    "down": ["пуховик", "down", "puffer"],
    "shoes": ["кроссовки", "ботинки", "sneakers", "shoes", "boots"],
    "bag_l": ["большая сумка", "large bag", "l tote", "maxi bag"],
    "bag_m": ["средняя сумка", "medium bag", "сумка", "tote", "shoulder bag", "hobo"],
    "wallet": ["кошелёк", "кошелек", "wallet", "cardholder", "кархолдер", "портмоне"],
}

def _match(name: str, bucket: str) -> bool:
    name_l = name.lower()
    return any(k in name_l for k in KW.get(bucket, []))

def guess_shipping_eur(item: Any) -> int:
    """
    Возвращает дефолтную доставку в EUR по полям item:
    учитывает name_ru (приоритет), затем category/brand (микро-хелпы).
    """
    name = (getattr(item, "name_ru", None) or "").lower()
    cat  = (getattr(item, "category", None) or "").lower()
    brand = (getattr(item, "brand", None) or "").lower()

    # 1) по name_ru — самое точное
    if name:
        if _match(name, "wallet"):   return int(settings.DELIVERY_WALLET_EUR)
        if _match(name, "bag_l"):    return int(settings.DELIVERY_BAG_L_EUR)
        if _match(name, "bag_m"):    return int(settings.DELIVERY_BAG_M_EUR)
        if _match(name, "down"):     return int(settings.DELIVERY_DOWN_EUR)
        if _match(name, "jacket"):   return int(settings.DELIVERY_JACKET_EUR)
        if _match(name, "pants"):    return int(settings.DELIVERY_PANTS_EUR)
        if _match(name, "shoes"):    return int(settings.DELIVERY_SHOES_EUR)
        if _match(name, "tee"):      return int(settings.DELIVERY_TSHIRT_EUR)
        if _match(name, "shorts"):   return int(settings.DELIVERY_SHORTS_EUR)
        if _match(name, "lightknit"):return int(settings.DELIVERY_LIGHTKNIT_EUR)
        if _match(name, "apparel"):  return int(settings.DELIVERY_APPAREL_EUR)

    # 2) по категории — грубо
    if cat:
        if cat.startswith("shoe"):   return int(settings.DELIVERY_SHOES_EUR)
        if cat.startswith("acc"):    return int(settings.DELIVERY_BAG_M_EUR)
        if cat in ("down","outer"):  return int(settings.DELIVERY_DOWN_EUR)
        if cat in ("pants","denim"): return int(settings.DELIVERY_PANTS_EUR)
        if cat in ("jacket",):       return int(settings.DELIVERY_JACKET_EUR)
        return int(settings.DELIVERY_APPAREL_EUR)

    # 3) бренд-хелп (если вдруг name пуст)
    if "balenciaga" in brand and "shoes" in name:
        return int(settings.DELIVERY_SHOES_EUR)  # и так 45

    # 4) дефолт одежды
    return int(settings.DELIVERY_APPAREL_EUR)
