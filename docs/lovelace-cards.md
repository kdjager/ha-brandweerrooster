# Custom Lovelace Cards

All six custom Lovelace cards are bundled inside `custom_components/brandweerrooster/frontend/brandweerrooster-card.js` and **auto-registered** when the integration loads — no manual Lovelace resource configuration is needed.

Every card:
- Appears in the Home Assistant card picker (**Add card**).
- Includes a **visual card editor** in the UI.
- Supports both **English** and **Dutch (Nederlands)** automatically based on your Home Assistant language.
- Follows native Home Assistant theme styling (no fake inline logos).

*(After updating the integration, do a hard browser refresh — `Ctrl+Shift+R` / `Cmd+Shift+R` — to load the newest card bundle.)*

---

## 1. Brandweerrooster (`custom:brandweerrooster-card`)

Main all-in-one station card combining your current availability status, an active alert banner with quick response buttons, latest incident summary (with distance & Google Maps link), and a *From / To* availability scheduler with quick presets (`+1h`, `+2h`, `+4h`, `End of day`).

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `title` | string | Station name | Optional custom card title. |
| `show_availability_controls` | boolean | `true` | Show the *From / To* availability scheduler. |
| `show_latest_incident` | boolean | `true` | Show the latest incident summary when no alert is active. |
| `show_map_link` | boolean | `true` | Show the *Open in Maps* link. |

```yaml
type: custom:brandweerrooster-card
show_availability_controls: true
show_latest_incident: true
show_map_link: true
```

---

## 2. Brandweerrooster Alert Response (`custom:brandweerrooster-alert-card`)

Focused attendance confirmation card (**Confirm** / **Decline**) that activates only when an alarm is triggered. By default it hides itself automatically when no alert is active (it remains visible in Dashboard Edit Mode / preview so you can position it easily).

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `title` | string | Station name | Optional custom card title. |
| `hide_when_inactive` | boolean | `true` | Hide the card completely when no alert is active. |
| `show_map_link` | boolean | `true` | Show the *Open in Maps* link. |

```yaml
type: custom:brandweerrooster-alert-card
hide_when_inactive: true
show_map_link: true
```

---

## 3. Brandweerrooster Incident Map (`custom:brandweerrooster-map-card`)

Embeds Home Assistant's standard `ha-map` card with:
- Custom SVG fire station marker and incident warning triangle marker.
- Dynamic zoom fitting both station and incident cleanly in view.
- Optional fastest driving route overlay fetched from OSRM (`router.project-osrm.org`, rendered as a clean blue line with direct-line fallback).
- Optional Google Maps directions link.

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `title` | string | Station name | Optional custom card title. |
| `height` | number | `300` | Map height in pixels (`180`–`800`, step `20`). |
| `show_route` | boolean | `true` | Show the fastest driving route overlay. |
| `active_alert_only` | boolean | `false` | Show the incident marker only during an active alert. |
| `show_map_link` | boolean | `true` | Show the *Directions in Maps* link. |

```yaml
type: custom:brandweerrooster-map-card
height: 360
show_route: true
active_alert_only: false
show_map_link: true
```

---

## 4. Brandweerrooster Station Availability (`custom:brandweerrooster-station-availability-card`)

Displays the full current staffing breakdown for any station availability requirement (e.g., `TS`, `OR`, `VKE`), including:
- Mobile-friendly wrapping **pill selector** buttons with color-coded status dots (`below_required` red, `on_required` orange, `below_buffer`/`on_buffer` yellow, `above_buffer` green).
- Meta badges showing `service_level` (`In service` / `Out of service`), total available crew count, and active interval end time.
- Per-skill rows showing full skill names (no redundant abbreviations), optional skill icons, color-coded left borders, `assigned/minimum` counts, and available user name chips.

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `requirement_entity` | string | Auto (first requirement) | Default requirement sensor entity ID. |
| `requirement_id` | number | — | Alternative numeric requirement ID selector (YAML only). |
| `title` | string | Station name | Optional custom card title. |
| `show_selector` | boolean | `true` | Show the mobile-friendly pill selector when multiple requirements exist. |
| `show_member_names` | boolean | `true` | Show available user name chips under each skill. |
| `show_unchecked_skills` | boolean | `false` | Also display `unchecked_skills` below required skills. |

```yaml
type: custom:brandweerrooster-station-availability-card
show_selector: true
show_member_names: true
show_unchecked_skills: false
```

---

## 5. Brandweerrooster Incidents per Task (`custom:brandweerrooster-incident-stats-card`)

Displays incident counts per task (vehicle) using **airport departure-board split-flap counters** (black-and-white flipping digit tiles on native Home Assistant card styling), including a bold **Total** row and an `Other / no task` row if unassigned incidents exist.

The time period is configured strictly in the **card editor** (or YAML) to keep the dashboard card clean; a compact **Refresh** button stays in the header, and the card automatically refreshes when a new alert arrives on `latest_incident`.

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `default_preset` | string | `current_year` | One of: `past_week`, `past_month`, `current_year`, `past_365_days`, `custom`. |
| `start_date` | string | — | Custom start date (`YYYY-MM-DD`) when `default_preset: custom`. |
| `end_date` | string | — | Custom end date (`YYYY-MM-DD`) when `default_preset: custom`. |
| `title` | string | `Incidents per task` | Optional custom card title. |
| `show_zero_tasks` | boolean | `false` | Include tasks with `0` incidents in the selected period. |

```yaml
type: custom:brandweerrooster-incident-stats-card
default_preset: current_year
show_zero_tasks: false
```

Custom date range example:

```yaml
type: custom:brandweerrooster-incident-stats-card
title: "Summer Turnouts"
default_preset: custom
start_date: "2026-06-01"
end_date: "2026-08-31"
show_zero_tasks: true
```

---

## 6. Brandweerrooster Announcements (`custom:brandweerrooster-announcements-card`)

Displays recent active station announcements in native Home Assistant card styling, including author avatar, timestamp, optional *System* badge, expandable plain-text message body (*Read more / Show less*), poll results (with bars and aggregate vote counts), and safe HTTP(S) attachment links.

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `device_id` | string | Auto (first station) | Station device ID. |
| `title` | string | *Announcements* / *Mededelingen* | Optional custom card title. |
| `max_items` | number | `5` | Maximum number of announcements to display (`1`–`10`). |
| `show_content` | boolean | `true` | Show message text (long texts collapse after 220 characters). |
| `show_polls` | boolean | `true` | Show embedded poll results and vote percentages. |
| `show_attachments` | boolean | `true` | Show safe HTTP(S) attachment links. |
| `show_system_announcements` | boolean | `true` | Include announcements flagged as `system_announcement`. |

```yaml
type: custom:brandweerrooster-announcements-card
title: "Station News"
max_items: 5
show_content: true
show_polls: true
show_attachments: true
show_system_announcements: true
```

---

## Combined Station Dashboard Example

```yaml
views:
  - title: Fire Station
    icon: mdi:fire-truck
    cards:
      - type: custom:brandweerrooster-alert-card
        hide_when_inactive: true
      - type: custom:brandweerrooster-card
      - type: custom:brandweerrooster-announcements-card
        max_items: 5
      - type: custom:brandweerrooster-map-card
        height: 320
        show_route: true
      - type: custom:brandweerrooster-station-availability-card
        show_selector: true
        show_member_names: true
      - type: custom:brandweerrooster-incident-stats-card
        default_preset: current_year
```
