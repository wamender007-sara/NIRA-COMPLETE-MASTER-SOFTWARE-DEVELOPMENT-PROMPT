"""Provider-independent AI Adapter supporting Gemini, OpenAI-compatible, Ollama, and Local Extractive fallback."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("nira.ai")


def check_provider_availability() -> dict[str, Any]:
    """Inspect configured and reachable AI backends without leaking secrets."""
    settings = get_settings()
    ollama_reachable = False
    ollama_models: list[str] = []
    try:
        resp = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.5)
        if resp.status_code == 200:
            ollama_reachable = True
            ollama_models = [m.get("name", "") for m in resp.json().get("models", [])]
    except Exception:
        pass

    return {
        "default_provider": settings.default_ai_provider,
        "providers": {
            "gemini": {
                "configured": bool(settings.gemini_api_key),
                "model": settings.gemini_model,
            },
            "openai": {
                "configured": bool(settings.openai_api_key),
                "base_url": settings.openai_base_url,
                "model": settings.openai_model,
            },
            "ollama": {
                "configured": True,
                "reachable": ollama_reachable,
                "base_url": settings.ollama_base_url,
                "model": settings.ollama_model,
                "installed_models": ollama_models,
            },
            "local": {
                "configured": True,
                "reachable": True,
                "model": "nira-local-extractive-v1",
            },
        },
    }


def _call_gemini(system_prompt: str, user_prompt: str, api_key: str, model: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 2048},
    }
    resp = httpx.post(url, params={"key": api_key}, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "\n".join(p.get("text", "") for p in parts).strip()


def _call_openai_compatible(
    system_prompt: str, user_prompt: str, api_key: str, base_url: str, model: str
) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = httpx.post(url, headers=headers, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def _call_ollama(system_prompt: str, user_prompt: str, base_url: str, model: str) -> str:
    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    resp = httpx.post(url, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data.get("message", {}).get("content", "").strip()


def generate_completion(
    system_prompt: str,
    user_prompt: str,
    preferred_provider: str | None = None,
    fallback_fn=None,
) -> dict[str, Any]:
    """
    Route prompt through configured AI provider with graceful local fallback.
    Returns dict with keys: text, provider_used, model, estimated_tokens.
    """
    settings = get_settings()
    choice = (preferred_provider or settings.default_ai_provider or "auto").lower()

    order: list[str]
    if choice == "auto":
        order = ["gemini", "openai", "ollama", "local"]
    elif choice in {"gemini", "openai", "ollama", "local"}:
        order = [choice, "local"] if choice != "local" else ["local"]
    else:
        order = ["local"]

    for prov in order:
        try:
            if prov == "gemini" and settings.gemini_api_key:
                text = _call_gemini(system_prompt, user_prompt, settings.gemini_api_key, settings.gemini_model)
                return {
                    "text": text,
                    "provider_used": "gemini",
                    "model": settings.gemini_model,
                    "estimated_tokens": max(1, (len(user_prompt) + len(text)) // 4),
                }
            if prov == "openai" and settings.openai_api_key:
                text = _call_openai_compatible(
                    system_prompt, user_prompt, settings.openai_api_key, settings.openai_base_url, settings.openai_model
                )
                return {
                    "text": text,
                    "provider_used": "openai",
                    "model": settings.openai_model,
                    "estimated_tokens": max(1, (len(user_prompt) + len(text)) // 4),
                }
            if prov == "ollama":
                text = _call_ollama(system_prompt, user_prompt, settings.ollama_base_url, settings.ollama_model)
                if text:
                    return {
                        "text": text,
                        "provider_used": "ollama",
                        "model": settings.ollama_model,
                        "estimated_tokens": max(1, (len(user_prompt) + len(text)) // 4),
                    }
        except Exception as exc:
            logger.warning("AI provider '%s' unavailable or errored (%s); falling back.", prov, exc)

    # Deterministic local engine fallback
    local_text = fallback_fn() if fallback_fn else user_prompt
    return {
        "text": local_text,
        "provider_used": "local-extractive",
        "model": "nira-local-extractive-v1",
        "estimated_tokens": max(1, (len(user_prompt) + len(local_text)) // 4),
    }
