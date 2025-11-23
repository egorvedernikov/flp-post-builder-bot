# app/services/openai_client.py
from __future__ import annotations

import asyncio
import json
import logging
import sys

from openai import AsyncOpenAI
from app.core.config import settings

log = logging.getLogger(__name__)

_CLIENT: AsyncOpenAI | None = None

def _get_api_key() -> str:
    for k in ("OPENAI_API_KEY", "openai_api_key", "openai_key"):
        v = getattr(settings, k, "") or ""
        if v:
            return v
    return ""

def _get_client() -> AsyncOpenAI:
    global _CLIENT
    if _CLIENT is not None:
        return _CLIENT

    api_key = _get_api_key()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY пуст — пропиши в .env")

    # Диагностика версий (попадает в логи при первом обращении)
    try:
        import openai, httpx, httpcore, anyio
        log.info(
            "OpenAI init | python=%s openai=%s httpx=%s httpcore=%s anyio=%s",
            sys.version.split()[0],
            getattr(openai, "__version__", "?"),
            getattr(httpx, "__version__", "?"),
            getattr(httpcore, "__version__", "?"),
            getattr(anyio, "__version__", "?"),
        )
    except Exception as e:
        log.warning("Version probe failed: %s", e)

    _CLIENT = AsyncOpenAI(api_key=api_key)
    return _CLIENT


async def chat_json(system: str, content) -> dict | list | None:
    """
    Универсальный вызов GPT для JSON-ответов.
    content: строка или [{type:'text'|'image_url', ...}, ...]
    """
    for attempt in range(3):
        try:
            client = _get_client()
            resp = await client.chat.completions.create(
                model="gpt-4o-mini",
                temperature=0,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": content},
                ],
            )
            raw = (resp.choices[0].message.content or "").strip()

            if not (raw.startswith("{") or raw.startswith("[")):
                l = raw.find("["); r = raw.rfind("]")
                if l != -1 and r != -1 and r > l:
                    raw = raw[l:r+1]
                else:
                    l = raw.find("{"); r = raw.rfind("}")
                    if l != -1 and r != -1 and r > l:
                        raw = raw[l:r+1]

            return json.loads(raw)
        except Exception as e:
            log.warning("chat_json attempt %s failed: %s", attempt + 1, e)
            await asyncio.sleep(1.2 * (attempt + 1))
    return None
