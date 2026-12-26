"""Native Anthropic Claude provider for AI event processing.

Claude is the first-choice native model; AIProcessor falls back to native Gemini
when no Anthropic key is configured or a call fails. The local-AI gateway
(ai_router) still takes precedence over both when AI_API_KEY is set.
"""

import logging
import os
from pathlib import Path

# Shortening names and picking an event type is light work, so use Haiku.
DEFAULT_CLAUDE_MODEL = "claude-haiku-5-5"

# Room for a batch of a full season's events (about 40 tokens per event).
MAX_TOKENS = 4096
# Per attempt, with one retry. Bounded so that Claude plus the Gemini fallback
# still finish well inside the Home Assistant "offline" alert's 10 minutes.
MAX_TIMEOUT = 45.0


def get_api_key() -> str | None:
    """Anthropic key from ANTHROPIC_API_KEY, else the file ANTHROPIC_API_KEY_FILE.

    The file is read on each use, so a new key needs no restart.
    """
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key
    path = os.environ.get("ANTHROPIC_API_KEY_FILE", "").strip()
    if not path:
        return None
    try:
        return Path(path).read_text(encoding="utf-8").strip() or None
    except OSError as exc:
        logging.warning("cannot read ANTHROPIC_API_KEY_FILE: %s", exc)
        return None


def claude_available() -> bool:
    """True when the anthropic SDK is importable."""
    try:
        import anthropic  # noqa: F401

        return True
    except Exception:
        return False


def generate_with_claude(
    prompt: str,
    api_key: str,
    model: str | None = None,
    timeout: float = MAX_TIMEOUT,
) -> str:
    """Run a single text completion through Claude and return its text.

    Raises on any API error, and on an empty or cut-off answer, so the caller
    can fall back instead of caching a partial result.
    """
    import anthropic

    client = anthropic.Anthropic(
        api_key=api_key, timeout=min(timeout, MAX_TIMEOUT), max_retries=1
    )
    message = client.messages.create(
        model=model or DEFAULT_CLAUDE_MODEL,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    if message.stop_reason == "max_tokens":
        raise RuntimeError("Claude answer was cut off at max_tokens")
    parts = [b.text for b in message.content if getattr(b, "type", None) == "text"]
    text = "".join(parts).strip()
    if not text:
        raise RuntimeError("Claude returned no text")
    return text
