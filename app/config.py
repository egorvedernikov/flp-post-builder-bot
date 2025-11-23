from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # ——— базовое ———
    BOT_TOKEN: str = ""
    OPENAI_API_KEY: str = ""
    LOG_LEVEL: str = "INFO"
    DATA_DIR: str = "data"
    LOG_DIR: str = "logs"
    CONCURRENCY: int = 6

    # ——— курсы ———
    EX_RUB: float = 100.0         # 1 EUR = 100 RUB
    EX_USDT: float = 1.190476     # 1 EUR = 1/0.84 USDT ≈ 1.190476

    # ——— комиссия ———
    COMMISSION_PCT: float = 0.10  # 10%
    COMMISSION_MIN: float = 18.0  # €18

    # ——— доставка (€) ———
    DELIVERY_TSHIRT_EUR: int = 5
    DELIVERY_SHORTS_EUR: int = 5
    DELIVERY_LIGHTKNIT_EUR: int = 10
    DELIVERY_APPAREL_EUR: int = 15
    DELIVERY_PANTS_EUR: int = 15
    DELIVERY_JACKET_EUR: int = 15
    DELIVERY_DOWN_EUR: int = 35
    DELIVERY_SHOES_EUR: int = 45
    DELIVERY_BAG_L_EUR: int = 35
    DELIVERY_BAG_M_EUR: int = 15
    DELIVERY_WALLET_EUR: int = 5   # мелкие аксессуары (шапки/кепки/кошельки)
    DELIVERY_DOWN_VEST_EUR: int = 15  # пуховая жилетка

    # ——— пост ———
    ORDER_CONTACT: str = "@Olga_Filippovich"
    POST_LINE2_MODE: str = "retail"   # retail | promo | off
    POST_TARGET: str = ""             # @channel или числовой id
    BRAND_NAME: str = ""              # глобальный бренд для постинга
    DEFAULT_EXTRA_DISCOUNT_PCT: float = 0.0  # дефолтная доп. скидка по этикетке

    # ——— водяной знак ———
    WM_ON_DEFAULT: bool = False
    WM_TEXT_DEFAULT: str = "FLP"
    WM_TILE: bool = False
    WM_TILE_STEP: float = 0.35

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ——— удобные алиасы ———
    @property
    def tg_token(self) -> str: return self.BOT_TOKEN
    @property
    def openai_key(self) -> str: return self.OPENAI_API_KEY
    @property
    def ex_rub(self) -> float: return self.EX_RUB
    @property
    def ex_usdt(self) -> float: return self.EX_USDT
    @property
    def commission_pct(self) -> float: return self.COMMISSION_PCT
    @property
    def commission_min(self) -> float: return self.COMMISSION_MIN

    # ——— подбор доставки по категории ———
    def shipping_eur_for(self, category: str | None) -> int:
        c = (category or "apparel").lower()
        if c == "accessory_small":   # шапки/кепки/кошельки
            return int(self.DELIVERY_WALLET_EUR or 5)
        if c == "tshirt":
            return int(self.DELIVERY_TSHIRT_EUR or 5)
        if c == "shorts":
            return int(self.DELIVERY_SHORTS_EUR or 5)
        if c == "lightknit":
            return int(self.DELIVERY_LIGHTKNIT_EUR or 10)
        if c == "pants":
            return int(self.DELIVERY_PANTS_EUR or 35)
        if c == "jacket":
            return int(self.DELIVERY_JACKET_EUR or 35)
        if c == "down_vest":
            return int(self.DELIVERY_DOWN_VEST_EUR or 35)
        if c == "down":
            return int(self.DELIVERY_DOWN_EUR or 45)
        if c == "shoes":
            return int(self.DELIVERY_SHOES_EUR or 45)
        if c == "bag_l":
            return int(self.DELIVERY_BAG_L_EUR or 35)
        if c == "bag_m":
            return int(self.DELIVERY_BAG_M_EUR or 15)
        return int(self.DELIVERY_APPAREL_EUR or 15)

settings = Settings()
