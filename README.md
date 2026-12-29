# Brandweerrooster / FireServiceRota for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![HACS / Marketplace](https://img.shields.io/badge/HA%20Marketplace-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
<!-- ha-marketplace:exclude-end -->

> [!IMPORTANT]
> **Unofficial integration / Disclaimer:** This is an independent community project and is **not** officially affiliated with, endorsed by, sponsored by, or maintained by **Brandweerrooster** or **FireServiceRota** (FireServiceRota B.V.). It exclusively uses data and functionality accessible through their **official public API** (REST API v2 and AnyCable WebSocket API) with your own account credentials.

Full-featured Home Assistant integration for **Brandweerrooster** (`www.brandweerrooster.nl`) and **FireServiceRota** (`www.fireservicerota.co.uk`) with real-time WebSocket incident alerts, station crewing breakdowns, announcements, availability controls, calendars, statistics, **6 bundled custom Lovelace cards**, and **4 bundled automation blueprints**.

Full **English** and **Dutch (Nederlands)** localization is built in across entities, config flows, repair issues, custom cards, and automation blueprints.

---

## Features

- **Multi-host support**: Works with both **Brandweerrooster** (`www.brandweerrooster.nl`) and **FireServiceRota** (`www.fireservicerota.co.uk`) — even side by side in the same Home Assistant instance.
- **Real-time alerts**: Instant push delivery for incoming station alerts with strict deduplication (ignoring follow-up attendance updates for the same incident ID), plus a native `event.incident_alert` entity for Logbook history.
- **Station announcements**: Fetch active station announcements (`GET /announcements`) into `sensor.latest_announcement` (plain-text content, author, poll vote counts, and safe attachment links) and the bundled announcements Lovelace card.
- **Rich incident data**: Address, formatted location, GPS coordinates, distance from station, Google Maps link, assigned vehicles/tasks, radio channels, TTS audio URL, alert tone URL, and your response status.
- **Personal availability management**: View current availability, schedule custom *From* / *To* exceptions, mark yourself available/unavailable.
- **Confirm / decline attendance**: Respond directly from buttons, services, actionable notifications, or the active-alert Lovelace card.
- **Current station availability**: Live crewing status per availability requirement and per skill (with available user names and automation-ready ENUM sensors).
- **Incidents per task statistics**: Paginated, cached counting of station incident alerts per task (vehicle) over preset periods or custom date ranges via `brandweerrooster.get_incident_stats`.
- **Calendars**: Separate **Duties** and **Availability** calendar entities with 14-day schedule lookahead.
- **Device automation triggers**: Filter incident alert triggers directly by vehicle / task in the HA Automation UI.
- **Dynamic SVG map markers**: Station / incident marker badges with station labels on Home Assistant's native `/map`.
- **Diagnostics & Repair issues**: Redacted diagnostics download plus automatic, auto-clearing repair issues (with interactive fix flows) for WebSocket disconnects, API rate limits, repeated communication errors, and missing station GPS coordinates.
- **6 bundled custom Lovelace cards** (auto-registered, zero manual resource setup required).
- **4 bundled automation blueprints** (auto-installed and automatically localized to English or Dutch based on your HA language).

---

<!-- ha-marketplace:exclude-start -->
## Installation

### Via Home Assistant Marketplace / HACS (Recommended)

Starting with **Home Assistant 2026.11**, HACS is built directly into Home Assistant as the **Marketplace** (**Settings → Marketplace**). On older versions, use **HACS**.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kdjager&repository=ha-brandweerrooster&category=integration)

1. Open **Settings → Marketplace** *(or **HACS** on HA < 2026.11)*.
2. Click the menu (⋮) in the top right → **Custom repositories**.
3. Add `https://github.com/kdjager/ha-brandweerrooster` with category **Integration**.
4. Search for **Brandweerrooster / FireServiceRota** and click **Download**.
5. Restart Home Assistant.

### Manual Installation

1. Copy the `custom_components/brandweerrooster` folder into your Home Assistant `<config>/custom_components/` directory.
2. Restart Home Assistant.

---
<!-- ha-marketplace:exclude-end -->

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Brandweerrooster / FireServiceRota**.
3. Choose your service (**Brandweerrooster** or **FireServiceRota**) and enter your email address and password.
4. If your account belongs to multiple stations, pick the station you want to add. *(Repeat to monitor multiple stations.)*

### Options

Open the integration's **Configure** menu to adjust:

- **Alerts to receive**: Always receive all alerts from the station, or only alerts for which you were specifically alerted.
- **Polling interval**: How often availability, tasks, skills, and incidents refresh via the REST API (1–60 minutes; real-time WebSocket alerts are unaffected).

Re-authentication (when credentials expire) and Reconfigure (switch service, update credentials, or change station) are both supported through the UI.

---

## Entities

Each configured station creates a dedicated device with the following entities:

| Platform | Entity | Description |
| --- | --- | --- |
| `binary_sensor` | **Active alert** | `on` while an incident alert is currently active |
| `sensor` | **Availability** | Your current availability (`available` / `unavailable`) with schedule attributes |
| `sensor` | **Latest incident** | Latest matching incident summary with full address, GPS, task, TTS, and response attributes |
| `sensor` | **Station location** *(diagnostic)* | Station name and GPS coordinates with custom SVG map marker |
| `sensor` | **Latest announcement** | Latest active station announcement with up to 10 recent announcements, poll vote counts, and attachment links |
| `event` | **Incident alert** | Native Event entity recording incoming alerts (`prio1`, `prio2`, `prio3`, `incident_alert`) for Logbook history and triggers |
| `sensor` | **Availability requirement** *(dynamic)* | One ENUM sensor per station requirement (`below_required`, `on_required`, `below_buffer`, `on_buffer`, `above_buffer`) with per-skill counts and available users |
| `sensor` | **Requirement skill** *(dynamic)* | One ENUM sensor per skill inside each requirement for direct understaffing automation triggers |
| `button` | **Mark available / Mark unavailable / Clear availability exception** | Quick personal availability updates using the *From* / *To* datetime entities |
| `button` | **Confirm / Decline incident response** | Respond to the current active alert |
| `datetime` | **Availability from / Availability to** | Start and end timestamps for availability exceptions |
| `calendar` | **Duties** | Scheduled standby duties |
| `calendar` | **Availability** | Scheduled availability intervals |

---

## Services & Automations

### Services

| Service | Description |
| --- | --- |
| `brandweerrooster.set_availability` | Create or clear a schedule exception (`available`, `unavailable`, or `clear`) with optional `start_time`, `end_time`, `duration`, `comments`, `availability_code_id`, and `channel`. |
| `brandweerrooster.respond_to_incident` | Confirm (`acknowledged`) or decline (`rejected`) attendance for the active or specified incident ID. |
| `brandweerrooster.play_incident_tts` | Play the incident's Brandweerrooster / FireServiceRota TTS audio URL on one or more `media_player` entities. |
| `brandweerrooster.get_incident_stats` | Return incident counts per task (vehicle) for a preset (`past_week`, `past_month`, `current_year`, `past_365_days`) or custom `start_time` / `end_time`. |

### Bus Event & Device Trigger

- **Event**: `brandweerrooster_incident` — fired once per newly received alert (deduplicated).
- **Device trigger**: *Incident alert received* — optionally filtered by one or more vehicles/tasks (`task_ids`).

---

## Custom Lovelace Cards

All six cards are automatically registered when the integration loads and support visual card editors:

| Card Type | Name | Purpose |
| --- | --- | --- |
| `custom:brandweerrooster-card` | **Brandweerrooster** | Main overview card with personal availability scheduler, active alert banner, latest incident summary, and quick response buttons. |
| `custom:brandweerrooster-alert-card` | **Brandweerrooster Alert Response** | Attendance confirmation card that activates (and optionally reveals itself) only when an alarm is triggered. |
| `custom:brandweerrooster-map-card` | **Brandweerrooster Incident Map** | Standard Home Assistant map showing the fire station, incident marker, and fastest driving route (via OSRM). |
| `custom:brandweerrooster-station-availability-card` | **Brandweerrooster Station Availability** | Mobile-friendly pill selector for station availability requirements showing per-skill staffing and available user names. |
| `custom:brandweerrooster-incident-stats-card` | **Brandweerrooster Incidents per Task** | Departure-board split-flap counter showing incidents per task (vehicle) for a configured preset or custom date range. |
| `custom:brandweerrooster-announcements-card` | **Brandweerrooster Announcements** | List of recent station announcements with expandable text, author avatar, system badge, poll results, and attachment links. |

---

## Blueprints

The integration automatically installs four ready-to-use automation blueprints under **Settings → Automations & scenes → Blueprints** (`blueprints/automation/brandweerrooster/`), localized to **English** or **Dutch** based on your Home Assistant language:

| Blueprint | Description | Import |
| --- | --- | --- |
| **Incident Turnout Routine** | Turns on lights, opens (garage) doors, and plays incident TTS on an alert (with optional priority, vehicle/task, time window, and availability filters). | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/incident_turnout_routine.yaml) |
| **Actionable Incident Notification** | Sends a push notification to the Home Assistant Companion App with **Confirm** and **Decline** buttons and submits your response directly. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/actionable_incident_notification.yaml) |
| **Auto-Availability via Geofencing** | Automatically marks you **unavailable** when you travel beyond a set distance from the station, and optionally clears the exception on return. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/geofence_availability.yaml) |
| **Upcoming Duty Reminder** | Sends a reminder or runs custom actions ahead of an upcoming duty on your Duties calendar. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/duty_reminder.yaml) |

---

## Documentation

Full guides and reference documentation are available in the [`docs/`](docs/) directory:

| Guide | Contents |
| --- | --- |
| [Installation & Configuration](docs/configuration.md) | Marketplace/HACS/manual install, Brandweerrooster & FireServiceRota setup, options, re-auth, reconfigure, SSO |
| [Entities & Attributes](docs/entities.md) | Every platform, dynamic requirement/skill sensor, attribute, state, calendar, and SVG map marker |
| [Services, Events & Automations](docs/services-and-automations.md) | All 4 services (with response schemas), event payload, device trigger, and copy-paste automation examples |
| [Custom Lovelace Cards](docs/lovelace-cards.md) | Options & YAML examples for all 6 bundled cards + combined station dashboard example |
| [Automation Blueprints](docs/blueprints.md) | Detailed input reference for all 4 auto-localized EN/NL blueprints and import links |
| [Troubleshooting, Diagnostics & Repairs](docs/troubleshooting.md) | Repair issues, redacted diagnostics, debug logging, FAQ, and TTS testing tip |
| [Architecture & Developer Guide](docs/architecture.md) | Module map, data-flow diagram, API v2 endpoints, devcontainer, testing & Ruff checks |
| [Changelog](CHANGELOG.md) | Release notes and version history |

---

## Contributing & License

Contributions and bug reports are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and the [issue tracker](https://github.com/kdjager/ha-brandweerrooster/issues).

### Disclaimer

*Brandweerrooster* and *FireServiceRota* are names/trademarks of their respective owners. This integration is **not** affiliated with or supported by Brandweerrooster / FireServiceRota; please direct all integration questions and bug reports to this repository's [issue tracker](https://github.com/kdjager/ha-brandweerrooster/issues) rather than Brandweerrooster / FireServiceRota support.

Licensed under the [MIT License](LICENSE).
