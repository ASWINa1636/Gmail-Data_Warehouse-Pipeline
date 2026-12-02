"""LLM provider switch for Ask My Inbox (local Ollama default, optional Anthropic)."""
import logging
import httpx

from src.rag.settings import get_settings

logger = logging.getLogger("rag.llm")


class LLMError(RuntimeError):
    """Raised when the configured LLM provider is unavailable, misconfigured, or times out."""


def generate_chat_reply(system_prompt: str, user_prompt: str) -> str:
    """Send a system + user prompt to the configured LLM provider and return the assistant text."""
    cfg = get_settings()
    provider = cfg.llm_provider

    if provider == "ollama":
        return _call_ollama(
            base_url=cfg.ollama_base_url,
            model=cfg.ollama_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            timeout=cfg.llm_timeout,
        )
    if provider == "anthropic":
        return _call_anthropic(
            api_key=cfg.anthropic_api_key,
            model=cfg.anthropic_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            timeout=cfg.llm_timeout,
        )

    raise LLMError(f"Unsupported LLM_PROVIDER '{provider}'. Expected 'ollama' or 'anthropic'.")


def _call_ollama(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: float,
) -> str:
    url = f"{base_url}/api/chat"
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.TimeoutException as exc:
        raise LLMError(f"Ollama timed out after {timeout}s at {url}.") from exc
    except httpx.ConnectError as exc:
        raise LLMError(f"Cannot reach Ollama at {base_url}. Is 'ollama serve' running?") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:200] if exc.response is not None else str(exc)
        raise LLMError(f"Ollama returned HTTP {exc.response.status_code}: {detail}") from exc
    except Exception as exc:
        raise LLMError(f"Ollama request failed: {exc}") from exc

    content = (data.get("message") or {}).get("content", "").strip()
    if not content:
        raise LLMError("Ollama returned an empty response.")
    return content


def _call_anthropic(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: float,
) -> str:
    if not api_key or not api_key.strip():
        raise LLMError("ANTHROPIC_API_KEY is missing. Set it in .env or switch LLM_PROVIDER=ollama.")

    try:
        import anthropic
    except ImportError as exc:
        raise LLMError("The 'anthropic' package is not installed. Run: pip install anthropic") from exc

    try:
        client = anthropic.Anthropic(api_key=api_key.strip(), timeout=timeout)
        message = client.messages.create(
            model=model,
            max_tokens=512,
            temperature=0.1,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
    except Exception as exc:
        raise LLMError(f"Anthropic request failed: {exc}") from exc

    parts = [getattr(block, "text", "") for block in getattr(message, "content", [])]
    content = "".join(parts).strip()
    if not content:
        raise LLMError("Anthropic returned an empty response.")
    return content
