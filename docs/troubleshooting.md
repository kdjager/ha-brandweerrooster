# Troubleshooting, Diagnostics & Repair Issues

This guide helps diagnose common issues, explains built-in Home Assistant Repair issues, and describes privacy-safe diagnostics downloads.

---

## Built-in Repair Issues

All repair issues are scoped per station entry (so multi-station setups track and resolve issues independently), localized in **English and Dutch**, and cleared automatically when the issue resolves or when the entry is unloaded/removed.

| Issue Key | Severity | Fixable? | When Raised | Resolution |
| --- | --- | --- | --- | --- |
| `websocket_disconnected` | Warning | **Yes** | After `3` consecutive WebSocket connection or token acquisition failures. | Use the **Repair** dialog to reconnect immediately and refresh, or wait — clears automatically on `confirm_subscription`. *(Cleared on auth failure so only the Re-auth banner appears.)* |
| `api_rate_limited` | Warning | No | API returns HTTP `429 Too Many Requests`. | Increase `scan_interval` under **Configure** options. Clears automatically on the next successful poll. |
| `api_communication_error` | Error | **Yes** | After `3` consecutive non-auth API communication failures. | Use the **Repair** dialog to trigger an immediate refresh. Clears automatically on the next successful poll. |
| `station_missing_coordinates` | Warning | No | `/groups` and `/groups/{id}` return no GPS coordinates for the configured station. | Set the station coordinates in Brandweerrooster / FireServiceRota. Clears automatically once coordinates appear. |

In addition, authentication failures (`401` / `403` / OAuth `400 invalid_grant`) trigger Home Assistant's native **Re-authenticate** repair flow.

---

## Diagnostics Download

To attach safe debugging information to a GitHub issue:

1. Open **Settings → Devices & Services → Brandweerrooster / FireServiceRota**.
2. Click the **⋮** menu next to your station → **Download diagnostics**.

The generated JSON file includes entry metadata, coordinator health/cache sizes, WebSocket status, task/duty/availability code counts, station availability requirement summaries (counts & levels only), and latest incident metadata — while **automatically redacting** credentials, tokens, emails, names, phone numbers, addresses, GPS coordinates, media URLs, notes, and `available_members` / `available_users` lists.

---

## Enabling Debug Logging

Add the following to your `configuration.yaml` and restart Home Assistant (or call `logger.set_level`):

```yaml
logger:
  default: info
  logs:
    custom_components.brandweerrooster: debug
```

---

## Common Issues & FAQ

### Custom Lovelace cards don't update or don't appear
- Restart Home Assistant after installing or updating the integration so the static asset path is registered.
- Perform a **hard browser refresh** (`Ctrl+Shift+R` on Windows/Linux, `Cmd+Shift+R` on macOS) or clear the Companion App frontend cache.

### `Member #12345` appears instead of a user's name on the Station Availability card
- When `/availability_requirements/{id}/schedule` omits user names, the integration fetches paginated `/memberships` and `/users` (up to 10 pages of 100 items) and cross-links IDs automatically (including a targeted `/users?ids=...` fallback).
- Enable debug logging and look for `Could not resolve user names for station ...` to see the counts and field keys returned by your account (no personal names are logged).

### Incident statistics (`get_incident_stats`) show a truncation note
- Queries fetch pages of `50` incidents (up to `50` pages / `2,500` incidents) with a `30s` per-page timeout and one automatic retry on transient timeouts.
- If a later page times out twice or the history limit is reached, the integration returns all collected incidents with `"truncated": true` so the card stays responsive. Try selecting a shorter period (`past_week`, `past_month`, or a custom date range).

### Duplicate alerts are ignored
- This is intentional. The WebSocket pushes the full incident payload again whenever colleagues confirm or decline attendance. The integration deduplicates by `incident_id` (keeping up to `500` seen IDs in memory) and only fires `brandweerrooster_incident` on the first appearance.

### WebSocket ignores an incident
- Check debug logs for `Ignoring WebSocket incident ...`:
  - `non-alert`: only `incident_alert` types are processed.
  - `non-matching groups`: the integration matches the station ID **and** all descendant crew/team group IDs.
  - `user was not alerted`: your `alert_filter` option is set to `alerted_only` and your user/membership was not in `incident_responses`.

### Testing incident TTS without a smart speaker
You can register a temporary virtual `media_player` in `configuration.yaml` to inspect the TTS URL inside a persistent notification:

```yaml
media_player:
  - platform: universal
    name: Test Speaker
    unique_id: test_speaker
    commands:
      play_media:
        action: persistent_notification.create
        data:
          title: "Test Speaker — play_media"
          message: "Type: {{ media_content_type }}\nURL: {{ media_content_id }}"
```

### Reporting a Bug
Open an issue on [GitHub Issues](https://github.com/kdjager/ha-brandweerrooster/issues) and include:
- Your Home Assistant version and integration version
- Whether you use `www.brandweerrooster.nl` or `www.fireservicerota.co.uk`
- Relevant debug log lines and your redacted **Diagnostics** JSON

> **Note:** Because this is an **unofficial** community integration not affiliated with Brandweerrooster / FireServiceRota, please report integration issues here on GitHub rather than contacting Brandweerrooster / FireServiceRota support.
