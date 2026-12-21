# Services, Events & Automations

This guide documents all Home Assistant services (actions), bus events, device triggers, and ready-to-use automation examples for **Brandweerrooster / FireServiceRota**.

---

## Services (Actions)

### `brandweerrooster.set_availability`

Update your personal availability by creating or clearing a schedule exception.

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `config_entry_id` | No* | Auto | Station config entry ID (*required only when multiple stations are loaded). |
| `available` | **Yes** | — | `available` (`true`), `unavailable` (`false`), or `clear` (`null`). |
| `start_time` | No | Now | Start timestamp (local timezone assumed if naive). |
| `end_time` | No | Next change / midnight | End timestamp (cannot be combined with `duration`). |
| `duration` | No | — | Duration from `start_time` (cannot be combined with `end_time`). |
| `comments` | No | — | Optional note stored on the exception. |
| `availability_code_id` | No | — | Optional numeric availability code ID. |
| `ignore_schedule_warnings` | No | `true` | Save even if station staffing warnings occur. |
| `channel` | No | `app` | One of: `app`, `desktop`, `geofencing`, `heartbeat`, `pager`, `phone`, `sms`. |

```yaml
action: brandweerrooster.set_availability
data:
  available: unavailable
  duration:
    hours: 2
    minutes: 30
  comments: "Out of town"
  channel: app
```

---

### `brandweerrooster.respond_to_incident`

Confirm or decline attendance for the active alert (or a specific incident ID).

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `config_entry_id` | No* | Auto | Automatically resolved when only one station is loaded or when `incident_id` uniquely matches one station. |
| `status` | **Yes** | — | `acknowledged` (confirm) or `rejected` (decline). |
| `incident_id` | No | Active alert | Explicit incident ID. Defaults to the current active alert (errors if none is active). |
| `channel` | No | `home_automation` | One of: `home_automation`, `smartphone_app`, `phone_call`, `pager`, `other`, `unknown`. |

```yaml
action: brandweerrooster.respond_to_incident
data:
  status: acknowledged
  channel: home_automation
```

---

### `brandweerrooster.play_incident_tts`

Play the Brandweerrooster / FireServiceRota text-to-speech audio URL for the latest or specified incident on one or more media players (MIME type inferred automatically from the URL path; defaults to `audio/mpeg`).

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `entity_id` | **Yes** | — | Target `media_player` entity ID(s). |
| `config_entry_id` | No* | Auto | Automatically resolved when only one station is loaded or `incident_id` uniquely matches. |
| `incident_id` | No | Latest incident | Explicit incident ID to fetch TTS audio for. |
| `announce` | No | `true` | Passes `announce: true` to `media_player.play_media`. |

```yaml
action: brandweerrooster.play_incident_tts
data:
  entity_id:
    - media_player.hallway_speaker
  announce: true
```

---

### `brandweerrooster.get_incident_stats`

Returns incident alert counts per task (vehicle) over a preset period or custom date range. Registered with `SupportsResponse.ONLY`.

| Field | Required | Default | Description |
| --- | --- | --- | --- |
| `config_entry_id` | No* | Auto | Station config entry ID (*required only when multiple stations are loaded). |
| `preset` | No | `current_year` | One of: `past_week`, `past_month`, `current_year`, `past_365_days`. Ignored when `start_time` or `end_time` is provided. |
| `start_time` | No | — | Custom start timestamp or `YYYY-MM-DD` date (`00:00:00` local time). |
| `end_time` | No | — | Custom end timestamp or `YYYY-MM-DD` date (`23:59:59` local time). |

**Example call:**

```yaml
action: brandweerrooster.get_incident_stats
data:
  preset: past_month
response_variable: monthly_stats
```

**Response structure:**

```json
{
  "entry_id": "abc123",
  "station_name": "Weesp",
  "preset": "past_month",
  "start_time": "2026-11-21T13:00:00+01:00",
  "end_time": "2026-12-21T13:00:00+01:00",
  "total_incidents": 18,
  "unassigned_incidents": 1,
  "truncated": false,
  "tasks": [
    {
      "task_id": 101,
      "name": "TS 4531",
      "order": 1,
      "count": 14,
      "percentage": 77.8
    }
  ]
}
```

Results are cached for **5 minutes** (with in-flight deduplication) and invalidated automatically on new WebSocket incidents or polling refreshes. Pagination uses `per_page=50` (up to `50` pages / 2,500 incidents) with a 30-second per-page timeout, one retry on transient errors, and graceful partial returns (`"truncated": true`) if a later page times out repeatedly.

---

## Bus Event: `brandweerrooster_incident`

Fired on the Home Assistant event bus **once per new matching `incident_alert`** received via the real-time ActionCable WebSocket. Subsequent pushes for the same incident ID (e.g., when colleagues confirm attendance) are deduplicated and ignored.

Payload includes:
- `entry_id`, `group_id`, `station_name`
- All fields from the normalized incident dataclass (`incident_id`, `incident_type`, `body`, `description`, `state`, `prio`, `created_at`, `start_time`, `location`, `formatted_address`, `latitude`, `longitude`, `maps_url`, `distance_from_station_km`, `groups`, `task_ids`, `task_names`, `radio_channels`, `message_to_speech_url`, `alert_tone_url`, `tts_repeat_count`, `can_respond_until`, `external_id`, `backup_alert`, `my_response_status`, `user_was_alerted`, `alerted_at`).

---

## Device Automation Trigger

In the Automation UI (**When → Device → \<your station\>**), select **Incident alert received** (`type: incident_alert`).

- **Vehicles / Tasks (`task_ids`)**: Optional multi-select dropdown populated dynamically from the station's alertable tasks (also accepts custom task names or numeric IDs). Leave empty to trigger for all alerts at that station.

```yaml
triggers:
  - trigger: device
    domain: brandweerrooster
    device_id: <your_station_device_id>
    type: incident_alert
    task_ids:
      - "101"
```

---

## Example Automations

### 1. Understaffing Alert for a Specific Skill

```yaml
alias: "Station understaffed — Commander"
triggers:
  - trigger: state
    entity_id: sensor.brandweerrooster_weesp_ts_bevelvoerder
    to: below_required
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "Understaffed: {{ state_attr(trigger.entity_id, 'requirement_name') }}"
      message: >-
        {{ state_attr(trigger.entity_id, 'skill_name') }} is at
        {{ state_attr(trigger.entity_id, 'assigned_count') }}/{{ state_attr(trigger.entity_id, 'minimum') }}
        ({{ state_attr(trigger.entity_id, 'available_users') | join(', ') or 'none' }}).
```

> **Tip — Testing safely without changing real staffing:**
> Open **Developer Tools → States**, select the skill sensor, type the **raw** state value `below_required` (not the translated label like `Onderbezet`), and click **Set State**. Ensure the previous state wasn't already `below_required` so a state transition occurs. The sensor reverts automatically on the next poll.

### 2. Turnout Lights + TTS on Priority 1 Alert

```yaml
alias: "Prio 1 Turnout"
triggers:
  - trigger: event
    event_type: brandweerrooster_incident
    event_data:
      prio: prio1
conditions:
  - condition: state
    entity_id: sensor.brandweerrooster_weesp_availability
    state: available
actions:
  - action: light.turn_on
    target:
      entity_id: light.hallway
    data:
      brightness_pct: 100
  - action: brandweerrooster.play_incident_tts
    data:
      entity_id: media_player.hallway_speaker
```

### 3. Nightly Automatic Unavailable Schedule

```yaml
alias: "Mark unavailable overnight"
triggers:
  - trigger: time
    at: "23:30:00"
actions:
  - action: brandweerrooster.set_availability
    data:
      available: unavailable
      duration:
        hours: 7
      comments: "Night rest"
```

### 4. Weekly Incident Count Notification

```yaml
alias: "Weekly incident summary"
triggers:
  - trigger: time
    at: "20:00:00"
conditions:
  - condition: time
    weekday:
      - sun
actions:
  - action: brandweerrooster.get_incident_stats
    data:
      preset: past_week
    response_variable: stats
  - action: persistent_notification.create
    data:
      title: "Incidents past week ({{ stats.total_incidents }})"
      message: >-
        {% for task in stats.tasks if task.count > 0 %}
        - {{ task.name }}: {{ task.count }}
        {% endfor %}
```
