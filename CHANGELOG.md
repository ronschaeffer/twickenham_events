# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.2] - 2026-12-26

### Changed
- Concerts now show a microphone (🎤, `mdi:microphone-variant`) instead of a
  musical note.

## [0.4.1] - 2026-12-26

### Fixed
- The AI prompts now say the events are at Twickenham, so fixtures such as
  "Army v Navy" are classed as rugby.

## [0.4.0] - 2026-12-26

### Changed
- Claude (Haiku 5.5) is now the first choice for event names and types, with
  Gemini as the fallback for any Claude error. The `anthropic` library is now in
  the image; without it the earlier Claude support never ran.

### Added
- `ANTHROPIC_API_KEY_FILE`: read the Anthropic key from a file.

### Fixed
- Claude answers were capped at 256 tokens, too short for a full event list. A
  cut-off or empty answer now falls back to Gemini instead of being cached.

## [0.3.10] - 2026-12-26

### Fixed
- The service could stay "offline" for 20+ minutes after a restart while it
  waited for Gemini. Gemini calls now time out (240 s for the batch, 30 s for a
  single event), and a timeout or quota error stops further AI calls for the
  back-off period instead of trying every event in turn.
- The AI name cache now works across restarts. Its key used Python's per-process
  salted `hash()`, so every restart repeated the AI call.
- The AI name cache honours `ai_processor.shortening.cache_dir`, so it can live
  on a mounted volume. It was written inside the installed package's folder.

## [0.3.9] - 2026-11-22

### Fixed
- MQTT discovery templates no longer read missing JSON keys. "Last Run" used
  `default(value_json.last_updated)`, which made Home Assistant log a template
  warning on every status message; the fallback templates now use
  `value_json.get(key, fallback)` with the same results.

## [0.3.8] - 2026-11-19

### Fixed
- Scraper found no events after Richmond Council dropped the
  "Events at Twickenham Stadium" table caption. Tables are now also matched
  by their Date/Fixture header row.
- Multi-day rows such as "Friday 27, Saturday 28 and Sunday 29 November 2026"
  are split into one event per day, each with its own kick-off times
  (previously "Could not parse date" and the row was dropped).

## [0.3.7] - 2026-04-08

### Fixed
- Lint cleanup: ruff format on `src/twickenham_events/__main__.py` and
  `src/twickenham_events/web/twickenham_server.py`. The 0.3.6 health-tracker
  commit didn't run `make ci-check` before pushing — same lint slip as the
  flights v0.5.0 commit.

## [0.3.6] - 2026-04-07

### Added
- MQTT-aware healthcheck via `ha_mqtt_publisher` v0.4.0's shared `HealthTracker`.
  The container now exposes `GET /health/mqtt` and the Docker HEALTHCHECK
  probes that endpoint instead of the old `/health`. Returns 503 when the
  publisher is disconnected from the broker or when no successful publish has
  happened within the staleness window.
- New `TwickenhamWebServer.attach_health_router(tracker)` method that strips
  any `/health*` routes inherited from `BaseFileServer` and splices the shared
  router routes in at the front of the inner FastAPI app.
- `cmd_service` now creates a `HealthTracker(max_publish_age_seconds=max(900, interval*1.5))`
  and populates it from the existing `on_connect` callback (with a new
  `on_disconnect` callback) and from `run_cycle` after each successful
  `publish_events()`. The publisher uses raw `paho.mqtt.Client` directly,
  which is why we don't use `HealthTracker.attach()`.

### Changed
- Bumped `ha-mqtt-publisher` to `>=0.4.0`.
- Dockerfile `HEALTHCHECK` switched from `/health` (with a `os.kill(1, 0)`
  fallback) to `/health/mqtt` with explicit 200 status assertion.

### Why
Addresses the failure mode observed on 2026-04-07 where the EMQX broker
crash-looped for hours and `twickenham_events` kept restarting silently
because the only watchdog (`automation.twickenham_events_health_alert`)
depended on `sensor.twickenham_events_status` — which was itself
`unavailable` when the publisher could not reach the broker, so the
trigger could never fire.

## [0.3.0] - 2026-03-31

### Changed
- Version bump to 0.3.0
