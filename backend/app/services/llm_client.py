"""
Provider-agnostic LLM text completion helper.

Supports:
  - "anthropic": Claude via the anthropic SDK
  - "openai": OpenAI or any OpenAI-compatible endpoint (base_url overridable)

Callers pass a plain prompt string and get back the raw text response.
Raises on failure; callers decide whether to fall back to heuristics.
"""
from .. import models
from .. import llm_defaults as d


def complete(settings: models.AppSettings, prompt: str, max_tokens: int = 1500) -> str:
    provider = (settings.provider or "").lower()

    if provider == "anthropic":
        from anthropic import Anthropic

        client = Anthropic(api_key=settings.api_key)
        model = settings.model or d.DEFAULT_ANTHROPIC_MODEL
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    if provider == "openai":
        from openai import OpenAI

        base_url = settings.base_url or d.DEFAULT_OPENAI_BASE_URL
        client = OpenAI(api_key=settings.api_key, base_url=base_url)
        model = settings.model or d.DEFAULT_OPENAI_MODEL
        response = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return (response.choices[0].message.content or "").strip()

    if provider == "ollama":
        # Local Ollama exposes an OpenAI-compatible API and needs no real key.
        from openai import OpenAI

        base_url = settings.base_url or d.DEFAULT_OLLAMA_BASE_URL
        client = OpenAI(api_key=settings.api_key or "ollama", base_url=base_url)
        model = settings.model or d.DEFAULT_OLLAMA_MODEL
        response = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return (response.choices[0].message.content or "").strip()

    raise ValueError(f"LLM provider '{settings.provider}' is not enabled/supported")


def test_connection(settings: models.AppSettings) -> dict:
    """Fire a tiny prompt to confirm credentials/model work."""
    try:
        text = complete(settings, "Reply with the single word: OK", max_tokens=10)
        return {"ok": True, "message": f"Connected. Model replied: {text[:60]}"}
    except Exception as e:  # noqa: BLE001 - surface any provider error to the UI
        return {"ok": False, "message": str(e)}


def list_ollama_models(base_url: str = "") -> dict:
    """
    Return the models installed on a local Ollama server.

    Uses Ollama's native REST API (GET /api/tags). Accepts either the OpenAI-style
    base URL (".../v1") or the root host — the "/v1" suffix is stripped for /api/tags.
    """
    import httpx

    root = (base_url or d.DEFAULT_OLLAMA_BASE_URL).rstrip("/")
    if root.endswith("/v1"):
        root = root[: -len("/v1")]

    try:
        resp = httpx.get(f"{root}/api/tags", timeout=5.0)
        resp.raise_for_status()
        data = resp.json()
        models_list = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        return {"ok": True, "models": models_list, "message": ""}
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "models": [],
            "message": f"Could not reach Ollama at {root}. Is it running? ({e})",
        }
