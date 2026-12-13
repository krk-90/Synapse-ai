"""Lightweight async LLM client supporting Groq (OpenAI-compatible) with safe JSON parsing."""

import json
import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


async def chat_json(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.2,
    timeout_seconds: float = 20.0,
) -> dict[str, Any] | None:
    """Call configured LLM provider (Groq) and parse JSON response, or return None on failure."""
    settings = get_settings()
    if not settings.groq_api_key:
        return None

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.groq_model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        raw_content = data["choices"][0]["message"]["content"]
        return json.loads(raw_content)
    except Exception as exc:
        logger.warning("LLM JSON call failed (falling back deterministically): %s", exc)
        return None
