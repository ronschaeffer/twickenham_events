"""Claude provider: key sources, call settings and incomplete answers."""

import sys
import types

import pytest

from twickenham_events import claude_provider as cp


@pytest.fixture
def fake_sdk(monkeypatch):
    seen = {}
    reply = types.SimpleNamespace(
        stop_reason="end_turn",
        content=[types.SimpleNamespace(type="text", text=" ENG v FRA ")],
    )

    class Anthropic:
        def __init__(self, **kwargs):
            seen["client"] = kwargs
            self.messages = types.SimpleNamespace(create=self._create)

        def _create(self, **kwargs):
            seen["call"] = kwargs
            return reply

    monkeypatch.setitem(
        sys.modules, "anthropic", types.SimpleNamespace(Anthropic=Anthropic)
    )
    return seen, reply


def test_key_from_file_and_env_wins(monkeypatch, tmp_path):
    key_file = tmp_path / "key"
    key_file.write_text("from-file\n")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY_FILE", str(key_file))
    assert cp.get_api_key() == "from-file"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-env")
    assert cp.get_api_key() == "from-env"


def test_missing_key_file_means_no_key(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY_FILE", str(tmp_path / "nope"))
    assert cp.get_api_key() is None


def test_call_is_bounded(fake_sdk):
    seen, _ = fake_sdk
    assert cp.generate_with_claude("p", "k", timeout=240) == "ENG v FRA"
    assert seen["client"] == {"api_key": "k", "timeout": 45.0, "max_retries": 1}
    assert seen["call"]["model"] == cp.DEFAULT_CLAUDE_MODEL
    assert seen["call"]["max_tokens"] == cp.MAX_TOKENS


def test_cut_off_or_empty_answer_raises(fake_sdk):
    _, reply = fake_sdk
    reply.stop_reason = "max_tokens"
    with pytest.raises(RuntimeError, match="cut off"):
        cp.generate_with_claude("p", "k")
    reply.stop_reason = "end_turn"
    reply.content = []
    with pytest.raises(RuntimeError, match="no text"):
        cp.generate_with_claude("p", "k")
