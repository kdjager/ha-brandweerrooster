# Automation Blueprints

Four ready-to-use automation blueprints are bundled inside `custom_components/brandweerrooster/blueprints/automation/`.

## Automatic Installation & Localization

- When the integration starts, it automatically copies all four blueprints into `<config>/blueprints/automation/brandweerrooster/`.
- **English / Dutch live localization**: Blueprint names, descriptions, input labels, and default texts automatically match your Home Assistant language (`nl` → Dutch using `blueprints/translations/nl.json`; all other languages → English).
- If you change Home Assistant's language under **Settings → System → General**, the integration listens to `EVENT_CORE_CONFIG_UPDATE` and re-syncs the blueprints automatically.

Find them under **Settings → Automations & scenes → Blueprints**.

---

## 1. Incident Turnout Routine

[![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/incident_turnout_routine.yaml)

Turns on hallway/bedroom lights, opens garage doors or covers, plays Brandweerrooster / FireServiceRota incident TTS audio, and optionally runs custom extra actions whenever an incident alert arrives.

| Input | Default | Description |
| --- | --- | --- |
| `station_device` | — | Station device that receives alerts. |
| `priority_filter` | `[]` | Optional list of `prio1`, `prio2`, `prio3`. Empty = all alerts. |
| `task_filter` | `""` | Optional comma-separated vehicle names or task IDs (e.g. `TS 4531, HV 4571`). |
| `only_when_available` | `false` | Skip routine when your availability sensor is `unavailable`. |
| `availability_sensor` | `""` | Optional explicit availability sensor (auto-detected if empty). |
| `turnout_lights` | `[]` | Lights to turn on. |
| `light_brightness_pct` | `100` | Brightness percentage (`1`–`100`). |
| `lights_time_window_only` | `false` | Restrict lights to a configured evening/night window. |
| `lights_after` | `"22:00:00"` | Window start time. |
| `lights_before` | `"07:00:00"` | Window end time. |
| `lights_auto_off_minutes` | `0` | Delay before turning lights back off (`0` = keep on). |
| `covers_to_open` | `[]` | Garage doors / covers to open. |
| `tts_media_players` | `[]` | Media players for incident TTS playback. |
| `tts_announce` | `true` | Play TTS as a spoken announcement overlay. |
| `extra_actions` | `[]` | Optional custom follow-up actions. |

---

## 2. Actionable Incident Notification

[![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/actionable_incident_notification.yaml)

Sends a push notification to the Home Assistant Companion App with **Confirm attendance** and **Decline** action buttons, waits for your tap, and forwards the response straight to Brandweerrooster / FireServiceRota via `brandweerrooster.respond_to_incident`.

| Input | Default | Description |
| --- | --- | --- |
| `station_device` | — | Station device that receives alerts. |
| `notify_action` | — | Companion App notify action (e.g. `notify.mobile_app_my_phone`). |
| `priority_filter` | `[]` | Optional list of `prio1`, `prio2`, `prio3`. |
| `only_when_available` | `false` | Skip notification when marked `unavailable`. |
| `confirm_label` | `Confirm attendance` | Label for the confirm button. |
| `decline_label` | `Decline` | Label for the decline button. |
| `critical_alert` | `true` | Send with high priority / critical alert flags (subject to OS permissions). |
| `response_timeout_minutes` | `10` | How long to wait for a button tap (`1`–`60` min). |

---

## 3. Auto-Availability via Geofencing

[![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/geofence_availability.yaml)

Monitors the distance between a Home Assistant `person` entity and your station's `station_location` sensor. When you stay beyond the configured distance for the leave delay, it marks you **unavailable**; optionally clears the exception once you return.

| Input | Default | Description |
| --- | --- | --- |
| `config_entry_id` | — | Target Brandweerrooster / FireServiceRota station entry. |
| `person_entity` | — | `person` entity with GPS coordinates. |
| `station_location_sensor` | — | Station's `station_location` sensor. |
| `max_distance_km` | `5.0` | Distance threshold in kilometers (`0.5`–`50.0`). |
| `leave_delay_minutes` | `5` | Wait time outside radius before marking unavailable (`0`–`60` min). |
| `return_delay_minutes` | `2` | Wait time inside radius before clearing exception (`0`–`30` min). |
| `unavailable_duration_hours` | `8` | Duration of the created schedule exception (`1`–`24` h). |
| `clear_on_return` | `true` | Clear the exception automatically when returning within range. |
| `comment` | `Auto-geofence (Home Assistant)` | Note attached to the schedule exception. |

---

## 4. Upcoming Duty Reminder

[![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/duty_reminder.yaml)

Sends a reminder notification or runs custom actions ahead of a scheduled duty on your **Duties** calendar.

| Input | Default | Description |
| --- | --- | --- |
| `duties_calendar` | — | Station `duties` calendar entity. |
| `reminder_offset` | `"-00:30:00"` | Offset before duty start (`15m`, `30m`, `1h`, `2h`, `12h`, `24h`, or custom HH:MM:SS). |
| `notify_action` | `""` | Optional notify action (e.g. `notify.mobile_app_my_phone`). |
| `reminder_title` | `Upcoming Brandweerrooster duty` | Notification title. |
| `extra_actions` | `[]` | Optional additional actions to run. |

---

## Testing Blueprints Safely

1. Create an automation from one of the blueprints above.
2. For **alert-based blueprints**, open **Developer Tools → Events**, enter event type `brandweerrooster_incident`, paste a sample payload matching your station's `entry_id`, `group_id`, `prio`, and `task_ids`, and click **Fire Event** (or inspect **Traces** in the automation editor).
3. For **TTS actions without a real speaker**, you can configure a temporary `universal` `media_player` in `configuration.yaml` that logs the `media_content_id` to `persistent_notification.create` (see [Troubleshooting](troubleshooting.md#testing-incident-tts-without-a-smart-speaker)).
