# Installation & Configuration

This guide covers installing, configuring, updating options, re-authenticating, and reconfiguring **Brandweerrooster / FireServiceRota** in Home Assistant.

> [!IMPORTANT]
> This is an **unofficial** integration and is **not** affiliated with, endorsed by, or maintained by Brandweerrooster / FireServiceRota. It only accesses data and actions exposed via their **official API** using your own account credentials.

---

## Supported Services

Both platforms share the same API v2 architecture and are supported by this single integration — even side by side in the same Home Assistant instance:

| Service | Host | Default Language Context |
| --- | --- | --- |
| **Brandweerrooster** | `www.brandweerrooster.nl` | Netherlands (NL) |
| **FireServiceRota** | `www.fireservicerota.co.uk` | United Kingdom (UK) & international |

Each configured station device automatically displays the matching manufacturer/brand name (`Brandweerrooster` or `FireServiceRota`).

---

## Installation

### Home Assistant Marketplace (Recommended — HA 2026.11+)

Starting with Home Assistant **2026.11**, HACS is built directly into Home Assistant as the **Marketplace**.

1. Open **Settings → Marketplace**.
2. Click the menu (**⋮**) → **Custom repositories** *(if not yet installed from the default catalog)*.
3. Add `https://github.com/kdjager/ha-brandweerrooster` with category **Integration**.
4. Search for **Brandweerrooster / FireServiceRota** and click **Download**.
5. Restart Home Assistant.

### HACS (Home Assistant < 2026.11)

Minimum supported Home Assistant version is **`2026.4.0`** (declared in `hacs.json`).

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kdjager&repository=ha-brandweerrooster&category=integration)

1. Open **HACS → Integrations**.
2. Click **⋮ → Custom repositories**.
3. Add `https://github.com/kdjager/ha-brandweerrooster` with category **Integration**.
4. Download **Brandweerrooster / FireServiceRota** and restart Home Assistant.

### Manual Installation

1. Download or clone the repository from GitHub.
2. Copy `custom_components/brandweerrooster` into your Home Assistant `<config>/custom_components/` directory.
3. Restart Home Assistant.

---

## Initial Setup (UI Config Flow)

1. Navigate to **Settings → Devices & Services → Add Integration**.
2. Search for **Brandweerrooster / FireServiceRota**.
3. Select your **Service** (`www.brandweerrooster.nl` or `www.fireservicerota.co.uk`).
4. Enter your **Email address** and **Password**.
5. If your account belongs to **one** active station, setup finishes immediately.
   If your account belongs to **multiple** active stations (or teams), choose the station you want to monitor from the dropdown.

> **Tip — Multiple Stations or Both Platforms:**
> Repeat **Add Integration** to add additional stations or to monitor both a Brandweerrooster and a FireServiceRota account in the same Home Assistant instance. Entries are uniquely identified per `(host, user_id, group_id)`.

### Accounts Using SSO (Single Sign-On)

This integration authenticates via the Brandweerrooster / FireServiceRota OAuth2 password grant (`/oauth/token`). If your safety region enforces SSO-only login and you do not have a local password, contact your station administrator or Brandweerrooster/FireServiceRota support to check whether password/API credentials can be enabled for your account.

---

## Integration Options

To change options for an existing station, open **Settings → Devices & Services → Brandweerrooster / FireServiceRota**, find your station entry, and click **Configure**.

| Option | Key | Default | Range / Values | Description |
| --- | --- | --- | --- | --- |
| **Alerts to receive** | `alert_filter` | `all_station_alerts` | `all_station_alerts`, `alerted_only` | Choose whether to process every alert for the station or only alerts where your membership/user was specifically alerted. |
| **Polling interval** | `scan_interval` | `5` minutes | `1`–`60` minutes | How often availability, tasks, skills, calendars, and incidents refresh via the REST API. **Real-time WebSocket alerts are unaffected.** |

Changing options automatically reloads the config entry so the new polling interval and alert filter take effect immediately.

### How `alert_filter` Works

- **`all_station_alerts`** (*Always receive all alerts from the station*): Processes every `incident_alert` matching the station or any of its descendant crew/team groups.
- **`alerted_only`** (*Receive only those alerts for which I have been specifically alerted*): Checks `incident_responses` for your `membership_id` or `user_id` (fetching `/incidents/{id}` via REST once if the WebSocket frame omits responses). Incidents where you were not alerted are ignored; if you are alerted later via an escalation, the incident is processed when that alert arrives.

---

## Re-authentication

If your password changes or your OAuth2 token is revoked:

- The integration detects HTTP `401` / `403` (or OAuth2 `400 invalid_grant`) on REST or WebSocket requests and triggers Home Assistant's native **Re-authenticate** repair flow.
- Open the notification/repair card under **Settings → Devices & Services** and enter your updated credentials.
- Re-authentication verifies that you signed in with the **same account** originally configured (`user_id` check). If a different account is entered, the flow aborts with `wrong_account`.
- On success, your existing entities, history, and automations remain intact.

---

## Reconfigure

To switch your service host (`Brandweerrooster` ↔ `FireServiceRota`), update credentials, or switch the monitored station without deleting the entry:

1. Go to **Settings → Devices & Services → Brandweerrooster / FireServiceRota**.
2. Click the **⋮** menu next to the station entry → **Reconfigure**.
3. Update the **Service**, **Email address**, and **Password**.
4. Select the target active station and submit.

If the chosen `(host, user_id, group_id)` is already configured by another entry, the flow aborts with `already_configured`.

---

## Next Steps

- [Entities & Attributes](entities.md)
- [Services, Events & Automations](services-and-automations.md)
- [Custom Lovelace Cards](lovelace-cards.md)
- [Automation Blueprints](blueprints.md)
- [Troubleshooting, Diagnostics & Repairs](troubleshooting.md)
