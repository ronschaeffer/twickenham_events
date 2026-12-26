"""Restart-proof AI cache, and a slow or failing AI must not stall a cycle."""

import os
import subprocess
import sys

import pytest

from twickenham_events import ai_processor as ap
from twickenham_events.ai_processor import AIProcessor

EVENTS = ["England v France", "Premiership Final", "Army v Navy"]


class DotConfig:
    def __init__(self, data):
        self._data = data

    def get(self, key, default=None):
        cur = self._data
        for part in key.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return default
        return cur


class FakeGenAI:
    def __init__(self, error):
        self.error = error
        self.timeouts = []

    def configure(self, **_):
        return None

    def GenerativeModel(self, *_a, **_k):
        return self

    def generate_content(self, _prompt, request_options=None):
        self.timeouts.append((request_options or {}).get("timeout"))
        raise RuntimeError(self.error)


@pytest.fixture
def config(tmp_path):
    return DotConfig(
        {
            "ai_processor": {
                "api_key": "test_key",
                "shortening": {
                    "enabled": True,
                    "cache_enabled": True,
                    "cache_dir": str(tmp_path / "cache"),
                },
                "type_detection": {
                    "enabled": True,
                    "cache_enabled": True,
                    "cache_dir": str(tmp_path / "cache"),
                },
            }
        }
    )


@pytest.fixture(autouse=True)
def _native_only(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY_FILE", raising=False)
    monkeypatch.setattr("time.sleep", lambda _s: None)


def test_batch_key_is_the_same_in_every_process():
    code = (
        "from twickenham_events.ai_processor import AIProcessor;"
        f"print(AIProcessor._batch_cache_key({EVENTS!r}))"
    )
    keys = {
        subprocess.run(
            [sys.executable, "-c", code],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        for seed in ("1", "2")
    }
    assert keys == {AIProcessor._batch_cache_key(list(reversed(EVENTS)))}


def test_name_cache_survives_in_configured_dir(config, tmp_path):
    first = AIProcessor(config)
    results = {n: {"short_name": n} for n in EVENTS}
    first.cache[first._batch_cache_key(EVENTS)] = {"results": results}
    first._save_cache()

    assert (tmp_path / "cache" / "event_name_cache.json").exists()
    assert AIProcessor(config)._get_batch_ai_info_impl(EVENTS) == results


@pytest.mark.parametrize("error", ["504 Deadline Exceeded", "429 quota exceeded"])
def test_one_failed_call_stops_further_ai_calls(config, monkeypatch, error):
    fake = FakeGenAI(error)
    monkeypatch.setattr(ap, "genai", fake)
    monkeypatch.setattr(ap, "GENAI_AVAILABLE", True)

    batch = AIProcessor(config)._get_batch_ai_info_impl(EVENTS)
    assert fake.timeouts == [ap.DEFAULT_BATCH_TIMEOUT]
    assert not any(r["had_error"] for r in batch.values())
    assert batch["England v France"]["event_type"] == "rugby"
    assert batch["Premiership Final"]["event_type"] == "trophy"

    fake.timeouts.clear()
    single = AIProcessor(config)
    for name in EVENTS:
        single.get_event_type_and_icons(name)
    assert fake.timeouts == [ap.DEFAULT_SINGLE_TIMEOUT]


def test_prompt_gives_the_venue(config):
    prompt = AIProcessor(config)._build_batch_prompt(EVENTS, 25, True)
    assert ap.VENUE_HINT in prompt
