"""OpenRouter settings and embedding requests shared by the local commands."""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import APIStatusError, OpenAI, OpenAIError

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://openrouter.ai/api/v1"
CHAT = "openai/gpt-4.1-mini"
EMBED = "openai/text-embedding-3-small"


def settings():
    load_dotenv(ROOT / ".env")
    if os.getenv("OPENROUTER_BASE_URL", BASE_URL).strip().rstrip("/") != BASE_URL:
        raise ValueError("Check OPENROUTER_BASE_URL. Only the OpenRouter API is supported.")
    return (os.getenv("EMBEDDING_MODEL", "").strip() or EMBED,
            os.getenv("LLM_MODEL", "").strip() or CHAT)


def connect():
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY in .env or the environment. No requests sent.")
    return OpenAI(api_key=key, base_url=BASE_URL, timeout=30, max_retries=0)


def provider_error(exc):
    if isinstance(exc, APIStatusError):
        hint = {401: "check key", 402: "check credits", 429: "rate limited"}
        return f"HTTP {exc.status_code} - {hint.get(exc.status_code, 'check provider and model')}"
    return "OpenRouter request failed. Check connectivity and provider status."


def embed(texts, model):
    try:
        with connect() as client:
            response = client.embeddings.create(model=model, input=texts, encoding_format="float")
        rows = sorted(response.data or [], key=lambda item: item.index)
        if [item.index for item in rows] != list(range(len(texts))):
            raise ValueError("Incomplete or duplicate embedding results.")
        return [item.embedding for item in rows]
    except OpenAIError as exc:
        raise ValueError(provider_error(exc)) from None
    except (AttributeError, TypeError):
        raise ValueError("Invalid embedding response.") from None
