# Architecture & Developer Guide

This document describes the internal architecture of `custom_components/brandweerrooster`, the external API v2 endpoints it consumes, and how to run tests and linters locally.

---

## High-Level Data Flow

```mermaid
flowchart LR
    API["Brandweerrooster / FSR\nREST API v2 (/api/v2)"] --> Client["api.py\nBrandweerroosterApiClient"]
    WS["ActionCable WebSocket\n(wss://.../cable)"] --> WSClient["websocket.py\nBrandweerroosterIncidentWebsocket"]
    Client --> Coord["coordinator.py\nBrandweerroosterDataUpdateCoordinator"]
    WSClient --> Coord
    SA["station_availability.py\n(requirements & skills)"] --> Coord
    Ann["announcements.py\n(HTML strip, polls & filters)"] --> Coord
    Stats["incident_stats.py\n(date range & aggregation)"] --> Coord
    Coord --> Platforms["Platforms\nbinary_sensor · sensor · button\ndatetime · calendar · event"]
    Coord --> Services["services.py\n4 HA services"]
    Coord --> Triggers["device_trigger.py\nincident_alert trigger"]
    Coord --> Repairs["repairs.py\nissue_registry + fix flows"]
    Coord --> Diag["diagnostics.py\nredacted JSON"]
    Frontend["frontend.py +\nbrandweerrooster-card.js"] --> HA["Home Assistant UI\n(6 custom cards)"]
    Markers["markers.py\nSVG HTTP view"] --> HA
    BP["blueprints.py\nEN/NL auto-sync"] --> HA
```

---

## Module Map

| File | Responsibility |
| --- | --- |
| `__init__.py` | Integration setup, service/frontend/marker/blueprint registration, WebSocket lifecycle, entry unload & issue cleanup. |
| `const.py` | Shared constants, host URL builders (`www.brandweerrooster.nl`, `www.fireservicerota.co.uk`), defaults, and limits. |
| `data.py` | Frozen dataclasses for incidents, availability, tasks, duty functions, availability codes, skills, requirements, and coordinator snapshots. |
| `api.py` | Async OAuth2 + REST API v2 client with automatic token refresh, HTTP `422` validation details, `429 Retry-After` parsing, and configurable `request_timeout`. |
| `websocket.py` | ActionCable WebSocket client (`IncidentNotificationsChannel`) with exponential backoff, heartbeat, token refresh retry, and repair callbacks. |
| `coordinator.py` | `DataUpdateCoordinator` managing polling, descendant group resolution, WS deduplication, incident enrichment, range/stats caching, and repair issue reporting. |
| `station_availability.py` | Pure parsing and attribute serialization for `/skills`, `/availability_requirements`, schedules, and lazy `/memberships` + `/users` name cross-linking. |
| `announcements.py` | Pure parsing, HTML-to-plain-text cleanup, URL validation, poll vote counting, and size-bounded serialization for `/announcements`. |
| `incident_stats.py` | Pure date-range preset resolution, pagination cutoff checks, and incident-per-task aggregation. |
| `config_flow.py` | UI config flow (host selection, login, multi-station picker), options flow (`alert_filter`, `scan_interval`), re-auth, and reconfigure flows. |
| `entity.py` | Base entity with shared device metadata and dynamic service branding (`Brandweerrooster` vs. `FireServiceRota`). |
| `binary_sensor.py` | `active_alert` binary sensor with timer-based auto-expiry and SVG alert marker. |
| `sensor.py` | Static (`availability`, `latest_incident`, diagnostic `station_location`, `latest_announcement`) and dynamic (`availability_requirement_*`, `availability_requirement_*_skill_*`) sensors with outage-safe stale cleanup. |
| `event.py` | Native `EventEntity` (`incident_alert`) recording deduplicated alerts with `prio1`/`prio2`/`prio3`/`incident_alert` event types. |
| `button.py` | Personal availability range buttons and active-alert response buttons. |
| `datetime.py` | Restored `availability_from` / `availability_to` range pickers. |
| `calendar.py` | `duties` and `availability_calendar` entities with interval merging and 60s cached range fetches. |
| `services.py` / `services.yaml` | `set_availability`, `respond_to_incident`, `play_incident_tts`, `get_incident_stats`. |
| `device_trigger.py` | `incident_alert` device trigger with dynamic vehicle/task selector. |
| `frontend.py` + `frontend/brandweerrooster-card.js` | Static ES module serving and auto-registration of all 6 custom Lovelace cards & visual editors. |
| `markers.py` | Unauthenticated dynamic SVG map marker endpoint (`/api/brandweerrooster/marker/{kind}/{entry_id}.svg`). |
| `blueprints.py` + `blueprints/` | Auto-installer and EN/NL live localizer for the 4 bundled automation blueprints. |
| `repairs.py` | Entry-scoped `issue_registry` helpers and interactive `RepairsFlow` handlers. |
| `diagnostics.py` | Privacy-safe `async_get_config_entry_diagnostics` with `async_redact_data`. |
| `strings.json`, `translations/{en,nl}.json` | Full English and Dutch localization including translated `exceptions` (enforced key/placeholder parity via unit tests). |
| `icons.json` | Declarative entity, state, and service icon definitions. |
| `py.typed` | PEP 561 marker declaring full strict `mypy` type coverage. |

---

## External API v2 Endpoints Used

All data fetching, actions, and real-time updates rely strictly on endpoints exposed through the **official Brandweerrooster / FireServiceRota REST API v2 and ActionCable WebSocket API** — no web scraping or undocumented private endpoints are used.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/oauth/token` | OAuth2 password & refresh-token grants |
| `GET` | `/users/current` | Authenticated user & active memberships |
| `GET` | `/users` | Paginated user directory (for resolving member names) |
| `GET` | `/groups` & `/groups/{id}` | Station hierarchy & GPS coordinates |
| `GET` | `/memberships` | Paginated membership-to-user mapping |
| `GET` | `/memberships/{id}/combined_schedule` | Current availability & calendar intervals |
| `POST` | `/memberships/{id}/schedule_exceptions` | Create/clear personal availability exceptions |
| `GET` | `/incidents` & `/incidents/{id}` | Recent/historical incidents & detail enrichment |
| `POST` | `/incidents/{id}/incident_responses` | Confirm (`acknowledged`) or decline (`rejected`) attendance |
| `GET` | `/tasks` | Station vehicles/tasks |
| `GET` | `/standby_duty_functions` | Duty function names & display order |
| `GET` | `/availability_codes` | Availability code names & descriptions |
| `GET` | `/skills` | Skill names, short codes, and icons |
| `GET` | `/availability_requirements` | Station availability requirements |
| `GET` | `/availability_requirements/{id}/schedule` | Active & upcoming requirement/skill staffing intervals |
| `GET` | `/announcements` | Active station announcements, attachments, and poll results |
| `WSS` | `/cable` | ActionCable `IncidentNotificationsChannel` |

---

## Local Development & Testing

### Running Home Assistant in the Dev Container

```bash
hass -c config
```

Home Assistant will be reachable at `http://localhost:8123`.

### Running Tests & Type Checks

```bash
./scripts/test
./scripts/typecheck
```

### Linting & Formatting

The repository enforces strict Ruff rules (`select = ["ALL"]`, line length 88; see `.ruff.toml`):

```bash
python3 -m ruff format . --check
python3 -m ruff check .
```

### Translation Parity

`tests/test_config_flow.py::test_strings_and_translations_match` enforces:
- `custom_components/brandweerrooster/strings.json == translations/en.json`
- Exact matching key trees between `strings.json` and `translations/nl.json`
