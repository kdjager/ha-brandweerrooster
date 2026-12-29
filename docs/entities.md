# Entities & Attributes

Every configured station creates one Home Assistant device named:

- `Brandweerrooster (<station name>)` for `www.brandweerrooster.nl`
- `FireServiceRota (<station name>)` for `www.fireservicerota.co.uk`

Entity IDs follow Home Assistant's naming rules from the device name and the entity's English or Dutch translation. All entities share the `unique_id` pattern `<config_entry_id>_<entity_key>`.

---

## Summary Table

| Platform | `entity_key` | Default Name (EN / NL) | Type / Device Class | Dynamic? |
| --- | --- | --- | --- | --- |
| `binary_sensor` | `active_alert` | Active alert / Actieve melding | Binary sensor | No |
| `sensor` | `availability` | Availability / Beschikbaarheid | `enum` (`available`, `unavailable`) | No |
| `sensor` | `latest_incident` | Latest incident / Laatste melding | Sensor (text, max 255 chars) | No |
| `sensor` | `station_location` | Station location / Kazernelocatie | Sensor (diagnostic, station name) | No |
| `sensor` | `latest_announcement` | Latest announcement / Laatste mededeling | Sensor (text, max 255 chars) | No |
| `event` | `incident_alert` | Incident alert / Melding | Event (`prio1`, `prio2`, `prio3`, `incident_alert`) | No |
| `sensor` | `availability_requirement_<id>` | `<requirement_name>` | `enum` (5 warning levels) | Yes |
| `sensor` | `availability_requirement_<id>_skill_<skill_id>` | `<requirement_name> — <skill_name>` | `enum` (5 warning levels) | Yes |
| `button` | `mark_available` | Mark available / Beschikbaar melden | Button | No |
| `button` | `mark_unavailable` | Mark unavailable / Niet beschikbaar melden | Button | No |
| `button` | `clear_availability_exception` | Clear availability exception / Uitzondering wissen | Button | No |
| `button` | `confirm_incident_response` | Confirm incident response / Opkomst bevestigen | Button (active alert only) | No |
| `button` | `decline_incident_response` | Decline incident response / Opkomst weigeren | Button (active alert only) | No |
| `datetime` | `availability_from` | Availability from / Beschikbaarheid vanaf | DateTime (`RestoreEntity`) | No |
| `datetime` | `availability_to` | Availability to / Beschikbaarheid tot | DateTime (`RestoreEntity`) | No |
| `calendar` | `duties` | Duties / Diensten | Calendar (`#e53935`) | No |
| `calendar` | `availability_calendar` | Availability / Beschikbaarheid | Calendar (`#43a047`) | No |

---

## Binary Sensor

### `active_alert`

- **State**: `on` while the latest matching `incident_alert` is inside its active window; `off` otherwise.
- **Active window**: Until `can_respond_until` if provided, otherwise 10 minutes after `created_at` (or `start_time`). Turns `off` immediately if the incident state is `finished` or `failed`.
- **Auto-expiry**: Schedules an exact local state refresh at the expiry timestamp so it turns `off` promptly without waiting for the next poll.
- **Icons**: `mdi:alarm-light` (on) / `mdi:alarm-light-outline` (off).
- **Map marker**: Exposes a dynamic orange/red SVG alert badge (`entity_picture`) when `on` and coordinates exist.
- **Attributes**: While `on`, exposes the same incident attributes listed under [`latest_incident`](#latest_incident). While `off`, attributes are empty (`{}`).

---

## Sensors

### `availability`

Tracks your personal current availability derived from `/memberships/{id}/combined_schedule`.

- **Device class**: `enum`
- **States (raw / EN / NL)**:
  - `available` — *Available* / *Beschikbaar*
  - `unavailable` — *Unavailable* / *Niet beschikbaar*
- **Icon**: `mdi:account-clock`
- **Attributes**: `start_time`, `end_time`, `schedule_type`, `standby_duty`, `next_change`, `assigned_function_ids` (when present), `station_name` (when present).

### `latest_incident`

Summarizes the most recent matching `incident_alert` for the station.

- **State**: `body`, falling back to `description`, falling back to `Incident <id>`. Truncated to 255 characters (with `...`); full text is always kept in the `body` attribute.
- **Icon**: `mdi:fire-truck`
- **Map marker**: Exposes a dynamic red incident triangle SVG badge (`entity_picture`) when GPS coordinates exist.
- **Attributes**:

| Attribute | Description |
| --- | --- |
| `incident_id` | Numeric Brandweerrooster / FSR incident ID |
| `type` | Incident type (typically `incident_alert`) |
| `body` | Full incident message text |
| `description` | Short description |
| `state` | API state (e.g. `alerted`, `alerting`, `finished`, `failed`) |
| `prio` | Priority string (e.g. `prio1`, `prio2`, `prio3`) |
| `created_at` / `start_time` | ISO-8601 timestamps |
| `location` | Raw location string or normalized `"lat, lon"` |
| `formatted_address` | Human-readable street, number, postcode, city |
| `address_line1`, `address_line2`, `street_name`, `house_number`, `postcode`, `city`, `address_state`, `country` | Structured address fields |
| `latitude` / `longitude` | Validated WGS84 coordinates |
| `maps_url` | Direct Google Maps search URL |
| `distance_from_station_km` | Great-circle (haversine) distance from station coordinates |
| `groups` | Responding group IDs |
| `task_ids` / `task_names` | Assigned vehicle/task IDs and resolved display names |
| `radio_channels` | Assigned radio/talkgroup channels |
| `message_to_speech_url` | Absolute URL to generated incident TTS audio |
| `alert_tone_url` | Absolute URL to alert tone audio |
| `tts_repeat_count` | Suggested TTS repeat count |
| `can_respond_until` | Deadline for confirming/declining attendance |
| `external_id` | External dispatch reference |
| `backup_alert` | Boolean indicating backup alert |
| `my_response_status` | Your latest response (`acknowledged`, `rejected`, `pending`, etc.) |
| `user_was_alerted` | Boolean indicating whether you were specifically alerted |
| `alerted_at` | Timestamp when you were alerted |

### `station_location`

Holds the station's display name and GPS coordinates (fetched from `/groups` and `/groups/{id}` when missing). Categorized under **Diagnostic** (`EntityCategory.DIAGNOSTIC`).

- **State**: Station name.
- **Icon**: `mdi:fire-station`
- **Map marker**: Exposes a dynamic fire-station building SVG badge (`entity_picture`) labeled with the station name.
- **Attributes**: `station_name`, `group_id`, `latitude`, `longitude`.

### `latest_announcement`

Exposes active, non-trashed station announcements fetched from `GET /announcements`.

- **State**: Latest announcement `subject` (falling back to the first line of `content`), truncated to 255 characters.
- **Icon**: `mdi:bullhorn-outline`
- **Attributes**:
  - `announcement_count`: Total number of active announcements.
  - `announcements`: Newest-first list (capped at 10 items; each item's `content` capped at 600 chars) with `announcement_id`, `subject`, `content`, `creator_name`, `creator_photo_url`, `created_at`, `publish_from`, `publish_until`, `system_announcement`, `attachments`, and `poll`.
  - Top-level fields for the latest announcement (`announcement_id`, `subject`, `content` capped at 2,000 chars, `creator_name`, `creator_photo_url`, `created_at`, `publish_from`, `publish_until`, `system_announcement`, `attachments`, `poll`).
  - Polls expose aggregate `votes` and `total_votes` only — raw `voter_ids` are never stored.

### Dynamic: `availability_requirement_<id>`

Automatically created for every station availability requirement returned by `GET /availability_requirements`, dynamically registered when new requirements appear, and automatically removed from the Entity Registry once a requirement is deleted (protected against transient API errors).

- **Device class**: `enum`
- **States (raw / EN / NL)**:

| Raw State | English | Nederlands |
| --- | --- | --- |
| `below_required` | Below required | Onderbezet |
| `on_required` | On required | Op minimum |
| `below_buffer` | Below buffer | Onder buffer |
| `on_buffer` | On buffer | Op buffer |
| `above_buffer` | Above buffer | Boven buffer |

- **Icons**: `mdi:shield-alert` (`below_required`), `mdi:shield-half-full` (`on_required` / `below_buffer` / `on_buffer`), `mdi:shield-check` (`above_buffer`), `mdi:shield-outline` (other).
- **Attributes**: `requirement_id`, `requirement_name`, `short_code`, `html_color`, `composite`, `order`, `group_ids`, `task_ids`, `service_level` (`in_service` / `out_of_service`), `warning_level`, `interval_start`, `interval_end`, `next_change`, `available_count`, `available_users` (list of names), `available_members` (list of member dicts), `skills` (full per-skill breakdown), `unchecked_skills`, and `skills_by_code` (dictionary keyed by short code or name for quick templates).

### Dynamic: `availability_requirement_<id>_skill_<skill_id>`

Automatically created for each skill inside each station availability requirement — ideal for direct Home Assistant UI automation triggers without writing templates.

- **Device class**: `enum` (same 5 warning-level states as above).
- **Icons**: `mdi:account-alert` (`below_required`), `mdi:account-check` (`on_buffer` / `above_buffer`), `mdi:account-group` (other).
- **Attributes**: `requirement_id`, `requirement_name`, `requirement_short_code`, `service_level`, `skill_id`, `skill_name`, `short_code`, `icon_url`, `level`, `minimum`, `buffer`, `assigned_count`, `available_count`, `available_users`, `available_members`, `interval_start`, `interval_end`, `next_change`.

---

## Event Entity

### `incident_alert`

Native Home Assistant `EventEntity` (`PARALLEL_UPDATES = 0`, `RestoreEntity`) that records each deduplicated incoming incident alert for this station — providing built-in **Logbook** history and simple state-based automation triggers.

- **Event types**: `prio1`, `prio2`, `prio3`, `incident_alert` (fallback for unknown/missing priorities).
- **Icon**: `mdi:bell-ring`
- **Attributes**: Same payload fields as the `brandweerrooster_incident` bus event, excluding `entry_id`.

---

## DateTime & Button Controls

### DateTime Range Pickers

- **`availability_from`** (`mdi:calendar-start`): Start date/time for button-based availability updates. Restored across restarts via `RestoreEntity`; defaults to the current local minute.
- **`availability_to`** (`mdi:calendar-end`): End date/time for button-based availability updates. Restored across restarts; defaults to one hour after `availability_from`.

### Buttons

- **`mark_available`** (`mdi:calendar-check`): Creates an `available=True` exception from `availability_from` to `availability_to`.
- **`mark_unavailable`** (`mdi:calendar-remove`): Creates an `available=False` exception from `availability_from` to `availability_to`.
- **`clear_availability_exception`** (`mdi:calendar-refresh`): Clears exceptions (`available=None`) over the selected range.
- **`confirm_incident_response`** (`mdi:check-circle`): Sends `status=acknowledged` for the active alert. **Only available while `active_alert` is `on`.**
- **`decline_incident_response`** (`mdi:close-circle`): Sends `status=rejected` for the active alert. **Only available while `active_alert` is `on`.**

---

## Calendars

Both calendars read `/memberships/{id}/combined_schedule`, merge adjacent identical intervals, enrich names from `/standby_duty_functions` and `/availability_codes`, and cache date-range requests for 60 seconds with in-flight deduplication (cleared automatically whenever availability changes).

- **`duties`** (initial color `#e53935`): Displays scheduled standby duties, assigned functions, notes, and station location (including cross-station overrides when `station_id` is set).
- **`availability_calendar`** (initial color `#43a047`): Displays available intervals and unavailable intervals that carry a specific availability code or comment (plain empty unavailable gaps are skipped to keep the calendar clean).

---

## Dynamic Native Map Markers

The integration registers an unauthenticated lightweight SVG endpoint at:

```text
/api/brandweerrooster/marker/{kind}/{entry_id}.svg?v={hash}
```

- Supported `kind` values: `station`, `incident`, `alert`.
- Used automatically as `entity_picture` on `station_location`, `latest_incident`, and active `active_alert` entities so Home Assistant's native `/map` displays clear fire-station and alert icons labeled with the station name instead of generic initials.
- Responses are cached for 5 minutes with a content-hash query parameter (`?v=`) for automatic updates when the station name changes.
