# app/core/db.py
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import settings

# Engine / Session / Base
engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def _sqlite_has_table(conn, name: str) -> bool:
    row = conn.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=:n",
        {"n": name},
    ).fetchone()
    return bool(row)


def _ensure_sqlite_items_columns() -> None:
    """Мягко добавляем недостающие колонки в items (только для SQLite)."""
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.connect() as con:
        if not _sqlite_has_table(con, "items"):
            return
        cols = {row[1] for row in con.exec_driver_sql("PRAGMA table_info(items)").fetchall()}

        def add(coldef: str) -> None:
            con.exec_driver_sql(coldef)

        # снапшоты и опции поста
        if "final_price_eur" not in cols:      add("ALTER TABLE items ADD COLUMN final_price_eur INTEGER")
        if "client_price_eur" not in cols:     add("ALTER TABLE items ADD COLUMN client_price_eur INTEGER")
        if "shipping_eur" not in cols:         add("ALTER TABLE items ADD COLUMN shipping_eur INTEGER")
        if "commission_pct" not in cols:       add("ALTER TABLE items ADD COLUMN commission_pct FLOAT")
        if "commission_min" not in cols:       add("ALTER TABLE items ADD COLUMN commission_min FLOAT")

        # цвета/имена
        if "color_name_label" not in cols:     add("ALTER TABLE items ADD COLUMN color_name_label VARCHAR(120)")
        if "color_name_ai" not in cols:        add("ALTER TABLE items ADD COLUMN color_name_ai VARCHAR(120)")
        if "name_ru" not in cols:              add("ALTER TABLE items ADD COLUMN name_ru VARCHAR(255)")

        # прочее операционное
        if "sizes_text" not in cols:           add("ALTER TABLE items ADD COLUMN sizes_text VARCHAR(255)")
        if "category" not in cols:             add("ALTER TABLE items ADD COLUMN category VARCHAR(32)")
        if "preset_id" not in cols:            add("ALTER TABLE items ADD COLUMN preset_id INTEGER")
        if "channel_id" not in cols:           add("ALTER TABLE items ADD COLUMN channel_id INTEGER")
        if "chat_id" not in cols:              add("ALTER TABLE items ADD COLUMN chat_id VARCHAR(64)")
        if "user_id" not in cols:              add("ALTER TABLE items ADD COLUMN user_id VARCHAR(64)")
        if "published_at" not in cols:         add("ALTER TABLE items ADD COLUMN published_at DATETIME")
        if "published_message_id" not in cols: add("ALTER TABLE items ADD COLUMN published_message_id VARCHAR(64)")
        if "status" not in cols:               add("ALTER TABLE items ADD COLUMN status VARCHAR(16) DEFAULT 'draft'")


def init_db() -> None:
    """Создаём таблицы и мягко дополняем недостающие колонки (SQLite)."""
    import app.models  # noqa: F401  — важно для регистрации моделей

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_items_columns()
