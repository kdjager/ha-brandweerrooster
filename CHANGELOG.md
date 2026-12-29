# Changelog

All notable changes to **Brandweerrooster / FireServiceRota for Home Assistant** are documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

## [1.1.0] - 2026-12-29

Feature and Quality Scale release adding station announcements, native `EventEntity` support, declarative icons, translated exceptions, strict static typing, and automated CI testing.

### Added
- **Station announcements (`GET /announcements`)**: Added `announcements.py` parser (HTML-to-plain-text cleanup, trashed/future/expired filtering, safe URL normalization, and aggregate poll vote counts without voter PII), `sensor.latest_announcement` (latest subject + up to 10 recent announcements in size-bounded attributes), and the bundled `custom:brandweerrooster-announcements-card` Lovelace widget with visual editor.
- **Native `EventEntity` (`event.incident_alert`)**: Added `event.py` recording deduplicated incoming alerts with `prio1`, `prio2`, `prio3`, and `incident_alert` event types for Logbook history and native state-based triggers.
- **Declarative `icons.json`**: Moved all entity, state, and service icons into `icons.json` (Home Assistant Gold Quality Scale).
- **Translated exceptions (EN / NL)**: Added 27 localized `exceptions` entries in `strings.json`, `translations/en.json`, and `translations/nl.json`, migrating all Home Assistant exception raises to `translation_domain=DOMAIN` and `translation_key` (Gold Quality Scale).
- **Stale dynamic sensor cleanup**: Automatically removes deleted availability requirement and skill sensors from the Entity Registry while protecting existing entities against transient API errors.
- **Wide brand logos**: Added local light and dark landscape logos (`brand/logo.png`, `brand/logo@2x.png`, `brand/dark_logo.png`, `brand/dark_logo@2x.png`).
- **Static typing & CI automation**: Added `py.typed`, strict `[tool.mypy]` configuration (`mypy==2.5.0`), `./scripts/typecheck`, `.github/workflows/test.yml` (mypy + pytest with >= 95% coverage enforcement), Frontend JS syntax and custom-element verification in `.github/workflows/lint.yml`, weekly grouped Dependabot updates (`.github/dependabot.yml`), and `SECURITY.md`.

### Changed
- **Explicit `PARALLEL_UPDATES`**: Declared `PARALLEL_UPDATES = 0` on coordinator-backed platforms (`binary_sensor`, `calendar`, `event`, `sensor`) and `PARALLEL_UPDATES = 1` on action platforms (`button`, `datetime`).
- **Diagnostic categorization**: Marked `sensor.station_location` as `EntityCategory.DIAGNOSTIC`.
- **Non-blocking frontend check**: Offloaded `CARD_FILE_PATH.is_file()` in `frontend.py` to `hass.async_add_executor_job`.
- **Marketplace README polish**: Wrapped GitHub-only badges and installation steps in `ha-marketplace:exclude` markers.
- **Expanded test suite**: Grew from 148 tests (92%) to 220 tests (98.5% coverage), adding `tests/test_api.py`, `tests/test_announcements.py`, `tests/test_event.py`, and `tests/test_translations.py`.

### Fixed
- **Blueprint cache reset on language change**: Properly `await`ed `async_reset_cache()` in `blueprints.py` so Home Assistant immediately refreshes localized blueprints when the language changes (caught by `mypy`).

## [1.0.0] - 2026-12-21

Initial stable release for the **Home Assistant Marketplace** (HACS).

### Added
- **Multi-host support**: Full support for both **Brandweerrooster** (`www.brandweerrooster.nl`) and **FireServiceRota** (`www.fireservicerota.co.uk`), including coexistence in the same Home Assistant instance and dynamic device branding.
- **UI setup, Options, Re-auth & Reconfigure**: Guided config flow with multi-station selection, `alert_filter` (`all_station_alerts` / `alerted_only`) and `scan_interval` (1–60 min) options, native credential re-authentication, and reconfigure flow.
- **Real-time ActionCable WebSocket alerts**: Live push alerts on `IncidentNotificationsChannel` with strict `incident_id` deduplication, descendant group matching, and REST detail enrichment.
- **Entities**:
  - `binary_sensor.active_alert` with exact expiry timer and dynamic alert SVG map badge.
  - `sensor.availability`, `sensor.latest_incident` (full address, GPS, haversine distance, tasks, radio channels, TTS URL, response status), and `sensor.station_location`.
  - Dynamic `availability_requirement_<id>` and `availability_requirement_<id>_skill_<skill_id>` ENUM sensors with per-skill staffing and resolved available user names.
  - `datetime.availability_from` / `availability_to` range pickers (`RestoreEntity`).
  - `button.mark_available`, `mark_unavailable`, `clear_availability_exception`, and active-alert-only `confirm_incident_response` / `decline_incident_response`.
  - `calendar.duties` and `calendar.availability_calendar` with 14-day lookahead and 60s cached range queries.
- **Services & Automations**:
  - `brandweerrooster.set_availability`
  - `brandweerrooster.respond_to_incident`
  - `brandweerrooster.play_incident_tts`
  - `brandweerrooster.get_incident_stats` (`SupportsResponse.ONLY`, paginated with 30s per-page timeout, retry, partial fallback, and 5-minute cache)
  - `brandweerrooster_incident` bus event and `incident_alert` device trigger with vehicle/task filtering.
- **5 bundled custom Lovelace cards** (auto-registered with visual editors and EN/NL localization):
  - `custom:brandweerrooster-card`
  - `custom:brandweerrooster-alert-card`
  - `custom:brandweerrooster-map-card` (standard `ha-map` with station/incident SVG markers and OSRM route)
  - `custom:brandweerrooster-station-availability-card` (mobile-friendly pill selector, per-skill staffing, and user names)
  - `custom:brandweerrooster-incident-stats-card` (split-flap departure board counters with editor-configured period)
- **4 bundled automation blueprints** (auto-installed and live-localized between English and Dutch on `EVENT_CORE_CONFIG_UPDATE`).
- **Dynamic native SVG map markers** (`/api/brandweerrooster/marker/{kind}/{entry_id}.svg`).
- **Repair issues & fix flows** (EN/NL) for `websocket_disconnected`, `api_rate_limited`, `api_communication_error`, and `station_missing_coordinates`, plus automatic unload/removal cleanup.
- **Privacy-safe Diagnostics download** redacting credentials, tokens, PII, addresses, GPS coordinates, media URLs, and member lists.
- **Local combined light/dark brand icons** (`icon.png`, `icon@2x.png`, `dark_icon.png`, `dark_icon@2x.png`).
- **Full documentation suite** under `docs/`.
- **148 automated tests** covering config flows, API client, WebSocket, coordinator, sensors, binary sensors, buttons, datetimes, calendars, device triggers, TTS, blueprints, markers, FSR multi-host, diagnostics, repairs, station availability, incident stats, and frontend assets.
