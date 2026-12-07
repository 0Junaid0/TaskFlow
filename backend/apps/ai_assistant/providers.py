import json
import logging
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: int = 15,
) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_configured_llm(
    *,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any] | None, str, str]:
    """Call external LLM provider if configured via env vars.

    Returns (parsed_json_or_none, provider_name, model_name).
    Never raises on provider outage: logs a warning and returns (None, "heuristic", "built-in")
    so the caller seamlessly falls back to the deterministic DB-grounded engine.
    """
    provider = (getattr(settings, "AI_PROVIDER", "none") or "none").strip().lower()
    api_key = (getattr(settings, "AI_API_KEY", "") or "").strip()
    model = (getattr(settings, "AI_MODEL", "") or "").strip()

    if provider not in {"openai", "gemini"} or not api_key:
        return None, "heuristic", "built-in"

    try:
        if provider == "openai":
            target_model = model or "gpt-4o-mini"
            response = _post_json(
                "https://api.openai.com/v1/chat/completions",
                {
                    "model": target_model,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                },
                headers={"Authorization": f"Bearer {api_key}"},
            )
            content = response["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                return parsed, "openai", target_model

        if provider == "gemini":
            target_model = model or "gemini-2.0-flash"
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{target_model}:generateContent?key={api_key}"
            )
            response = _post_json(
                url,
                {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.2,
                    },
                },
                headers={},
            )
            text = response["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed, "gemini", target_model
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as exc:
        logger.warning(
            "AI provider '%s' failed (%s); falling back to heuristic engine.",
            provider,
            exc,
        )

    return None, "heuristic", "built-in"
