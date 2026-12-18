/* Copyright (c) 2026 Brandweerrooster
 * SPDX-License-Identifier: MIT
 */

const DOMAIN = "brandweerrooster";
const CARD_TAG = "brandweerrooster-card";
const EDITOR_TAG = "brandweerrooster-card-editor";
const ALERT_CARD_TAG = "brandweerrooster-alert-card";
const ALERT_EDITOR_TAG = "brandweerrooster-alert-card-editor";

const STRINGS = {
  en: {
    defaultTitle: "Brandweerrooster",
    noStation: "No Brandweerrooster station found. Configure the integration first.",
    available: "Available",
    unavailable: "Unavailable",
    unknown: "Unknown",
    until: "Until",
    activeAlert: "Active alert",
    respondUntil: "Respond until",
    confirmResponse: "Confirm",
    declineResponse: "Decline",
    confirmed: "Confirmed",
    declined: "Declined",
    responseSaved: "Response sent.",
    openMaps: "Open in Maps",
    latestIncident: "Latest incident",
    noIncidents: "No recent incidents.",
    availabilitySection: "Update availability",
    fromLabel: "From",
    toLabel: "To",
    preset1h: "+1h",
    preset2h: "+2h",
    preset4h: "+4h",
    presetEndOfDay: "End of day",
    btnAvailable: "Available",
    btnUnavailable: "Unavailable",
    btnClear: "Clear",
    availabilitySaved: "Availability updated.",
    invalidRange: "Select a valid 'From' and 'To' date (To must be after From).",
    kmAway: "km",
    editorStation: "Station",
    editorAutoStation: "Automatic (first station)",
    editorTitle: "Custom title (optional)",
    editorShowAvailability: "Show availability scheduler",
    editorShowLatestIncident: "Show latest incident summary",
    editorShowMapLink: "Show Open in Maps link",
    alertCardDefaultTitle: "Attendance confirmation",
    noActiveAlert: "No active alert",
    standbyHintAutoHide: "Hidden automatically until an alarm is triggered.",
    standbyHintAlwaysVisible:
      "Buttons activate automatically when an alarm is triggered.",
    editorHideWhenInactive: "Hide card when no alert is active",
  },
  nl: {
    defaultTitle: "Brandweerrooster",
    noStation: "Geen Brandweerrooster-kazerne gevonden. Stel eerst de integratie in.",
    available: "Beschikbaar",
    unavailable: "Niet beschikbaar",
    unknown: "Onbekend",
    until: "Tot",
    activeAlert: "Actieve melding",
    respondUntil: "Reageren tot",
    confirmResponse: "Opkomst bevestigen",
    declineResponse: "Opkomst weigeren",
    confirmed: "Bevestigd",
    declined: "Geweigerd",
    responseSaved: "Reactie verstuurd.",
    openMaps: "Open in Maps",
    latestIncident: "Laatste melding",
    noIncidents: "Geen recente meldingen.",
    availabilitySection: "Beschikbaarheid bijwerken",
    fromLabel: "Vanaf",
    toLabel: "Tot",
    preset1h: "+1u",
    preset2h: "+2u",
    preset4h: "+4u",
    presetEndOfDay: "Einde dag",
    btnAvailable: "Beschikbaar",
    btnUnavailable: "Niet beschikbaar",
    btnClear: "Wissen",
    availabilitySaved: "Beschikbaarheid bijgewerkt.",
    invalidRange: "Kies een geldige 'Vanaf'- en 'Tot'-tijd (Tot moet na Vanaf liggen).",
    kmAway: "km",
    editorStation: "Kazerne",
    editorAutoStation: "Automatisch (eerste kazerne)",
    editorTitle: "Aangepaste titel (optioneel)",
    editorShowAvailability: "Beschikbaarheidsplanner tonen",
    editorShowLatestIncident: "Laatste melding tonen",
    editorShowMapLink: "Open in Maps-knop tonen",
    alertCardDefaultTitle: "Opkomst bevestigen",
    noActiveAlert: "Geen actieve melding",
    standbyHintAutoHide:
      "Wordt automatisch verborgen totdat er een melding binnenkomt.",
    standbyHintAlwaysVisible:
      "Knoppen worden automatisch actief zodra er een melding binnenkomt.",
    editorHideWhenInactive: "Kaart verbergen als er geen actieve melding is",
  },
};

function getStrings(hass) {
  const lang = (hass?.language || "en").toLowerCase();
  return lang.startsWith("nl") ? STRINGS.nl : STRINGS.en;
}

function pad2(num) {
  return String(num).padStart(2, "0");
}

function formatDateTimeLocalValue(date) {
  return (
    `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}` +
    `T${pad2(date.getHours())}:${pad2(date.getMinutes())}`
  );
}

function toLocalIsoWithOffset(localValue) {
  if (!localValue) {
    return null;
  }
  const date = new Date(localValue);
  if (Number.isNaN(date.getTime())) {
    return null;
  }
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absMinutes = Math.abs(offsetMinutes);
  const offsetHours = pad2(Math.floor(absMinutes / 60));
  const offsetMins = pad2(absMinutes % 60);
  return (
    `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}` +
    `T${pad2(date.getHours())}:${pad2(date.getMinutes())}:00${sign}${offsetHours}:${offsetMins}`
  );
}

function formatShortTime(isoString, locale) {
  if (!isoString) {
    return "";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return String(isoString);
  }
  const now = new Date();
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();

  if (sameDay) {
    return date.toLocaleTimeString(locale || undefined, {
      hour: "2-digit",
      minute: "2-digit",
    });
  }
  return date.toLocaleString(locale || undefined, {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatPrio(prio) {
  if (!prio) {
    return "";
  }
  return String(prio).toUpperCase().replace(/^(PRIO)(\d+)$/, "$1 $2");
}

function extractStationName(deviceName) {
  if (!deviceName) {
    return "Brandweerrooster";
  }
  const match = /^Brandweerrooster \((.+)\)$/.exec(deviceName);
  return match ? match[1] : deviceName;
}

function resolveConfigEntryId(device) {
  if (!device) {
    return null;
  }
  if (device.config_entry_id) {
    return device.config_entry_id;
  }
  if (Array.isArray(device.config_entries) && device.config_entries.length > 0) {
    return device.config_entries[0];
  }
  if (Array.isArray(device.identifiers)) {
    const match = device.identifiers.find(
      (item) => Array.isArray(item) && item[0] === DOMAIN && item[1]
    );
    if (match) {
      return match[1];
    }
  }
  return null;
}

function discoverStations(hass) {
  const byDevice = new Map();
  const entities = hass?.entities || {};
  const devices = hass?.devices || {};

  for (const [entityId, reg] of Object.entries(entities)) {
    if (!reg || reg.platform !== DOMAIN || !reg.device_id) {
      continue;
    }
    let station = byDevice.get(reg.device_id);
    if (!station) {
      const device = devices[reg.device_id];
      station = {
        deviceId: reg.device_id,
        name: extractStationName(device?.name_by_user || device?.name),
        configEntryId: resolveConfigEntryId(device),
        availabilityEntityId: null,
        latestIncidentEntityId: null,
        activeAlertEntityId: null,
      };
      byDevice.set(reg.device_id, station);
    }

    const key = reg.translation_key;
    if (
      entityId.startsWith("sensor.") &&
      (key === "availability" ||
        entityId.endsWith("_availability") ||
        entityId.endsWith("_beschikbaarheid"))
    ) {
      station.availabilityEntityId = entityId;
    } else if (
      entityId.startsWith("sensor.") &&
      (key === "latest_incident" ||
        entityId.endsWith("_latest_incident") ||
        entityId.endsWith("_laatste_melding"))
    ) {
      station.latestIncidentEntityId = entityId;
    } else if (
      entityId.startsWith("binary_sensor.") &&
      (key === "active_alert" ||
        entityId.endsWith("_active_alert") ||
        entityId.endsWith("_actieve_melding"))
    ) {
      station.activeAlertEntityId = entityId;
    }
  }

  return Array.from(byDevice.values()).sort((a, b) =>
    a.name.localeCompare(b.name)
  );
}

function resolveTargetStation(hass, config) {
  const stations = discoverStations(hass);
  if (stations.length === 0) {
    return null;
  }
  if (config?.device_id) {
    const match = stations.find((s) => s.deviceId === config.device_id);
    if (match) {
      return match;
    }
  }
  if (config?.entity && hass?.entities?.[config.entity]?.device_id) {
    const targetDevice = hass.entities[config.entity].device_id;
    const match = stations.find((s) => s.deviceId === targetDevice);
    if (match) {
      return match;
    }
  }
  return stations[0];
}

function isSafeHttpsUrl(url) {
  return typeof url === "string" && url.startsWith("https://");
}

const CARD_STYLES = `
  :host {
    display: block;
  }
  ha-card {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .hidden {
    display: none !important;
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
  }
  .title-wrap {
    min-width: 0;
  }
  .title {
    margin: 0;
    font-size: 1.15rem;
    font-weight: 600;
    color: var(--primary-text-color);
    line-height: 1.3;
  }
  .subtitle {
    margin-top: 2px;
    font-size: 0.85rem;
    color: var(--secondary-text-color);
  }
  .status-pill {
    flex-shrink: 0;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.01em;
  }
  .status-pill.is-available {
    background: color-mix(in srgb, var(--success-color, #43a047) 18%, transparent);
    color: var(--success-color, #2e7d32);
  }
  .status-pill.is-unavailable {
    background: color-mix(in srgb, var(--error-color, #db4437) 16%, transparent);
    color: var(--error-color, #c62828);
  }
  .status-pill.is-unknown {
    background: color-mix(in srgb, var(--secondary-text-color) 16%, transparent);
    color: var(--secondary-text-color);
  }
  .empty-state {
    padding: 12px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--warning-color, #ffa600) 14%, transparent);
    color: var(--primary-text-color);
    font-size: 0.9rem;
  }
  .alert-box {
    border-radius: 12px;
    padding: 14px;
    background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
    border: 1px solid color-mix(in srgb, var(--error-color, #db4437) 45%, transparent);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .alert-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .alert-badges {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
  }
  .badge-alert {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .badge-prio {
    background: color-mix(in srgb, var(--warning-color, #ff9800) 24%, transparent);
    color: var(--primary-text-color);
  }
  .badge-response {
    background: color-mix(in srgb, var(--primary-color) 18%, transparent);
    color: var(--primary-color);
  }
  .alert-deadline {
    font-size: 0.8rem;
    color: var(--secondary-text-color);
    font-weight: 500;
  }
  .incident-body {
    font-size: 0.95rem;
    font-weight: 500;
    color: var(--primary-text-color);
    line-height: 1.4;
    word-break: break-word;
  }
  .incident-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
    font-size: 0.82rem;
    color: var(--secondary-text-color);
    align-items: center;
  }
  .maps-link {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--primary-color);
    font-weight: 600;
    text-decoration: none;
    font-size: 0.82rem;
  }
  .maps-link:hover {
    text-decoration: underline;
  }
  .response-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-top: 2px;
  }
  .section {
    border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.2));
    padding-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .section-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .section-title {
    font-size: 0.85rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--secondary-text-color);
  }
  .presets {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .chip {
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    background: transparent;
    color: var(--primary-text-color);
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 0.78rem;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
  }
  .chip:hover {
    border-color: var(--primary-color);
    color: var(--primary-color);
  }
  .range-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 10px;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .field label {
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--secondary-text-color);
  }
  .field input {
    width: 100%;
    box-sizing: border-box;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    background: var(--card-background-color, var(--ha-card-background, transparent));
    color: var(--primary-text-color);
    font-family: inherit;
    font-size: 0.88rem;
  }
  .field input:focus {
    outline: none;
    border-color: var(--primary-color);
  }
  .action-row {
    display: grid;
    grid-template-columns: 1fr 1fr auto;
    gap: 8px;
  }
  .btn {
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    font-family: inherit;
    font-size: 0.86rem;
    font-weight: 600;
    cursor: pointer;
    transition: opacity 0.15s ease;
  }
  .btn:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }
  .btn-confirm {
    background: var(--success-color, #43a047);
    color: #fff;
  }
  .btn-decline {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .btn-secondary {
    background: color-mix(in srgb, var(--secondary-text-color) 16%, transparent);
    color: var(--primary-text-color);
  }
  .feedback {
    font-size: 0.82rem;
    padding: 7px 10px;
    border-radius: 8px;
  }
  .feedback.is-error {
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent);
    color: var(--error-color, #c62828);
  }
  .feedback.is-success {
    background: color-mix(in srgb, var(--success-color, #43a047) 14%, transparent);
    color: var(--success-color, #2e7d32);
  }
`;

class BrandweerroosterCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {
      show_availability_controls: true,
      show_latest_incident: true,
      show_map_link: true,
    };
    this._hass = null;
    this._domReady = false;
    this._inputsInitialized = false;
    this._busy = false;
    this._feedbackTimers = {};
    this._refs = {};
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const stations = discoverStations(hass);
    return {
      ...(stations.length > 0 ? { device_id: stations[0].deviceId } : {}),
      show_availability_controls: true,
      show_latest_incident: true,
      show_map_link: true,
    };
  }

  setConfig(config) {
    this._config = {
      show_availability_controls: true,
      show_latest_incident: true,
      show_map_link: true,
      ...(config || {}),
    };
    if (this._domReady) {
      this._render();
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    if (!this._inputsInitialized) {
      this._applyPresetHours(1);
      this._inputsInitialized = true;
    }
    this._render();
  }

  getCardSize() {
    let size = 2;
    if (this._config.show_latest_incident) {
      size += 2;
    }
    if (this._config.show_availability_controls) {
      size += 3;
    }
    return size;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
    };
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = CARD_STYLES;

    const card = document.createElement("ha-card");
    card.innerHTML = `
      <div class="header">
        <div class="title-wrap">
          <h2 class="title" data-ref="title"></h2>
          <div class="subtitle hidden" data-ref="subtitle"></div>
        </div>
        <div class="status-pill is-unknown" data-ref="statusPill"></div>
      </div>

      <div class="empty-state hidden" data-ref="noStation"></div>

      <div class="alert-box hidden" data-ref="alertBox">
        <div class="alert-top">
          <div class="alert-badges">
            <span class="badge badge-alert" data-ref="alertLabel"></span>
            <span class="badge badge-prio hidden" data-ref="alertPrio"></span>
            <span class="badge badge-response hidden" data-ref="alertResponseBadge"></span>
          </div>
          <span class="alert-deadline hidden" data-ref="alertDeadline"></span>
        </div>
        <div class="incident-body" data-ref="alertBody"></div>
        <div class="incident-meta">
          <span class="hidden" data-ref="alertAddress"></span>
          <span class="hidden" data-ref="alertDistance"></span>
          <a class="maps-link hidden" target="_blank" rel="noopener noreferrer" data-ref="alertMaps"></a>
        </div>
        <div class="response-actions">
          <button type="button" class="btn btn-confirm" data-ref="btnConfirm"></button>
          <button type="button" class="btn btn-decline" data-ref="btnDecline"></button>
        </div>
        <div class="feedback hidden" data-ref="alertFeedback"></div>
      </div>

      <div class="section hidden" data-ref="latestSection">
        <div class="section-header">
          <span class="section-title" data-ref="latestTitle"></span>
          <span class="alert-deadline hidden" data-ref="latestTime"></span>
        </div>
        <div class="incident-body" data-ref="latestBody"></div>
        <div class="incident-meta hidden" data-ref="latestMeta">
          <span class="hidden" data-ref="latestAddress"></span>
          <span class="hidden" data-ref="latestDistance"></span>
          <a class="maps-link hidden" target="_blank" rel="noopener noreferrer" data-ref="latestMaps"></a>
        </div>
      </div>

      <div class="section hidden" data-ref="availabilitySection">
        <div class="section-header">
          <span class="section-title" data-ref="availabilityTitle"></span>
        </div>
        <div class="presets">
          <button type="button" class="chip" data-preset="1" data-ref="preset1h"></button>
          <button type="button" class="chip" data-preset="2" data-ref="preset2h"></button>
          <button type="button" class="chip" data-preset="4" data-ref="preset4h"></button>
          <button type="button" class="chip" data-preset="eod" data-ref="presetEndOfDay"></button>
        </div>
        <div class="range-grid">
          <div class="field">
            <label data-ref="fromLabel"></label>
            <input type="datetime-local" data-ref="fromInput" />
          </div>
          <div class="field">
            <label data-ref="toLabel"></label>
            <input type="datetime-local" data-ref="toInput" />
          </div>
        </div>
        <div class="action-row">
          <button type="button" class="btn btn-confirm" data-ref="btnAvailable"></button>
          <button type="button" class="btn btn-decline" data-ref="btnUnavailable"></button>
          <button type="button" class="btn btn-secondary" data-ref="btnClear"></button>
        </div>
        <div class="feedback hidden" data-ref="availabilityFeedback"></div>
      </div>
    `;

    this.shadowRoot.append(style, card);

    for (const el of card.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    for (const chip of card.querySelectorAll("[data-preset]")) {
      chip.addEventListener("click", () => {
        const preset = chip.dataset.preset;
        if (preset === "eod") {
          this._applyPresetEndOfDay();
        } else {
          this._applyPresetHours(Number(preset));
        }
      });
    }

    this._refs.btnConfirm.addEventListener("click", () =>
      this._handleIncidentResponse("acknowledged")
    );
    this._refs.btnDecline.addEventListener("click", () =>
      this._handleIncidentResponse("rejected")
    );
    this._refs.btnAvailable.addEventListener("click", () =>
      this._handleSetAvailability("available")
    );
    this._refs.btnUnavailable.addEventListener("click", () =>
      this._handleSetAvailability("unavailable")
    );
    this._refs.btnClear.addEventListener("click", () =>
      this._handleSetAvailability("clear")
    );
  }

  _applyPresetHours(hours) {
    const start = new Date();
    start.setSeconds(0, 0);
    const end = new Date(start.getTime() + hours * 3600 * 1000);
    this._refs.fromInput.value = formatDateTimeLocalValue(start);
    this._refs.toInput.value = formatDateTimeLocalValue(end);
  }

  _applyPresetEndOfDay() {
    const start = new Date();
    start.setSeconds(0, 0);
    const end = new Date(start);
    end.setDate(end.getDate() + 1);
    end.setHours(0, 0, 0, 0);
    this._refs.fromInput.value = formatDateTimeLocalValue(start);
    this._refs.toInput.value = formatDateTimeLocalValue(end);
  }

  _showFeedback(refName, message, isError = false) {
    const el = this._refs[refName];
    if (!el) {
      return;
    }
    el.textContent = message;
    el.classList.remove("hidden", "is-error", "is-success");
    el.classList.add(isError ? "is-error" : "is-success");
    if (this._feedbackTimers[refName]) {
      clearTimeout(this._feedbackTimers[refName]);
      delete this._feedbackTimers[refName];
    }
    if (!isError) {
      this._feedbackTimers[refName] = setTimeout(() => {
        el.classList.add("hidden");
        delete this._feedbackTimers[refName];
      }, 4000);
    }
  }

  _setBusy(busy) {
    this._busy = busy;
    for (const key of [
      "btnConfirm",
      "btnDecline",
      "btnAvailable",
      "btnUnavailable",
      "btnClear",
    ]) {
      if (this._refs[key]) {
        this._refs[key].disabled = busy;
      }
    }
  }

  async _handleIncidentResponse(status) {
    if (!this._hass || this._busy) {
      return;
    }
    const t = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    if (!station) {
      return;
    }

    const alertState = station.activeAlertEntityId
      ? this._hass.states[station.activeAlertEntityId]
      : null;
    const payload = { status };
    if (station.configEntryId) {
      payload.config_entry_id = station.configEntryId;
    }
    if (alertState?.attributes?.incident_id) {
      payload.incident_id = Number(alertState.attributes.incident_id);
    }

    this._setBusy(true);
    try {
      await this._hass.callService(DOMAIN, "respond_to_incident", payload);
      this._showFeedback("alertFeedback", t.responseSaved, false);
    } catch (err) {
      this._showFeedback("alertFeedback", err?.message || String(err), true);
    } finally {
      this._setBusy(false);
    }
  }

  async _handleSetAvailability(mode) {
    if (!this._hass || this._busy) {
      return;
    }
    const t = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    if (!station) {
      return;
    }

    const startIso = toLocalIsoWithOffset(this._refs.fromInput.value);
    const endIso = toLocalIsoWithOffset(this._refs.toInput.value);
    if (!startIso || !endIso || new Date(endIso) <= new Date(startIso)) {
      this._showFeedback("availabilityFeedback", t.invalidRange, true);
      return;
    }

    const payload = {
      available: mode,
      start_time: startIso,
      end_time: endIso,
    };
    if (station.configEntryId) {
      payload.config_entry_id = station.configEntryId;
    }

    this._setBusy(true);
    try {
      await this._hass.callService(DOMAIN, "set_availability", payload);
      this._showFeedback("availabilityFeedback", t.availabilitySaved, false);
    } catch (err) {
      this._showFeedback(
        "availabilityFeedback",
        err?.message || String(err),
        true
      );
    } finally {
      this._setBusy(false);
    }
  }

  _updateIncidentDisplay(prefix, attrs, fallbackBody, showMapLink, t) {
    const bodyEl = this._refs[`${prefix}Body`];
    const addrEl = this._refs[`${prefix}Address`];
    const distEl = this._refs[`${prefix}Distance`];
    const mapsEl = this._refs[`${prefix}Maps`];

    bodyEl.textContent = attrs?.body || attrs?.description || fallbackBody || "";

    const addressText = attrs?.formatted_address || attrs?.location || "";
    addrEl.textContent = addressText;
    addrEl.classList.toggle("hidden", !addressText);

    const dist = attrs?.distance_from_station_km;
    if (typeof dist === "number" && Number.isFinite(dist)) {
      distEl.textContent = `${dist} ${t.kmAway}`;
      distEl.classList.remove("hidden");
    } else {
      distEl.classList.add("hidden");
    }

    if (showMapLink && isSafeHttpsUrl(attrs?.maps_url)) {
      mapsEl.href = attrs.maps_url;
      mapsEl.textContent = t.openMaps;
      mapsEl.classList.remove("hidden");
    } else {
      mapsEl.removeAttribute("href");
      mapsEl.classList.add("hidden");
    }
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }

    const t = getStrings(this._hass);
    const locale = this._hass.language;
    const station = resolveTargetStation(this._hass, this._config);
    const r = this._refs;

    r.title.textContent =
      this._config.title || station?.name || t.defaultTitle;

    if (!station) {
      r.noStation.textContent = t.noStation;
      r.noStation.classList.remove("hidden");
      r.subtitle.classList.add("hidden");
      r.statusPill.textContent = t.unknown;
      r.statusPill.className = "status-pill is-unknown";
      r.alertBox.classList.add("hidden");
      r.latestSection.classList.add("hidden");
      r.availabilitySection.classList.add("hidden");
      return;
    }

    r.noStation.classList.add("hidden");

    // Availability header
    const availState = station.availabilityEntityId
      ? this._hass.states[station.availabilityEntityId]
      : null;
    const availValue = availState?.state;
    if (availValue === "available") {
      r.statusPill.textContent = t.available;
      r.statusPill.className = "status-pill is-available";
    } else if (availValue === "unavailable") {
      r.statusPill.textContent = t.unavailable;
      r.statusPill.className = "status-pill is-unavailable";
    } else {
      r.statusPill.textContent = t.unknown;
      r.statusPill.className = "status-pill is-unknown";
    }

    const nextChange = availState?.attributes?.next_change;
    if (nextChange) {
      r.subtitle.textContent = `${t.until} ${formatShortTime(nextChange, locale)}`;
      r.subtitle.classList.remove("hidden");
    } else {
      r.subtitle.classList.add("hidden");
    }

    // Active alert banner
    const activeState = station.activeAlertEntityId
      ? this._hass.states[station.activeAlertEntityId]
      : null;
    const isAlertActive = activeState?.state === "on";
    const showMapLink = this._config.show_map_link !== false;

    if (isAlertActive) {
      const attrs = activeState.attributes || {};
      r.alertBox.classList.remove("hidden");
      r.alertLabel.textContent = t.activeAlert;

      const prioText = formatPrio(attrs.prio);
      r.alertPrio.textContent = prioText;
      r.alertPrio.classList.toggle("hidden", !prioText);

      const respStatus = attrs.my_response_status;
      if (respStatus === "acknowledged") {
        r.alertResponseBadge.textContent = t.confirmed;
        r.alertResponseBadge.classList.remove("hidden");
      } else if (respStatus === "rejected") {
        r.alertResponseBadge.textContent = t.declined;
        r.alertResponseBadge.classList.remove("hidden");
      } else {
        r.alertResponseBadge.classList.add("hidden");
      }

      if (attrs.can_respond_until) {
        r.alertDeadline.textContent = `${t.respondUntil} ${formatShortTime(
          attrs.can_respond_until,
          locale
        )}`;
        r.alertDeadline.classList.remove("hidden");
      } else {
        r.alertDeadline.classList.add("hidden");
      }

      this._updateIncidentDisplay("alert", attrs, "", showMapLink, t);
      r.btnConfirm.textContent = t.confirmResponse;
      r.btnDecline.textContent = t.declineResponse;
    } else {
      r.alertBox.classList.add("hidden");
    }

    // Latest incident summary (when not currently showing active alert)
    const showLatest =
      this._config.show_latest_incident !== false && !isAlertActive;
    if (showLatest) {
      const latestState = station.latestIncidentEntityId
        ? this._hass.states[station.latestIncidentEntityId]
        : null;
      const attrs = latestState?.attributes || {};
      const hasIncident =
        latestState &&
        latestState.state &&
        latestState.state !== "unknown" &&
        latestState.state !== "unavailable";

      r.latestSection.classList.remove("hidden");
      r.latestTitle.textContent = t.latestIncident;

      if (hasIncident) {
        if (attrs.created_at) {
          r.latestTime.textContent = formatShortTime(attrs.created_at, locale);
          r.latestTime.classList.remove("hidden");
        } else {
          r.latestTime.classList.add("hidden");
        }
        this._updateIncidentDisplay(
          "latest",
          attrs,
          latestState.state,
          showMapLink,
          t
        );
        r.latestMeta.classList.remove("hidden");
      } else {
        r.latestTime.classList.add("hidden");
        r.latestBody.textContent = t.noIncidents;
        r.latestMeta.classList.add("hidden");
      }
    } else {
      r.latestSection.classList.add("hidden");
    }

    // Availability scheduler
    if (this._config.show_availability_controls !== false) {
      r.availabilitySection.classList.remove("hidden");
      r.availabilityTitle.textContent = t.availabilitySection;
      r.fromLabel.textContent = t.fromLabel;
      r.toLabel.textContent = t.toLabel;
      r.preset1h.textContent = t.preset1h;
      r.preset2h.textContent = t.preset2h;
      r.preset4h.textContent = t.preset4h;
      r.presetEndOfDay.textContent = t.presetEndOfDay;
      r.btnAvailable.textContent = t.btnAvailable;
      r.btnUnavailable.textContent = t.btnUnavailable;
      r.btnClear.textContent = t.btnClear;
    } else {
      r.availabilitySection.classList.add("hidden");
    }
  }
}

const EDITOR_STYLES = `
  :host {
    display: block;
  }
  .editor {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 8px 0;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .field label {
    font-size: 0.85rem;
    font-weight: 500;
    color: var(--primary-text-color);
  }
  .field select,
  .field input[type="text"] {
    width: 100%;
    box-sizing: border-box;
    padding: 8px 10px;
    border-radius: 6px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    background: var(--card-background-color, transparent);
    color: var(--primary-text-color);
    font-family: inherit;
    font-size: 0.92rem;
  }
  .toggle-row {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 0.92rem;
    color: var(--primary-text-color);
    cursor: pointer;
  }
`;

class BrandweerroosterCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._domReady = false;
    this._refs = {};
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._ensureDom();
    this._syncValues();
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._syncStations();
    this._syncValues();
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = EDITOR_STYLES;

    const root = document.createElement("div");
    root.className = "editor";
    root.innerHTML = `
      <div class="field">
        <label data-ref="stationLabel"></label>
        <select data-ref="stationSelect"></select>
      </div>
      <div class="field">
        <label data-ref="titleLabel"></label>
        <input type="text" data-ref="titleInput" />
      </div>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showAvailability" />
        <span data-ref="showAvailabilityLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showLatestIncident" />
        <span data-ref="showLatestIncidentLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showMapLink" />
        <span data-ref="showMapLinkLabel"></span>
      </label>
    `;

    this.shadowRoot.append(style, root);
    for (const el of root.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    this._refs.stationSelect.addEventListener("change", () => {
      const value = this._refs.stationSelect.value;
      const next = { ...this._config };
      delete next.entity;
      if (value) {
        next.device_id = value;
      } else {
        delete next.device_id;
      }
      this._emitConfig(next);
    });

    this._refs.titleInput.addEventListener("input", () => {
      const next = { ...this._config };
      const title = this._refs.titleInput.value.trim();
      if (title) {
        next.title = title;
      } else {
        delete next.title;
      }
      this._emitConfig(next);
    });

    this._refs.showAvailability.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_availability_controls: this._refs.showAvailability.checked,
      });
    });

    this._refs.showLatestIncident.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_latest_incident: this._refs.showLatestIncident.checked,
      });
    });

    this._refs.showMapLink.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_map_link: this._refs.showMapLink.checked,
      });
    });
  }

  _syncStations() {
    if (!this._domReady) {
      return;
    }
    const t = getStrings(this._hass);
    const stations = discoverStations(this._hass);
    const select = this._refs.stationSelect;
    const desiredKeys = ["", ...stations.map((s) => s.deviceId)].join("|");

    if (select.dataset.keys !== desiredKeys) {
      select.dataset.keys = desiredKeys;
      select.replaceChildren();

      const autoOption = document.createElement("option");
      autoOption.value = "";
      autoOption.textContent = t.editorAutoStation;
      select.appendChild(autoOption);

      for (const station of stations) {
        const option = document.createElement("option");
        option.value = station.deviceId;
        option.textContent = station.name;
        select.appendChild(option);
      }
    }
  }

  _syncValues() {
    if (!this._domReady) {
      return;
    }
    const t = getStrings(this._hass);
    const r = this._refs;

    r.stationLabel.textContent = t.editorStation;
    r.titleLabel.textContent = t.editorTitle;
    r.showAvailabilityLabel.textContent = t.editorShowAvailability;
    r.showLatestIncidentLabel.textContent = t.editorShowLatestIncident;
    r.showMapLinkLabel.textContent = t.editorShowMapLink;

    r.stationSelect.value = this._config.device_id || "";
    if (this.shadowRoot.activeElement !== r.titleInput) {
      r.titleInput.value = this._config.title || "";
    }
    r.showAvailability.checked =
      this._config.show_availability_controls !== false;
    r.showLatestIncident.checked = this._config.show_latest_incident !== false;
    r.showMapLink.checked = this._config.show_map_link !== false;
  }

  _emitConfig(config) {
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config },
        bubbles: true,
        composed: true,
      })
    );
  }
}

const ALERT_CARD_STYLES = `
  :host {
    display: block;
  }
  ha-card {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    transition: border-color 0.2s ease, background-color 0.2s ease;
  }
  ha-card.is-active {
    border: 2px solid var(--error-color, #db4437);
    background: color-mix(in srgb, var(--error-color, #db4437) 7%, var(--ha-card-background, var(--card-background-color, #fff)));
  }
  ha-card.is-standby {
    opacity: 0.85;
  }
  .hidden {
    display: none !important;
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }
  .title-wrap {
    min-width: 0;
  }
  .title {
    margin: 0;
    font-size: 1.08rem;
    font-weight: 600;
    color: var(--primary-text-color);
    line-height: 1.3;
  }
  .deadline {
    margin-top: 2px;
    font-size: 0.8rem;
    color: var(--secondary-text-color);
    font-weight: 500;
  }
  .badges {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
    justify-content: flex-end;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
  }
  .badge-alert {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .badge-standby {
    background: color-mix(in srgb, var(--secondary-text-color) 16%, transparent);
    color: var(--secondary-text-color);
  }
  .badge-prio {
    background: color-mix(in srgb, var(--warning-color, #ff9800) 24%, transparent);
    color: var(--primary-text-color);
  }
  .badge-response {
    background: color-mix(in srgb, var(--primary-color) 18%, transparent);
    color: var(--primary-color);
  }
  .incident-body {
    font-size: 0.96rem;
    font-weight: 500;
    color: var(--primary-text-color);
    line-height: 1.4;
    word-break: break-word;
  }
  .incident-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 14px;
    font-size: 0.82rem;
    color: var(--secondary-text-color);
    align-items: center;
  }
  .maps-link {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--primary-color);
    font-weight: 600;
    text-decoration: none;
    font-size: 0.82rem;
  }
  .maps-link:hover {
    text-decoration: underline;
  }
  .standby-hint {
    font-size: 0.84rem;
    color: var(--secondary-text-color);
    line-height: 1.4;
  }
  .empty-state {
    padding: 10px 12px;
    border-radius: 8px;
    background: color-mix(in srgb, var(--warning-color, #ffa600) 14%, transparent);
    color: var(--primary-text-color);
    font-size: 0.88rem;
  }
  .response-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .btn {
    border: none;
    border-radius: 10px;
    padding: 12px 14px;
    font-family: inherit;
    font-size: 0.92rem;
    font-weight: 600;
    cursor: pointer;
    transition: opacity 0.15s ease, box-shadow 0.15s ease;
  }
  .btn:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
  .btn-confirm {
    background: var(--success-color, #43a047);
    color: #fff;
  }
  .btn-decline {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .btn.is-selected {
    box-shadow: 0 0 0 2px var(--card-background-color, #fff), 0 0 0 4px var(--primary-text-color);
  }
  .feedback {
    font-size: 0.82rem;
    padding: 7px 10px;
    border-radius: 8px;
  }
  .feedback.is-error {
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent);
    color: var(--error-color, #c62828);
  }
  .feedback.is-success {
    background: color-mix(in srgb, var(--success-color, #43a047) 14%, transparent);
    color: var(--success-color, #2e7d32);
  }
`;

class BrandweerroosterAlertCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.connectedWhileHidden = true;
    this._config = {
      hide_when_inactive: true,
      show_map_link: true,
    };
    this._hass = null;
    this._preview = false;
    this._editMode = false;
    this._domReady = false;
    this._busy = false;
    this._feedbackTimer = null;
    this._refs = {};
  }

  static getConfigElement() {
    return document.createElement(ALERT_EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const stations = discoverStations(hass);
    return {
      ...(stations.length > 0 ? { device_id: stations[0].deviceId } : {}),
      hide_when_inactive: true,
      show_map_link: true,
    };
  }

  setConfig(config) {
    this._config = {
      hide_when_inactive: true,
      show_map_link: true,
      ...(config || {}),
    };
    if (this._domReady) {
      this._render();
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._render();
  }

  get preview() {
    return this._preview;
  }

  set preview(value) {
    const next = Boolean(value);
    if (next === this._preview) {
      return;
    }
    this._preview = next;
    if (this._domReady) {
      this._render();
    }
  }

  get editMode() {
    return this._editMode;
  }

  set editMode(value) {
    const next = Boolean(value);
    if (next === this._editMode) {
      return;
    }
    this._editMode = next;
    if (this._domReady) {
      this._render();
    }
  }

  getCardSize() {
    return this.hidden ? 0 : 3;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
    };
  }

  _updateVisibility(shouldHide) {
    const hidden = Boolean(shouldHide);
    if (hidden !== this.hidden) {
      this.style.display = hidden ? "none" : "";
      this.toggleAttribute("hidden", hidden);
      this.dispatchEvent(
        new CustomEvent("card-visibility-changed", {
          detail: { value: !hidden },
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = ALERT_CARD_STYLES;

    const card = document.createElement("ha-card");
    card.innerHTML = `
      <div class="header">
        <div class="title-wrap">
          <h2 class="title" data-ref="title"></h2>
          <div class="deadline hidden" data-ref="deadline"></div>
        </div>
        <div class="badges">
          <span class="badge badge-standby" data-ref="statusBadge"></span>
          <span class="badge badge-prio hidden" data-ref="prioBadge"></span>
          <span class="badge badge-response hidden" data-ref="responseBadge"></span>
        </div>
      </div>

      <div class="empty-state hidden" data-ref="noStation"></div>

      <div class="incident-body hidden" data-ref="body"></div>
      <div class="incident-meta hidden" data-ref="meta">
        <span class="hidden" data-ref="address"></span>
        <span class="hidden" data-ref="distance"></span>
        <a class="maps-link hidden" target="_blank" rel="noopener noreferrer" data-ref="maps"></a>
      </div>

      <div class="standby-hint hidden" data-ref="standbyHint"></div>

      <div class="response-actions">
        <button type="button" class="btn btn-confirm" data-ref="btnConfirm" disabled></button>
        <button type="button" class="btn btn-decline" data-ref="btnDecline" disabled></button>
      </div>
      <div class="feedback hidden" data-ref="feedback"></div>
    `;

    this.shadowRoot.append(style, card);
    this._refs.card = card;
    for (const el of card.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    this._refs.btnConfirm.addEventListener("click", () =>
      this._handleIncidentResponse("acknowledged")
    );
    this._refs.btnDecline.addEventListener("click", () =>
      this._handleIncidentResponse("rejected")
    );
  }

  _showFeedback(message, isError = false) {
    const el = this._refs.feedback;
    if (!el) {
      return;
    }
    el.textContent = message;
    el.classList.remove("hidden", "is-error", "is-success");
    el.classList.add(isError ? "is-error" : "is-success");
    if (this._feedbackTimer) {
      clearTimeout(this._feedbackTimer);
      this._feedbackTimer = null;
    }
    if (!isError) {
      this._feedbackTimer = setTimeout(() => {
        el.classList.add("hidden");
        this._feedbackTimer = null;
      }, 4000);
    }
  }

  async _handleIncidentResponse(status) {
    if (!this._hass || this._busy) {
      return;
    }
    const station = resolveTargetStation(this._hass, this._config);
    if (!station) {
      return;
    }
    const alertState = station.activeAlertEntityId
      ? this._hass.states[station.activeAlertEntityId]
      : null;
    if (alertState?.state !== "on") {
      return;
    }

    const t = getStrings(this._hass);
    const payload = { status };
    if (station.configEntryId) {
      payload.config_entry_id = station.configEntryId;
    }
    if (alertState.attributes?.incident_id) {
      payload.incident_id = Number(alertState.attributes.incident_id);
    }

    this._busy = true;
    this._refs.btnConfirm.disabled = true;
    this._refs.btnDecline.disabled = true;
    try {
      await this._hass.callService(DOMAIN, "respond_to_incident", payload);
      this._showFeedback(t.responseSaved, false);
    } catch (err) {
      this._showFeedback(err?.message || String(err), true);
    } finally {
      this._busy = false;
      this._render();
    }
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }

    const t = getStrings(this._hass);
    const locale = this._hass.language;
    const station = resolveTargetStation(this._hass, this._config);
    const alertState = station?.activeAlertEntityId
      ? this._hass.states[station.activeAlertEntityId]
      : null;
    const isAlertActive = alertState?.state === "on";
    const hideWhenInactive = this._config.hide_when_inactive !== false;
    const isPreview = Boolean(this._preview || this._editMode);
    const shouldHide = hideWhenInactive && !isAlertActive && !isPreview;

    this._updateVisibility(shouldHide);
    if (shouldHide) {
      return;
    }

    const r = this._refs;
    r.title.textContent =
      this._config.title || station?.name || t.alertCardDefaultTitle;
    r.btnConfirm.textContent = t.confirmResponse;
    r.btnDecline.textContent = t.declineResponse;

    if (!station) {
      r.card.className = "is-standby";
      r.statusBadge.textContent = t.noActiveAlert;
      r.statusBadge.className = "badge badge-standby";
      r.prioBadge.classList.add("hidden");
      r.responseBadge.classList.add("hidden");
      r.deadline.classList.add("hidden");
      r.noStation.textContent = t.noStation;
      r.noStation.classList.remove("hidden");
      r.body.classList.add("hidden");
      r.meta.classList.add("hidden");
      r.standbyHint.classList.add("hidden");
      r.btnConfirm.disabled = true;
      r.btnDecline.disabled = true;
      r.btnConfirm.classList.remove("is-selected");
      r.btnDecline.classList.remove("is-selected");
      return;
    }

    r.noStation.classList.add("hidden");

    if (!isAlertActive) {
      r.card.className = "is-standby";
      r.statusBadge.textContent = t.noActiveAlert;
      r.statusBadge.className = "badge badge-standby";
      r.prioBadge.classList.add("hidden");
      r.responseBadge.classList.add("hidden");
      r.deadline.classList.add("hidden");
      r.body.classList.add("hidden");
      r.meta.classList.add("hidden");
      r.standbyHint.textContent = hideWhenInactive
        ? t.standbyHintAutoHide
        : t.standbyHintAlwaysVisible;
      r.standbyHint.classList.remove("hidden");
      r.btnConfirm.disabled = true;
      r.btnDecline.disabled = true;
      r.btnConfirm.classList.remove("is-selected");
      r.btnDecline.classList.remove("is-selected");
      return;
    }

    const attrs = alertState.attributes || {};
    r.card.className = "is-active";
    r.standbyHint.classList.add("hidden");
    r.statusBadge.textContent = t.activeAlert;
    r.statusBadge.className = "badge badge-alert";

    const prioText = formatPrio(attrs.prio);
    r.prioBadge.textContent = prioText;
    r.prioBadge.classList.toggle("hidden", !prioText);

    const respStatus = attrs.my_response_status;
    if (respStatus === "acknowledged") {
      r.responseBadge.textContent = t.confirmed;
      r.responseBadge.classList.remove("hidden");
    } else if (respStatus === "rejected") {
      r.responseBadge.textContent = t.declined;
      r.responseBadge.classList.remove("hidden");
    } else {
      r.responseBadge.classList.add("hidden");
    }

    if (attrs.can_respond_until) {
      r.deadline.textContent = `${t.respondUntil} ${formatShortTime(
        attrs.can_respond_until,
        locale
      )}`;
      r.deadline.classList.remove("hidden");
    } else {
      r.deadline.classList.add("hidden");
    }

    const bodyText = attrs.body || attrs.description || "";
    r.body.textContent = bodyText;
    r.body.classList.toggle("hidden", !bodyText);

    const addressText = attrs.formatted_address || attrs.location || "";
    r.address.textContent = addressText;
    r.address.classList.toggle("hidden", !addressText);

    const dist = attrs.distance_from_station_km;
    if (typeof dist === "number" && Number.isFinite(dist)) {
      r.distance.textContent = `${dist} ${t.kmAway}`;
      r.distance.classList.remove("hidden");
    } else {
      r.distance.classList.add("hidden");
    }

    const showMapLink = this._config.show_map_link !== false;
    if (showMapLink && isSafeHttpsUrl(attrs.maps_url)) {
      r.maps.href = attrs.maps_url;
      r.maps.textContent = t.openMaps;
      r.maps.classList.remove("hidden");
    } else {
      r.maps.removeAttribute("href");
      r.maps.classList.add("hidden");
    }

    const hasMeta =
      !r.address.classList.contains("hidden") ||
      !r.distance.classList.contains("hidden") ||
      !r.maps.classList.contains("hidden");
    r.meta.classList.toggle("hidden", !hasMeta);

    r.btnConfirm.disabled = this._busy;
    r.btnDecline.disabled = this._busy;
    r.btnConfirm.classList.toggle("is-selected", respStatus === "acknowledged");
    r.btnDecline.classList.toggle("is-selected", respStatus === "rejected");
  }
}

class BrandweerroosterAlertCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._domReady = false;
    this._refs = {};
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._ensureDom();
    this._syncValues();
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._syncStations();
    this._syncValues();
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = EDITOR_STYLES;

    const root = document.createElement("div");
    root.className = "editor";
    root.innerHTML = `
      <div class="field">
        <label data-ref="stationLabel"></label>
        <select data-ref="stationSelect"></select>
      </div>
      <div class="field">
        <label data-ref="titleLabel"></label>
        <input type="text" data-ref="titleInput" />
      </div>
      <label class="toggle-row">
        <input type="checkbox" data-ref="hideWhenInactive" />
        <span data-ref="hideWhenInactiveLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showMapLink" />
        <span data-ref="showMapLinkLabel"></span>
      </label>
    `;

    this.shadowRoot.append(style, root);
    for (const el of root.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    this._refs.stationSelect.addEventListener("change", () => {
      const value = this._refs.stationSelect.value;
      const next = { ...this._config };
      delete next.entity;
      if (value) {
        next.device_id = value;
      } else {
        delete next.device_id;
      }
      this._emitConfig(next);
    });

    this._refs.titleInput.addEventListener("input", () => {
      const next = { ...this._config };
      const title = this._refs.titleInput.value.trim();
      if (title) {
        next.title = title;
      } else {
        delete next.title;
      }
      this._emitConfig(next);
    });

    this._refs.hideWhenInactive.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        hide_when_inactive: this._refs.hideWhenInactive.checked,
      });
    });

    this._refs.showMapLink.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_map_link: this._refs.showMapLink.checked,
      });
    });
  }

  _syncStations() {
    if (!this._domReady) {
      return;
    }
    const t = getStrings(this._hass);
    const stations = discoverStations(this._hass);
    const select = this._refs.stationSelect;
    const desiredKeys = ["", ...stations.map((s) => s.deviceId)].join("|");

    if (select.dataset.keys !== desiredKeys) {
      select.dataset.keys = desiredKeys;
      select.replaceChildren();

      const autoOption = document.createElement("option");
      autoOption.value = "";
      autoOption.textContent = t.editorAutoStation;
      select.appendChild(autoOption);

      for (const station of stations) {
        const option = document.createElement("option");
        option.value = station.deviceId;
        option.textContent = station.name;
        select.appendChild(option);
      }
    }
  }

  _syncValues() {
    if (!this._domReady) {
      return;
    }
    const t = getStrings(this._hass);
    const r = this._refs;

    r.stationLabel.textContent = t.editorStation;
    r.titleLabel.textContent = t.editorTitle;
    r.hideWhenInactiveLabel.textContent = t.editorHideWhenInactive;
    r.showMapLinkLabel.textContent = t.editorShowMapLink;

    r.stationSelect.value = this._config.device_id || "";
    if (this.shadowRoot.activeElement !== r.titleInput) {
      r.titleInput.value = this._config.title || "";
    }
    r.hideWhenInactive.checked = this._config.hide_when_inactive !== false;
    r.showMapLink.checked = this._config.show_map_link !== false;
  }

  _emitConfig(config) {
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config },
        bubbles: true,
        composed: true,
      })
    );
  }
}

if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, BrandweerroosterCard);
}
if (!customElements.get(EDITOR_TAG)) {
  customElements.define(EDITOR_TAG, BrandweerroosterCardEditor);
}
if (!customElements.get(ALERT_CARD_TAG)) {
  customElements.define(ALERT_CARD_TAG, BrandweerroosterAlertCard);
}
if (!customElements.get(ALERT_EDITOR_TAG)) {
  customElements.define(ALERT_EDITOR_TAG, BrandweerroosterAlertCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TAG)) {
  window.customCards.push({
    type: CARD_TAG,
    name: "Brandweerrooster",
    description:
      "Station availability scheduler, active alert banner, and incident response controls.",
    preview: true,
  });
}
if (!window.customCards.some((card) => card.type === ALERT_CARD_TAG)) {
  window.customCards.push({
    type: ALERT_CARD_TAG,
    name: "Brandweerrooster Alert Response",
    description:
      "Attendance confirmation card that activates only when an alarm is triggered.",
    preview: true,
  });
}
