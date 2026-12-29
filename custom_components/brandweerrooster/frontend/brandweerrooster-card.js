/* Copyright (c) 2026 Brandweerrooster
 * SPDX-License-Identifier: MIT
 */

const DOMAIN = "brandweerrooster";
const CARD_TAG = "brandweerrooster-card";
const EDITOR_TAG = "brandweerrooster-card-editor";
const ALERT_CARD_TAG = "brandweerrooster-alert-card";
const ALERT_EDITOR_TAG = "brandweerrooster-alert-card-editor";
const MAP_CARD_TAG = "brandweerrooster-map-card";
const MAP_EDITOR_TAG = "brandweerrooster-map-card-editor";
const STATION_AVAILABILITY_CARD_TAG =
  "brandweerrooster-station-availability-card";
const STATION_AVAILABILITY_EDITOR_TAG =
  "brandweerrooster-station-availability-card-editor";
const INCIDENT_STATS_CARD_TAG = "brandweerrooster-incident-stats-card";
const INCIDENT_STATS_EDITOR_TAG = "brandweerrooster-incident-stats-card-editor";
const ANNOUNCEMENTS_CARD_TAG = "brandweerrooster-announcements-card";
const ANNOUNCEMENTS_EDITOR_TAG = "brandweerrooster-announcements-card-editor";
const OSRM_ROUTE_BASE = "https://router.project-osrm.org/route/v1/driving";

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
    mapCardDefaultTitle: "Incident map",
    noLocationData: "No station or incident coordinates available yet.",
    stationMarker: "Fire station",
    incidentMarker: "Incident",
    routeFastest: "Fastest route",
    routeDirect: "Direct line",
    minutesShort: "min",
    openDirections: "Directions in Maps",
    editorShowRoute: "Show fastest driving route",
    editorActiveAlertOnly: "Only show incident marker during active alert",
    editorMapHeight: "Map height (px)",
    stationAvailDefaultTitle: "Station availability",
    levelBelowRequired: "Below required",
    levelOnRequired: "On required",
    levelBelowBuffer: "Below buffer",
    levelOnBuffer: "On buffer",
    levelAboveBuffer: "Above buffer",
    serviceInService: "In service",
    serviceOutOfService: "Out of service",
    requirementLabel: "Requirement",
    availableCrew: "Available crew",
    skillsSection: "Skills",
    uncheckedSkillsSection: "Other skills",
    noRequirements:
      "No availability requirements found for this station.",
    noAvailableUsers: "No available users",
    minLabel: "Min",
    bufferLabel: "Buffer",
    standbyLabel: "Standby",
    editorRequirement: "Availability requirement",
    editorAutoRequirement: "Automatic (first requirement)",
    editorShowSelector: "Show requirement selector on card",
    editorShowMemberNames: "Show available user names",
    editorShowUncheckedSkills: "Show unchecked skills",
    incidentStatsDefaultTitle: "Incidents per task",
    presetPastWeek: "Past week",
    presetPastMonth: "Past month",
    presetCurrentYear: "This year",
    presetPast365Days: "Past 365 days",
    presetCustom: "Custom",
    statsApply: "Apply",
    statsRefresh: "Refresh",
    statsLoading: "Loading...",
    statsIncidentSingular: "incident",
    statsIncidentPlural: "incidents",
    statsEmpty: "No incidents in this period.",
    statsOtherTask: "Other / no task",
    statsInvalidRange:
      "Invalid date range (To must be on or after From).",
    statsTruncated:
      "Showing most recent incidents (history limit reached).",
    statsError: "Could not load incident statistics.",
    editorDefaultPreset: "Default date range",
    editorStartDate: "Start date (custom)",
    editorEndDate: "End date (custom)",
    editorShowZeroTasks: "Show tasks with 0 incidents",
    statsTotalLabel: "Total",
    announcementsTitle: "Announcements",
    announcementsEmpty: "No active announcements.",
    announcementSystem: "System",
    announcementUntitled: "Announcement",
    announcementReadMore: "Read more",
    announcementShowLess: "Show less",
    announcementPollVotes: "votes",
    announcementPollVoteSingular: "vote",
    announcementAttachments: "Attachments",
    editorMaxItems: "Maximum announcements",
    editorShowContent: "Show message text",
    editorShowPolls: "Show polls",
    editorShowAttachments: "Show attachments",
    editorShowSystem: "Show system announcements",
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
    mapCardDefaultTitle: "Meldingskaart",
    noLocationData: "Nog geen kazerne- of meldingscoördinaten beschikbaar.",
    stationMarker: "Kazerne",
    incidentMarker: "Melding",
    routeFastest: "Snelste route",
    routeDirect: "Hemelsbreed",
    minutesShort: "min",
    openDirections: "Route in Maps",
    editorShowRoute: "Snelste autoroute tonen",
    editorActiveAlertOnly: "Meldingsmarker alleen tonen bij actieve melding",
    editorMapHeight: "Kaarthoogte (px)",
    stationAvailDefaultTitle: "Kazernebezetting",
    levelBelowRequired: "Onderbezet",
    levelOnRequired: "Op minimum",
    levelBelowBuffer: "Onder buffer",
    levelOnBuffer: "Op buffer",
    levelAboveBuffer: "Boven buffer",
    serviceInService: "In dienst",
    serviceOutOfService: "Buiten dienst",
    requirementLabel: "Bezettingseis",
    availableCrew: "Beschikbare bezetting",
    skillsSection: "Functies",
    uncheckedSkillsSection: "Overige functies",
    noRequirements:
      "Geen bezettingseisen gevonden voor deze kazerne.",
    noAvailableUsers: "Niemand beschikbaar",
    minLabel: "Min",
    bufferLabel: "Buffer",
    standbyLabel: "Reserve",
    editorRequirement: "Bezettingseis",
    editorAutoRequirement: "Automatisch (eerste bezettingseis)",
    editorShowSelector: "Keuzemenu op kaart tonen",
    editorShowMemberNames: "Namen van beschikbare gebruikers tonen",
    editorShowUncheckedSkills: "Niet-gecontroleerde functies tonen",
    incidentStatsDefaultTitle: "Meldingen per taak",
    presetPastWeek: "Afgelopen week",
    presetPastMonth: "Afgelopen maand",
    presetCurrentYear: "Dit jaar",
    presetPast365Days: "Afgelopen 365 dagen",
    presetCustom: "Aangepast",
    statsApply: "Toepassen",
    statsRefresh: "Verversen",
    statsLoading: "Laden...",
    statsIncidentSingular: "melding",
    statsIncidentPlural: "meldingen",
    statsEmpty: "Geen meldingen in deze periode.",
    statsOtherTask: "Overig / geen taak",
    statsInvalidRange:
      "Ongeldig datumbereik (Tot moet op of na Vanaf liggen).",
    statsTruncated:
      "Toont de meest recente meldingen (geschiedenislimiet bereikt).",
    statsError: "Kan meldingsstatistieken niet laden.",
    editorDefaultPreset: "Standaard periode",
    editorStartDate: "Begindatum (aangepast)",
    editorEndDate: "Einddatum (aangepast)",
    editorShowZeroTasks: "Taken met 0 meldingen tonen",
    statsTotalLabel: "Totaal",
    announcementsTitle: "Mededelingen",
    announcementsEmpty: "Geen actieve mededelingen.",
    announcementSystem: "Systeem",
    announcementUntitled: "Mededeling",
    announcementReadMore: "Lees meer",
    announcementShowLess: "Minder tonen",
    announcementPollVotes: "stemmen",
    announcementPollVoteSingular: "stem",
    announcementAttachments: "Bijlagen",
    editorMaxItems: "Maximaal aantal mededelingen",
    editorShowContent: "Berichttekst tonen",
    editorShowPolls: "Peilingen tonen",
    editorShowAttachments: "Bijlagen tonen",
    editorShowSystem: "Systeemmededelingen tonen",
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
  const match = /^(?:Brandweerrooster|FireServiceRota) \((.+)\)$/.exec(
    deviceName
  );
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
      const manufacturer = String(device?.manufacturer || "").toLowerCase();
      const rawName = String(device?.name || "");
      const isFsr =
        manufacturer.includes("fireservicerota") ||
        rawName.startsWith("FireServiceRota");
      station = {
        deviceId: reg.device_id,
        name: extractStationName(device?.name_by_user || device?.name),
        service: isFsr ? "fireservicerota" : "brandweerrooster",
        serviceName: isFsr ? "FireServiceRota" : "Brandweerrooster",
        configEntryId: resolveConfigEntryId(device),
        availabilityEntityId: null,
        latestIncidentEntityId: null,
        latestAnnouncementEntityId: null,
        activeAlertEntityId: null,
        stationLocationEntityId: null,
        requirementEntityIds: [],
      };
      byDevice.set(reg.device_id, station);
    }

    const key = reg.translation_key;
    const stateAttrs = hass?.states?.[entityId]?.attributes;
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
      entityId.startsWith("sensor.") &&
      (key === "latest_announcement" ||
        entityId.endsWith("_latest_announcement") ||
        entityId.endsWith("_laatste_mededeling"))
    ) {
      station.latestAnnouncementEntityId = entityId;
    } else if (
      entityId.startsWith("sensor.") &&
      (key === "station_location" ||
        entityId.endsWith("_station_location") ||
        entityId.endsWith("_kazernelocatie"))
    ) {
      station.stationLocationEntityId = entityId;
    } else if (
      entityId.startsWith("sensor.") &&
      (key === "availability_requirement" ||
        (stateAttrs &&
          stateAttrs.requirement_id !== undefined &&
          Array.isArray(stateAttrs.skills)))
    ) {
      station.requirementEntityIds.push(entityId);
    } else if (
      entityId.startsWith("binary_sensor.") &&
      (key === "active_alert" ||
        entityId.endsWith("_active_alert") ||
        entityId.endsWith("_actieve_melding"))
    ) {
      station.activeAlertEntityId = entityId;
    }
  }

  for (const station of byDevice.values()) {
    station.requirementEntityIds.sort((a, b) => {
      const attrsA = hass?.states?.[a]?.attributes || {};
      const attrsB = hass?.states?.[b]?.attributes || {};
      const orderA =
        typeof attrsA.order === "number" ? attrsA.order : 999999;
      const orderB =
        typeof attrsB.order === "number" ? attrsB.order : 999999;
      if (orderA !== orderB) {
        return orderA - orderB;
      }
      const nameA = String(attrsA.requirement_name || a);
      const nameB = String(attrsB.requirement_name || b);
      return nameA.localeCompare(nameB);
    });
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
      this._config.title || station?.name || station?.serviceName || t.defaultTitle;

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
      this._config.title ||
      station?.name ||
      station?.serviceName ||
      t.alertCardDefaultTitle;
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

let haMapLoaderPromise = null;

function ensureHaMapLoaded() {
  if (customElements.get("ha-map")) {
    return Promise.resolve();
  }
  if (!haMapLoaderPromise) {
    haMapLoaderPromise = (async () => {
      if (typeof window.loadCardHelpers === "function") {
        const helpers = await window.loadCardHelpers();
        if (helpers && typeof helpers.createCardElement === "function") {
          helpers.createCardElement({ type: "map", entities: [] });
        }
      }
      await customElements.whenDefined("ha-map");
    })().catch((err) => {
      haMapLoaderPromise = null;
      throw err;
    });
  }
  return haMapLoaderPromise;
}

function getFiniteCoords(stateObj) {
  const lat = Number(stateObj?.attributes?.latitude);
  const lon = Number(stateObj?.attributes?.longitude);
  if (
    !Number.isFinite(lat) ||
    !Number.isFinite(lon) ||
    lat < -90 ||
    lat > 90 ||
    lon < -180 ||
    lon > 180
  ) {
    return null;
  }
  return { lat, lon };
}

function buildDirectionsUrl(stationCoords, incidentCoords, fallbackMapsUrl) {
  if (stationCoords && incidentCoords) {
    return (
      "https://www.google.com/maps/dir/?api=1" +
      `&origin=${stationCoords.lat},${stationCoords.lon}` +
      `&destination=${incidentCoords.lat},${incidentCoords.lon}` +
      "&travelmode=driving"
    );
  }
  return isSafeHttpsUrl(fallbackMapsUrl) ? fallbackMapsUrl : null;
}

function downsampleCoordinates(latLonPoints, maxPoints = 80) {
  if (latLonPoints.length <= maxPoints) {
    return latLonPoints;
  }
  const sampled = [latLonPoints[0]];
  const step = (latLonPoints.length - 1) / (maxPoints - 1);
  for (let i = 1; i < maxPoints - 1; i += 1) {
    sampled.push(latLonPoints[Math.round(i * step)]);
  }
  sampled.push(latLonPoints[latLonPoints.length - 1]);
  return sampled;
}

function clampMapHeight(rawHeight) {
  const num = Number(rawHeight);
  if (!Number.isFinite(num) || num <= 0) {
    return 320;
  }
  return Math.max(180, Math.min(800, Math.round(num)));
}

const MAP_CARD_STYLES = `
  :host {
    display: block;
  }
  ha-card {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .hidden {
    display: none !important;
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    flex-wrap: wrap;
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
  .subtitle {
    margin-top: 2px;
    font-size: 0.84rem;
    color: var(--secondary-text-color);
  }
  .pills {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .pill {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
  }
  .pill-alert {
    background: var(--error-color, #db4437);
    color: #fff;
    text-transform: uppercase;
  }
  .pill-route {
    background: color-mix(in srgb, var(--primary-color) 16%, transparent);
    color: var(--primary-color);
  }
  .empty-state {
    padding: 12px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--warning-color, #ffa600) 14%, transparent);
    color: var(--primary-text-color);
    font-size: 0.88rem;
  }
  .map-wrap {
    position: relative;
    width: 100%;
    height: 320px;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25));
  }
  .map-wrap ha-map {
    display: block;
    width: 100%;
    height: 100%;
  }
  .footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 0.84rem;
    color: var(--secondary-text-color);
  }
  .directions-link {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--primary-color);
    font-weight: 600;
    text-decoration: none;
  }
  .directions-link:hover {
    text-decoration: underline;
  }
`;

class BrandweerroosterMapCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {
      show_route: true,
      active_alert_only: false,
      show_map_link: true,
      height: 320,
    };
    this._hass = null;
    this._domReady = false;
    this._mapElement = null;
    this._mapLoaded = false;
    this._lastRouteKey = "";
    this._routeCache = new Map();
    this._activeRouteKey = "";
    this._routeHandle = null;
    this._routeEngine = null;
    this._stationMarkerHandle = null;
    this._incidentMarkerHandle = null;
    this._pendingStationMarker = null;
    this._pendingIncidentMarker = null;
    this._lastStationMarkerSig = "";
    this._lastIncidentMarkerSig = "";
    this._routeSyncTimer = null;
    this._pendingRoutePoints = null;
    this._pendingFitPoints = null;
    this._lastFitSig = "";
    this._refs = {};
  }

  connectedCallback() {
    if (this._domReady && this._hass) {
      this._render();
    }
  }

  _clearCustomMarkers() {
    for (const key of ["_stationMarkerHandle", "_incidentMarkerHandle"]) {
      if (this[key]) {
        try {
          this[key].remove();
        } catch {
          // Ignore cleanup errors if the map engine was already torn down.
        }
        this[key] = null;
      }
    }
    this._lastStationMarkerSig = "";
    this._lastIncidentMarkerSig = "";
  }

  disconnectedCallback() {
    if (this._routeSyncTimer) {
      clearTimeout(this._routeSyncTimer);
      this._routeSyncTimer = null;
    }
    if (this._routeHandle) {
      try {
        this._routeHandle.remove();
      } catch {
        // Ignore cleanup errors if the map engine was already torn down.
      }
      this._routeHandle = null;
    }
    this._clearCustomMarkers();
    this._routeEngine = null;
    this._lastFitSig = "";
  }

  static getConfigElement() {
    return document.createElement(MAP_EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const stations = discoverStations(hass);
    return {
      ...(stations.length > 0 ? { device_id: stations[0].deviceId } : {}),
      show_route: true,
      active_alert_only: false,
      show_map_link: true,
      height: 320,
    };
  }

  setConfig(config) {
    this._config = {
      show_route: true,
      active_alert_only: false,
      show_map_link: true,
      height: 320,
      ...(config || {}),
    };
    this._lastRouteKey = "";
    this._lastFitSig = "";
    this._lastStationMarkerSig = "";
    this._lastIncidentMarkerSig = "";
    if (this._domReady) {
      this._render();
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._render();
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
      rows: 5,
      min_rows: 4,
    };
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = MAP_CARD_STYLES;

    const card = document.createElement("ha-card");
    card.innerHTML = `
      <div class="header">
        <div class="title-wrap">
          <h2 class="title" data-ref="title"></h2>
          <div class="subtitle hidden" data-ref="subtitle"></div>
        </div>
        <div class="pills">
          <span class="pill pill-alert hidden" data-ref="alertPill"></span>
          <span class="pill pill-route hidden" data-ref="routePill"></span>
        </div>
      </div>

      <div class="empty-state hidden" data-ref="emptyState"></div>
      <div class="map-wrap hidden" data-ref="mapWrap"></div>

      <div class="footer hidden" data-ref="footer">
        <span data-ref="addressText"></span>
        <a class="directions-link hidden" target="_blank" rel="noopener noreferrer" data-ref="directionsLink"></a>
      </div>
    `;

    this.shadowRoot.append(style, card);
    for (const el of card.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    ensureHaMapLoaded()
      .then(() => {
        if (!this.isConnected && !this._domReady) {
          return;
        }
        const mapEl = document.createElement("ha-map");
        mapEl.autoFit = false;
        mapEl.zoom = 17;
        mapEl.fitPadding = { top: 56, right: 56, bottom: 68, left: 56 };
        mapEl.scaleRuler = true;
        mapEl.clusterMarkers = false;
        mapEl.themeMode = "auto";
        mapEl.clickable = true;
        mapEl.entities = [];
        if (this._hass) {
          mapEl.hass = this._hass;
        }
        this._mapElement = mapEl;
        this._mapLoaded = true;
        this._refs.mapWrap.replaceChildren(mapEl);
        this._lastStationMarkerSig = "";
        this._lastIncidentMarkerSig = "";
        this._lastRouteKey = "";
        this._lastFitSig = "";
        this._render();
      })
      .catch(() => {
        this._mapLoaded = false;
      });
  }

  _createMarkerWrapper(svgMarkup, label, entityId) {
    const wrapper = document.createElement("div");
    wrapper.style.cssText =
      "position:relative;width:40px;height:40px;display:flex;align-items:center;" +
      "justify-content:center;overflow:visible;user-select:none;" +
      `cursor:${entityId ? "pointer" : "default"};`;

    const iconWrap = document.createElement("span");
    iconWrap.style.cssText =
      "display:flex;align-items:center;justify-content:center;" +
      "filter:drop-shadow(0 2px 4px rgba(0,0,0,0.4));";
    iconWrap.innerHTML = svgMarkup;
    wrapper.appendChild(iconWrap);

    if (label) {
      const pill = document.createElement("span");
      pill.textContent = label;
      pill.style.cssText =
        "position:absolute;top:42px;left:50%;transform:translateX(-50%);" +
        "white-space:nowrap;max-width:140px;overflow:hidden;text-overflow:ellipsis;" +
        "padding:2px 7px;border-radius:999px;background:rgba(255,255,255,0.94);" +
        "color:#1c1c1c;font-family:var(--paper-font-body1_-_font-family,Roboto,sans-serif);" +
        "font-size:11px;font-weight:700;line-height:1.3;" +
        "box-shadow:0 1px 4px rgba(0,0,0,0.32);border:1px solid rgba(0,0,0,0.14);" +
        "pointer-events:none;";
      wrapper.appendChild(pill);
    }

    if (entityId) {
      wrapper.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId },
            bubbles: true,
            composed: true,
          })
        );
      });
    }

    return wrapper;
  }

  _createStationMarkerElement(label, entityId) {
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="38" height="38" aria-hidden="true">' +
      '<rect x="2.5" y="2.5" width="35" height="35" rx="7" fill="#e53935" stroke="#ffffff" stroke-width="2.5"/>' +
      '<rect x="9" y="9" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<rect x="17.25" y="9" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<rect x="25.5" y="9" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<rect x="9" y="16" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<rect x="17.25" y="16" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<rect x="25.5" y="16" width="5.5" height="4.5" rx="1" fill="#ffffff"/>' +
      '<path d="M14.5 35.5V27.5C14.5 24.46 16.96 22 20 22C23.04 22 25.5 24.46 25.5 27.5V35.5Z" fill="#ffffff"/>' +
      "</svg>";
    return this._createMarkerWrapper(svg, label, entityId);
  }

  _createIncidentMarkerElement(label, entityId) {
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40" aria-hidden="true">' +
      '<path d="M20 4.5L36.5 34.5H3.5Z" fill="#d32f2f" stroke="#ffffff" stroke-width="2.6" stroke-linejoin="round"/>' +
      '<rect x="18.2" y="14" width="3.6" height="10.5" rx="1.8" fill="#ffffff"/>' +
      '<circle cx="20" cy="28.7" r="2.2" fill="#ffffff"/>' +
      "</svg>";
    return this._createMarkerWrapper(svg, label, entityId);
  }

  _syncMapRouteAndBounds(attempt = 0) {
    if (this._routeSyncTimer) {
      clearTimeout(this._routeSyncTimer);
      this._routeSyncTimer = null;
    }

    const mapEl = this._mapElement;
    if (!mapEl || !mapEl._loaded || !mapEl._engine) {
      if (attempt < 30) {
        this._routeSyncTimer = setTimeout(
          () => this._syncMapRouteAndBounds(attempt + 1),
          120
        );
      }
      return;
    }

    const engine = mapEl._engine;
    if (this._routeEngine !== engine) {
      if (this._routeHandle) {
        try {
          this._routeHandle.remove();
        } catch {
          // Ignore stale engine cleanup errors.
        }
        this._routeHandle = null;
      }
      this._clearCustomMarkers();
      this._routeEngine = engine;
    }

    // Never populate mapEl.paths because ha-map draws a dot marker at every vertex,
    // and keep mapEl.entities empty so custom SVG station/incident markers control display.
    mapEl.paths = [];
    mapEl.entities = [];

    if (
      Array.isArray(this._pendingRoutePoints) &&
      this._pendingRoutePoints.length >= 2 &&
      typeof engine.addPath === "function"
    ) {
      const pathSpec = {
        color: "#1e88e5",
        segments: [{ points: this._pendingRoutePoints, opacity: 0.92 }],
        markers: [],
      };
      if (this._routeHandle) {
        this._routeHandle.update(pathSpec);
      } else {
        this._routeHandle = engine.addPath(pathSpec);
      }
    } else if (this._routeHandle) {
      this._routeHandle.remove();
      this._routeHandle = null;
    }

    if (typeof engine.addMarker === "function") {
      const stationMarker = this._pendingStationMarker;
      const stationSig = stationMarker ? JSON.stringify(stationMarker) : "";
      if (stationSig !== this._lastStationMarkerSig) {
        if (this._stationMarkerHandle) {
          try {
            this._stationMarkerHandle.remove();
          } catch {
            // Ignore cleanup errors on stale markers.
          }
          this._stationMarkerHandle = null;
        }
        this._lastStationMarkerSig = stationSig;
        if (stationMarker) {
          const el = this._createStationMarkerElement(
            stationMarker.label,
            stationMarker.entityId
          );
          this._stationMarkerHandle = engine.addMarker(
            el,
            [stationMarker.lat, stationMarker.lon],
            {
              size: [40, 40],
              anchor: [20, 20],
              title: stationMarker.label,
              raised: true,
              interactive: true,
            }
          );
        }
      }

      const incidentMarker = this._pendingIncidentMarker;
      const incidentSig = incidentMarker ? JSON.stringify(incidentMarker) : "";
      if (incidentSig !== this._lastIncidentMarkerSig) {
        if (this._incidentMarkerHandle) {
          try {
            this._incidentMarkerHandle.remove();
          } catch {
            // Ignore cleanup errors on stale markers.
          }
          this._incidentMarkerHandle = null;
        }
        this._lastIncidentMarkerSig = incidentSig;
        if (incidentMarker) {
          const el = this._createIncidentMarkerElement(
            incidentMarker.label,
            incidentMarker.entityId
          );
          this._incidentMarkerHandle = engine.addMarker(
            el,
            [incidentMarker.lat, incidentMarker.lon],
            {
              size: [40, 40],
              anchor: [20, 24],
              title: incidentMarker.label,
              raised: true,
              interactive: true,
            }
          );
        }
      }
    }

    if (
      Array.isArray(this._pendingFitPoints) &&
      this._pendingFitPoints.length > 0
    ) {
      const fitSig = JSON.stringify(this._pendingFitPoints);
      if (fitSig !== this._lastFitSig) {
        this._lastFitSig = fitSig;
        const maxZoom = this._pendingFitPoints.length === 1 ? 15 : 17;
        mapEl.fitBounds(this._pendingFitPoints, {
          zoom: maxZoom,
          pad: 0.15,
          padding: { top: 56, right: 56, bottom: 68, left: 56 },
        });
      }
    }
  }

  _buildFitPoints(stationCoords, incidentCoords, routePoints) {
    const points = [];
    if (stationCoords) {
      points.push([stationCoords.lat, stationCoords.lon]);
    }
    if (incidentCoords) {
      points.push([incidentCoords.lat, incidentCoords.lon]);
    }
    if (
      stationCoords &&
      incidentCoords &&
      Array.isArray(routePoints) &&
      routePoints.length >= 2
    ) {
      points.push(...routePoints);
    }
    return points.length > 0 ? points : null;
  }

  _applyRouteOverlay(stationCoords, incidentCoords, showRoute, t) {
    const r = this._refs;
    if (!showRoute || !stationCoords || !incidentCoords) {
      this._lastRouteKey = "";
      this._pendingRoutePoints = null;
      this._pendingFitPoints = this._buildFitPoints(
        stationCoords,
        incidentCoords,
        null
      );
      r.routePill.classList.add("hidden");
      this._syncMapRouteAndBounds();
      return;
    }

    const key = `${stationCoords.lat},${stationCoords.lon};${incidentCoords.lat},${incidentCoords.lon}`;
    const cached = this._routeCache.get(key);

    if (cached) {
      this._lastRouteKey = key;
      this._pendingRoutePoints = cached.points;
      this._pendingFitPoints = this._buildFitPoints(
        stationCoords,
        incidentCoords,
        cached.points
      );
      r.routePill.textContent = cached.pillText;
      r.routePill.classList.remove("hidden");
      this._syncMapRouteAndBounds();
      return;
    }

    const directPoints = [
      [stationCoords.lat, stationCoords.lon],
      [incidentCoords.lat, incidentCoords.lon],
    ];
    this._lastRouteKey = key;
    this._pendingRoutePoints = directPoints;
    this._pendingFitPoints = this._buildFitPoints(
      stationCoords,
      incidentCoords,
      directPoints
    );
    this._syncMapRouteAndBounds();

    if (this._activeRouteKey === key) {
      return;
    }
    this._activeRouteKey = key;
    const url =
      `${OSRM_ROUTE_BASE}/${stationCoords.lon},${stationCoords.lat};` +
      `${incidentCoords.lon},${incidentCoords.lat}` +
      "?overview=full&geometries=geojson";

    fetch(url)
      .then((resp) => {
        if (!resp.ok) {
          throw new Error(`HTTP ${resp.status}`);
        }
        return resp.json();
      })
      .then((payload) => {
        const route = payload?.routes?.[0];
        const coords = route?.geometry?.coordinates;
        if (!Array.isArray(coords) || coords.length < 2) {
          throw new Error("Missing route geometry");
        }
        const latLon = downsampleCoordinates(
          coords.map(([lon, lat]) => [lat, lon]),
          160
        );
        const km = (Number(route.distance) / 1000).toFixed(1);
        const mins = Math.max(1, Math.round(Number(route.duration) / 60));
        const pillText = `${km} ${t.kmAway} · ${mins} ${t.minutesShort}`;
        this._routeCache.set(key, {
          points: latLon,
          pillText,
        });
        this._lastRouteKey = "";
        this._render();
      })
      .catch(() => {
        this._routeCache.set(key, {
          points: directPoints,
          pillText: t.routeDirect,
        });
        this._lastRouteKey = "";
        this._render();
      })
      .finally(() => {
        if (this._activeRouteKey === key) {
          this._activeRouteKey = "";
        }
      });
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }

    const t = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    const r = this._refs;

    r.title.textContent =
      this._config.title ||
      station?.name ||
      station?.serviceName ||
      t.mapCardDefaultTitle;

    if (!station) {
      this._pendingStationMarker = null;
      this._pendingIncidentMarker = null;
      this._pendingRoutePoints = null;
      this._pendingFitPoints = null;
      this._syncMapRouteAndBounds();
      r.emptyState.textContent = t.noStation;
      r.emptyState.classList.remove("hidden");
      r.mapWrap.classList.add("hidden");
      r.subtitle.classList.add("hidden");
      r.alertPill.classList.add("hidden");
      r.routePill.classList.add("hidden");
      r.footer.classList.add("hidden");
      return;
    }

    const stationState = station.stationLocationEntityId
      ? this._hass.states[station.stationLocationEntityId]
      : null;
    const latestState = station.latestIncidentEntityId
      ? this._hass.states[station.latestIncidentEntityId]
      : null;
    const activeState = station.activeAlertEntityId
      ? this._hass.states[station.activeAlertEntityId]
      : null;

    const isAlertActive = activeState?.state === "on";
    const activeOnly = Boolean(this._config.active_alert_only);
    const incidentState = isAlertActive
      ? activeState
      : activeOnly
        ? null
        : latestState;

    const stationCoords = getFiniteCoords(stationState);
    const incidentCoords = getFiniteCoords(incidentState);
    const incAttrs = incidentState?.attributes || {};

    r.alertPill.textContent = t.activeAlert;
    r.alertPill.classList.toggle("hidden", !isAlertActive);

    const subtitleText = incidentState
      ? incAttrs.body || incAttrs.description || ""
      : "";
    r.subtitle.textContent = subtitleText;
    r.subtitle.classList.toggle("hidden", !subtitleText);

    if (!stationCoords && !incidentCoords) {
      this._pendingStationMarker = null;
      this._pendingIncidentMarker = null;
      this._pendingRoutePoints = null;
      this._pendingFitPoints = null;
      this._syncMapRouteAndBounds();
      r.emptyState.textContent = t.noLocationData;
      r.emptyState.classList.remove("hidden");
      r.mapWrap.classList.add("hidden");
      r.routePill.classList.add("hidden");
      r.footer.classList.add("hidden");
      return;
    }

    r.emptyState.classList.add("hidden");
    r.mapWrap.classList.remove("hidden");
    r.mapWrap.style.height = `${clampMapHeight(this._config.height)}px`;

    this._pendingStationMarker = stationCoords
      ? {
          lat: stationCoords.lat,
          lon: stationCoords.lon,
          label: station.name || t.stationMarker,
          entityId: station.stationLocationEntityId || null,
        }
      : null;
    this._pendingIncidentMarker = incidentCoords
      ? {
          lat: incidentCoords.lat,
          lon: incidentCoords.lon,
          label: station.name
            ? `${t.incidentMarker} · ${station.name}`
            : t.incidentMarker,
          entityId: incidentState?.entity_id || null,
        }
      : null;

    if (this._mapElement && this._mapLoaded) {
      this._mapElement.hass = this._hass;
      this._mapElement.entities = [];
    }

    const showRoute = this._config.show_route !== false;
    this._applyRouteOverlay(stationCoords, incidentCoords, showRoute, t);

    const addressText =
      incAttrs.formatted_address || incAttrs.location || "";
    const showMapLink = this._config.show_map_link !== false;
    const directionsUrl = showMapLink
      ? buildDirectionsUrl(stationCoords, incidentCoords, incAttrs.maps_url)
      : null;

    r.addressText.textContent = addressText;
    r.addressText.classList.toggle("hidden", !addressText);
    if (directionsUrl) {
      r.directionsLink.href = directionsUrl;
      r.directionsLink.textContent = t.openDirections;
      r.directionsLink.classList.remove("hidden");
    } else {
      r.directionsLink.removeAttribute("href");
      r.directionsLink.classList.add("hidden");
    }
    r.footer.classList.toggle("hidden", !addressText && !directionsUrl);
  }
}

class BrandweerroosterMapCardEditor extends HTMLElement {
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
      <div class="field">
        <label data-ref="heightLabel"></label>
        <input type="number" min="180" max="800" step="20" data-ref="heightInput" />
      </div>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showRoute" />
        <span data-ref="showRouteLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="activeAlertOnly" />
        <span data-ref="activeAlertOnlyLabel"></span>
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

    this._refs.heightInput.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        height: clampMapHeight(this._refs.heightInput.value),
      });
    });

    this._refs.showRoute.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_route: this._refs.showRoute.checked,
      });
    });

    this._refs.activeAlertOnly.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        active_alert_only: this._refs.activeAlertOnly.checked,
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
    r.heightLabel.textContent = t.editorMapHeight;
    r.showRouteLabel.textContent = t.editorShowRoute;
    r.activeAlertOnlyLabel.textContent = t.editorActiveAlertOnly;
    r.showMapLinkLabel.textContent = t.editorShowMapLink;

    r.stationSelect.value = this._config.device_id || "";
    if (this.shadowRoot.activeElement !== r.titleInput) {
      r.titleInput.value = this._config.title || "";
    }
    if (this.shadowRoot.activeElement !== r.heightInput) {
      r.heightInput.value = String(clampMapHeight(this._config.height));
    }
    r.showRoute.checked = this._config.show_route !== false;
    r.activeAlertOnly.checked = Boolean(this._config.active_alert_only);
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

const STATION_AVAILABILITY_STYLES = `
  .meta-row {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    font-size: 0.82rem;
    color: var(--secondary-text-color);
  }
  .meta-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent);
    color: var(--primary-text-color);
    font-weight: 500;
  }
  .meta-chip.in-service {
    background: color-mix(in srgb, var(--success-color, #43a047) 16%, transparent);
    color: var(--success-color, #2e7d32);
  }
  .meta-chip.out-of-service {
    background: color-mix(in srgb, var(--error-color, #db4437) 16%, transparent);
    color: var(--error-color, #c62828);
  }
  .req-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .req-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 36px;
    padding: 6px 14px;
    border-radius: 999px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
    font-size: 0.88rem;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
    line-height: 1.2;
    transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
    -webkit-tap-highlight-color: transparent;
  }
  .req-pill:hover {
    border-color: var(--primary-color, #03a9f4);
  }
  .req-pill.is-selected {
    background: var(--primary-color, #03a9f4);
    border-color: var(--primary-color, #03a9f4);
    color: var(--text-primary-color, #fff);
    font-weight: 600;
  }
  .req-pill-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex: 0 0 8px;
    background: var(--secondary-text-color);
  }
  .req-pill-dot.dot-below_required {
    background: #e53935;
  }
  .req-pill-dot.dot-on_required {
    background: #fb8c00;
  }
  .req-pill-dot.dot-below_buffer,
  .req-pill-dot.dot-on_buffer {
    background: #f9a825;
  }
  .req-pill-dot.dot-above_buffer {
    background: #43a047;
  }
  .req-pill.is-selected .req-pill-dot {
    box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.8);
  }
  .section-label {
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--secondary-text-color);
  }
  .skills-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .skill-row {
    border-radius: 10px;
    padding: 10px 12px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.2));
    border-left: 4px solid var(--secondary-text-color);
    background: color-mix(in srgb, var(--card-background-color, #fff) 96%, var(--primary-text-color) 4%);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .skill-row.border-below_required {
    border-left-color: #e53935;
  }
  .skill-row.border-on_required {
    border-left-color: #fb8c00;
  }
  .skill-row.border-below_buffer,
  .skill-row.border-on_buffer {
    border-left-color: #f9a825;
  }
  .skill-row.border-above_buffer {
    border-left-color: #43a047;
  }
  .skill-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .skill-title {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }
  .skill-icon {
    width: 20px;
    height: 20px;
    object-fit: contain;
    flex: 0 0 20px;
  }
  .skill-name {
    font-weight: 600;
    font-size: 0.92rem;
    color: var(--primary-text-color);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .skill-right {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }
  .skill-count {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--primary-text-color);
  }
  .members-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 2px;
  }
  .member-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 0.78rem;
    background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
    color: var(--primary-text-color);
  }
  .member-chip.is-standby {
    background: color-mix(in srgb, #f9a825 18%, transparent);
  }
  .member-empty {
    font-size: 0.78rem;
    font-style: italic;
    color: var(--secondary-text-color);
  }
`;

const WARNING_LEVEL_KEYS = {
  below_required: "below_required",
  on_required: "on_required",
  below_buffer: "below_buffer",
  on_buffer: "on_buffer",
  above_buffer: "above_buffer",
};

function warningLevelLabel(level, t) {
  switch (level) {
    case "below_required":
      return t.levelBelowRequired;
    case "on_required":
      return t.levelOnRequired;
    case "below_buffer":
      return t.levelBelowBuffer;
    case "on_buffer":
      return t.levelOnBuffer;
    case "above_buffer":
      return t.levelAboveBuffer;
    default:
      return t.unknown;
  }
}

function warningLevelClass(level) {
  return WARNING_LEVEL_KEYS[level] || "unknown";
}

function formatRequirementOptionLabel(entityId, state) {
  const attrs = state?.attributes || {};
  const name = attrs.requirement_name || attrs.friendly_name || entityId;
  const code = attrs.short_code;
  if (code && !String(name).includes(code)) {
    return `${name} (${code})`;
  }
  return String(name);
}

class BrandweerroosterStationAvailabilityCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(STATION_AVAILABILITY_EDITOR_TAG);
  }

  static getStubConfig() {
    return {
      show_selector: true,
      show_member_names: true,
      show_unchecked_skills: false,
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._domReady = false;
    this._refs = {};
    this._selectedEntityId = null;
  }

  setConfig(config) {
    const prevReqEntity = this._config?.requirement_entity || null;
    this._config = {
      show_selector: true,
      show_member_names: true,
      show_unchecked_skills: false,
      ...(config || {}),
    };
    const nextReqEntity = this._config.requirement_entity || null;
    if (prevReqEntity !== nextReqEntity) {
      this._selectedEntityId = nextReqEntity;
    }
    this._ensureDom();
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._render();
  }

  getCardSize() {
    return 4;
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = CARD_STYLES + STATION_AVAILABILITY_STYLES;

    const card = document.createElement("ha-card");
    card.innerHTML = `
      <div class="header">
        <div class="title-wrap">
          <h2 class="title" data-ref="title"></h2>
          <div class="subtitle" data-ref="subtitle"></div>
        </div>
      </div>
      <div class="empty-state hidden" data-ref="emptyState"></div>
      <div class="req-pills hidden" role="tablist" data-ref="selectorPills"></div>
      <div class="meta-row hidden" data-ref="metaRow"></div>
      <div class="section-label hidden" data-ref="skillsLabel"></div>
      <div class="skills-list hidden" data-ref="skillsList"></div>
      <div class="section-label hidden" data-ref="uncheckedLabel"></div>
      <div class="skills-list hidden" data-ref="uncheckedList"></div>
      <div class="members-wrap hidden" data-ref="fallbackMembers"></div>
    `;

    this.shadowRoot.append(style, card);
    for (const el of card.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }
  }

  _resolveRequirementEntityId(station) {
    const reqIds = station?.requirementEntityIds || [];
    if (reqIds.length === 0) {
      return null;
    }
    if (this._selectedEntityId && reqIds.includes(this._selectedEntityId)) {
      return this._selectedEntityId;
    }
    if (
      this._config.requirement_entity &&
      reqIds.includes(this._config.requirement_entity)
    ) {
      return this._config.requirement_entity;
    }
    if (this._config.requirement_id !== undefined) {
      const targetId = Number(this._config.requirement_id);
      const match = reqIds.find(
        (eid) =>
          Number(this._hass?.states?.[eid]?.attributes?.requirement_id) ===
          targetId
      );
      if (match) {
        return match;
      }
    }
    return reqIds[0];
  }

  _createMemberChip(member, t) {
    const chip = document.createElement("span");
    chip.className = "member-chip";
    const name =
      typeof member === "string"
        ? member
        : member?.name || t.unknown;
    if (member && typeof member === "object" && member.standby === true) {
      chip.classList.add("is-standby");
      chip.textContent = `${name} (${t.standbyLabel})`;
    } else {
      chip.textContent = name;
    }
    return chip;
  }

  _createSkillRow(skill, t, showMemberNames) {
    const levelKey = warningLevelClass(skill.level);
    const row = document.createElement("div");
    row.className = `skill-row border-${levelKey}`;

    const top = document.createElement("div");
    top.className = "skill-top";

    const titleWrap = document.createElement("div");
    titleWrap.className = "skill-title";

    if (isSafeHttpsUrl(skill.icon_url)) {
      const img = document.createElement("img");
      img.className = "skill-icon";
      img.src = skill.icon_url;
      img.alt = "";
      img.loading = "lazy";
      titleWrap.appendChild(img);
    }

    const nameEl = document.createElement("span");
    nameEl.className = "skill-name";
    nameEl.textContent = skill.name || skill.short_code || t.unknown;
    titleWrap.appendChild(nameEl);

    const right = document.createElement("div");
    right.className = "skill-right";

    const countEl = document.createElement("span");
    countEl.className = "skill-count";
    const assigned = Number(skill.assigned_count ?? skill.available_count ?? 0);
    const minReq = Number(skill.minimum ?? 0);
    countEl.textContent = minReq > 0 ? `${assigned}/${minReq}` : String(assigned);
    right.appendChild(countEl);

    top.append(titleWrap, right);
    row.appendChild(top);

    if (showMemberNames) {
      const members =
        Array.isArray(skill.available_members) &&
        skill.available_members.length > 0
          ? skill.available_members
          : Array.isArray(skill.available_users)
            ? skill.available_users
            : [];
      if (members.length > 0) {
        const wrap = document.createElement("div");
        wrap.className = "members-wrap";
        for (const member of members) {
          wrap.appendChild(this._createMemberChip(member, t));
        }
        row.appendChild(wrap);
      } else {
        const empty = document.createElement("div");
        empty.className = "member-empty";
        empty.textContent = t.noAvailableUsers;
        row.appendChild(empty);
      }
    }

    return row;
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }
    const t = getStrings(this._hass);
    const r = this._refs;
    const station = resolveTargetStation(this._hass, this._config);
    const titleText =
      this._config.title || (station ? station.name : t.stationAvailDefaultTitle);
    r.title.textContent = titleText;

    if (!station) {
      r.subtitle.textContent = "";
      r.emptyState.textContent = t.noStation;
      r.emptyState.classList.remove("hidden");
      r.selectorPills.classList.add("hidden");
      r.metaRow.classList.add("hidden");
      r.skillsLabel.classList.add("hidden");
      r.skillsList.classList.add("hidden");
      r.uncheckedLabel.classList.add("hidden");
      r.uncheckedList.classList.add("hidden");
      r.fallbackMembers.classList.add("hidden");
      return;
    }

    const reqIds = station.requirementEntityIds || [];
    const activeEntityId = this._resolveRequirementEntityId(station);
    if (!activeEntityId) {
      r.subtitle.textContent = t.stationAvailDefaultTitle;
      r.emptyState.textContent = t.noRequirements;
      r.emptyState.classList.remove("hidden");
      r.selectorPills.classList.add("hidden");
      r.metaRow.classList.add("hidden");
      r.skillsLabel.classList.add("hidden");
      r.skillsList.classList.add("hidden");
      r.uncheckedLabel.classList.add("hidden");
      r.uncheckedList.classList.add("hidden");
      r.fallbackMembers.classList.add("hidden");
      return;
    }

    r.emptyState.classList.add("hidden");
    const reqState = this._hass.states[activeEntityId];
    const attrs = reqState?.attributes || {};

    r.subtitle.textContent = formatRequirementOptionLabel(
      activeEntityId,
      reqState
    );

    const showSelector =
      this._config.show_selector !== false && reqIds.length > 1;
    r.selectorPills.classList.toggle("hidden", !showSelector);
    if (showSelector) {
      r.selectorPills.setAttribute("aria-label", t.requirementLabel);
      const pillNodes = reqIds.map((eid) => {
        const st = this._hass.states[eid];
        const stAttrs = st?.attributes || {};
        const reqName = stAttrs.requirement_name || stAttrs.friendly_name || eid;
        const reqLevelKey = warningLevelClass(stAttrs.warning_level || st?.state);
        const isSelected = eid === activeEntityId;

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = isSelected ? "req-pill is-selected" : "req-pill";
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", isSelected ? "true" : "false");

        const dot = document.createElement("span");
        dot.className = `req-pill-dot dot-${reqLevelKey}`;
        btn.appendChild(dot);

        const label = document.createElement("span");
        label.textContent = String(reqName);
        btn.appendChild(label);

        btn.addEventListener("click", () => {
          this._selectedEntityId = eid;
          this._render();
        });
        return btn;
      });
      r.selectorPills.replaceChildren(...pillNodes);
    }

    // Meta row: service_level, total available crew, next change
    const metaNodes = [];
    if (attrs.service_level) {
      const chip = document.createElement("span");
      const inService = attrs.service_level === "in_service";
      chip.className = `meta-chip ${inService ? "in-service" : "out-of-service"}`;
      chip.textContent = inService
        ? t.serviceInService
        : t.serviceOutOfService;
      metaNodes.push(chip);
    }
    if (typeof attrs.available_count === "number") {
      const chip = document.createElement("span");
      chip.className = "meta-chip";
      chip.textContent = `${t.availableCrew}: ${attrs.available_count}`;
      metaNodes.push(chip);
    }
    const untilIso = attrs.interval_end || attrs.next_change;
    if (untilIso) {
      const chip = document.createElement("span");
      chip.className = "meta-chip";
      chip.textContent = `${t.until} ${formatShortTime(untilIso, this._hass.language)}`;
      metaNodes.push(chip);
    }
    r.metaRow.replaceChildren(...metaNodes);
    r.metaRow.classList.toggle("hidden", metaNodes.length === 0);

    const showMemberNames = this._config.show_member_names !== false;
    const skills = Array.isArray(attrs.skills) ? attrs.skills : [];
    r.skillsLabel.textContent = t.skillsSection;
    r.skillsLabel.classList.toggle("hidden", skills.length === 0);
    r.skillsList.classList.toggle("hidden", skills.length === 0);
    if (skills.length > 0) {
      r.skillsList.replaceChildren(
        ...skills.map((skill) =>
          this._createSkillRow(skill, t, showMemberNames)
        )
      );
    } else {
      r.skillsList.replaceChildren();
    }

    const showUnchecked = Boolean(this._config.show_unchecked_skills);
    const uncheckedSkills = Array.isArray(attrs.unchecked_skills)
      ? attrs.unchecked_skills
      : [];
    const renderUnchecked = showUnchecked && uncheckedSkills.length > 0;
    r.uncheckedLabel.textContent = t.uncheckedSkillsSection;
    r.uncheckedLabel.classList.toggle("hidden", !renderUnchecked);
    r.uncheckedList.classList.toggle("hidden", !renderUnchecked);
    if (renderUnchecked) {
      r.uncheckedList.replaceChildren(
        ...uncheckedSkills.map((skill) =>
          this._createSkillRow(skill, t, showMemberNames)
        )
      );
    } else {
      r.uncheckedList.replaceChildren();
    }

    const fallbackUsers =
      skills.length === 0 && showMemberNames && Array.isArray(attrs.available_members)
        ? attrs.available_members
        : skills.length === 0 && showMemberNames && Array.isArray(attrs.available_users)
          ? attrs.available_users
          : [];
    r.fallbackMembers.classList.toggle("hidden", fallbackUsers.length === 0);
    if (fallbackUsers.length > 0) {
      r.fallbackMembers.replaceChildren(
        ...fallbackUsers.map((member) => this._createMemberChip(member, t))
      );
    } else {
      r.fallbackMembers.replaceChildren();
    }
  }
}

class BrandweerroosterStationAvailabilityCardEditor extends HTMLElement {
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
    this._syncStations();
    this._syncRequirements();
    this._syncValues();
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    this._syncStations();
    this._syncRequirements();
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
        <label data-ref="requirementLabel"></label>
        <select data-ref="requirementSelect"></select>
      </div>
      <div class="field">
        <label data-ref="titleLabel"></label>
        <input type="text" data-ref="titleInput" />
      </div>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showSelector" />
        <span data-ref="showSelectorLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showMemberNames" />
        <span data-ref="showMemberNamesLabel"></span>
      </label>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showUncheckedSkills" />
        <span data-ref="showUncheckedSkillsLabel"></span>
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
      delete next.requirement_entity;
      delete next.requirement_id;
      if (value) {
        next.device_id = value;
      } else {
        delete next.device_id;
      }
      this._emitConfig(next);
      this._syncRequirements();
    });

    this._refs.requirementSelect.addEventListener("change", () => {
      const value = this._refs.requirementSelect.value;
      const next = { ...this._config };
      delete next.requirement_id;
      if (value) {
        next.requirement_entity = value;
      } else {
        delete next.requirement_entity;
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

    this._refs.showSelector.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_selector: this._refs.showSelector.checked,
      });
    });

    this._refs.showMemberNames.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_member_names: this._refs.showMemberNames.checked,
      });
    });

    this._refs.showUncheckedSkills.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_unchecked_skills: this._refs.showUncheckedSkills.checked,
      });
    });
  }

  _syncStations() {
    if (!this._domReady || !this._hass) {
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

  _syncRequirements() {
    if (!this._domReady || !this._hass) {
      return;
    }
    const t = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    const reqIds = station?.requirementEntityIds || [];
    const select = this._refs.requirementSelect;
    const desiredKeys = [
      "",
      ...reqIds.map(
        (eid) =>
          `${eid}:${formatRequirementOptionLabel(eid, this._hass.states[eid])}`
      ),
    ].join("|");

    if (select.dataset.keys !== desiredKeys) {
      select.dataset.keys = desiredKeys;
      select.replaceChildren();

      const autoOption = document.createElement("option");
      autoOption.value = "";
      autoOption.textContent = t.editorAutoRequirement;
      select.appendChild(autoOption);

      for (const eid of reqIds) {
        const option = document.createElement("option");
        option.value = eid;
        option.textContent = formatRequirementOptionLabel(
          eid,
          this._hass.states[eid]
        );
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
    r.requirementLabel.textContent = t.editorRequirement;
    r.titleLabel.textContent = t.editorTitle;
    r.showSelectorLabel.textContent = t.editorShowSelector;
    r.showMemberNamesLabel.textContent = t.editorShowMemberNames;
    r.showUncheckedSkillsLabel.textContent = t.editorShowUncheckedSkills;

    r.stationSelect.value = this._config.device_id || "";
    r.requirementSelect.value = this._config.requirement_entity || "";
    if (this.shadowRoot.activeElement !== r.titleInput) {
      r.titleInput.value = this._config.title || "";
    }
    r.showSelector.checked = this._config.show_selector !== false;
    r.showMemberNames.checked = this._config.show_member_names !== false;
    r.showUncheckedSkills.checked = Boolean(this._config.show_unchecked_skills);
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

const INCIDENT_STATS_STYLES = `
  .stats-refresh-btn {
    flex-shrink: 0;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
    border-radius: 999px;
    padding: 4px 12px;
    min-height: 28px;
    font-size: 0.78rem;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
  }
  .stats-refresh-btn:hover {
    border-color: var(--primary-color, #03a9f4);
  }
  .flip-board {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .flip-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 4px 0;
  }
  .flip-row + .flip-row {
    border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.2));
    padding-top: 10px;
  }
  .flip-row.is-total {
    border-top: 2px solid var(--divider-color, rgba(127, 127, 127, 0.35));
    padding-top: 11px;
    margin-top: 2px;
  }
  .flip-label {
    font-size: 0.92rem;
    font-weight: 500;
    color: var(--primary-text-color);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    min-width: 0;
  }
  .flip-row.is-other .flip-label {
    color: var(--secondary-text-color);
  }
  .flip-row.is-total .flip-label {
    font-weight: 700;
    color: var(--primary-text-color);
  }
  .flip-digits {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
    perspective: 240px;
  }
  @keyframes flip-drop {
    0% {
      transform: rotateX(-85deg);
      filter: brightness(1.35);
    }
    55% {
      transform: rotateX(12deg);
      filter: brightness(0.95);
    }
    100% {
      transform: rotateX(0deg);
      filter: brightness(1);
    }
  }
  .flip-tile {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 38px;
    border-radius: 5px;
    background: linear-gradient(180deg, #272b33 0%, #22262d 49%, #14161a 51%, #191c22 100%);
    color: #ffffff;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.4rem;
    font-weight: 700;
    line-height: 1;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.12);
    transform-origin: center center;
  }
  .flip-tile::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    height: 1px;
    background: rgba(0, 0, 0, 0.72);
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.06);
    pointer-events: none;
  }
  .flip-tile::before {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    top: calc(50% - 3px);
    height: 6px;
    background:
      linear-gradient(#0b0c0e, #0b0c0e) left center / 2px 6px no-repeat,
      linear-gradient(#0b0c0e, #0b0c0e) right center / 2px 6px no-repeat;
    pointer-events: none;
  }
  .flip-tile.is-leading {
    color: rgba(255, 255, 255, 0.28);
  }
  .flip-tile.is-flipping {
    animation: flip-drop 380ms cubic-bezier(0.22, 0.61, 0.36, 1) backwards;
  }
  @media (prefers-reduced-motion: reduce) {
    .flip-tile.is-flipping {
      animation: none;
    }
  }
  .stats-note {
    font-size: 0.78rem;
    color: var(--secondary-text-color);
  }
  .stats-error {
    padding: 10px 12px;
    border-radius: 8px;
    font-size: 0.84rem;
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent);
    color: var(--error-color, #c62828);
  }
`;

const STATS_PRESET_OPTIONS = [
  "past_week",
  "past_month",
  "current_year",
  "past_365_days",
  "custom",
];

function formatDateInputValue(date) {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
}

function formatStatsDateLabel(isoString, locale) {
  if (!isoString) {
    return "";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return String(isoString);
  }
  return date.toLocaleDateString(locale || undefined, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

function getStatsPresetLabel(preset, t) {
  switch (preset) {
    case "past_week":
      return t.presetPastWeek;
    case "past_month":
      return t.presetPastMonth;
    case "current_year":
      return t.presetCurrentYear;
    case "past_365_days":
      return t.presetPast365Days;
    default:
      return t.presetCustom;
  }
}

class BrandweerroosterIncidentStatsCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(INCIDENT_STATS_EDITOR_TAG);
  }

  static getStubConfig() {
    return {
      default_preset: "current_year",
      show_zero_tasks: false,
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._domReady = false;
    this._refs = {};
    this._activePreset = "current_year";
    this._customStart = "";
    this._customEnd = "";
    this._stats = null;
    this._prevCounts = new Map();
    this._loading = false;
    this._error = null;
    this._fetchSeq = 0;
    this._lastEntryId = null;
    this._lastIncidentSig = null;
    this._hasLoadedOnce = false;
  }

  setConfig(config) {
    const prevPreset = this._config?.default_preset || "current_year";
    const prevStart = this._config?.start_date || "";
    const prevEnd = this._config?.end_date || "";

    this._config = {
      default_preset: "current_year",
      show_zero_tasks: false,
      ...(config || {}),
    };

    const nextPreset = STATS_PRESET_OPTIONS.includes(this._config.default_preset)
      ? this._config.default_preset
      : "current_year";
    const nextStart = this._config.start_date || "";
    const nextEnd = this._config.end_date || "";

    if (
      !this._hasLoadedOnce ||
      prevPreset !== nextPreset ||
      prevStart !== nextStart ||
      prevEnd !== nextEnd
    ) {
      this._activePreset = nextPreset;
      const now = new Date();
      const monthAgo = new Date(now.getTime() - 30 * 24 * 3600 * 1000);
      this._customStart = nextStart || formatDateInputValue(monthAgo);
      this._customEnd = nextEnd || formatDateInputValue(now);
      this._hasLoadedOnce = false;
    }

    this._ensureDom();
    this._render();
    this._maybeFetchStats(true);
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureDom();
    const station = resolveTargetStation(this._hass, this._config);
    const entryId = station?.configEntryId || null;
    const latestEntity = station?.latestIncidentEntityId
      ? this._hass.states[station.latestIncidentEntityId]
      : null;
    const incidentSig = latestEntity
      ? `${latestEntity.state}|${latestEntity.attributes?.incident_id || ""}`
      : "";

    const entryChanged = entryId !== this._lastEntryId;
    const incidentChanged =
      this._hasLoadedOnce &&
      this._lastIncidentSig !== null &&
      incidentSig !== this._lastIncidentSig;

    this._lastEntryId = entryId;
    this._lastIncidentSig = incidentSig;

    this._render();
    if (entryChanged || incidentChanged || !this._hasLoadedOnce) {
      this._maybeFetchStats(entryChanged || incidentChanged);
    }
  }

  getCardSize() {
    return 4;
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = CARD_STYLES + INCIDENT_STATS_STYLES;

    const card = document.createElement("ha-card");
    card.innerHTML = `
      <div class="header">
        <div class="title-wrap">
          <h2 class="title" data-ref="title"></h2>
          <div class="subtitle" data-ref="subtitle"></div>
        </div>
        <button type="button" class="stats-refresh-btn" data-ref="refreshBtn"></button>
      </div>
      <div class="empty-state hidden" data-ref="emptyState"></div>
      <div class="stats-error hidden" data-ref="errorBox"></div>
      <div class="stats-note hidden" data-ref="statusNote"></div>
      <div class="flip-board hidden" data-ref="statsBoard"></div>
      <div class="stats-note hidden" data-ref="truncatedNote"></div>
    `;

    this.shadowRoot.append(style, card);
    for (const el of card.querySelectorAll("[data-ref]")) {
      this._refs[el.dataset.ref] = el;
    }

    this._refs.refreshBtn.addEventListener("click", () => {
      this._fetchStats();
    });
  }

  _maybeFetchStats(force) {
    if (!this._hass || !this._domReady) {
      return;
    }
    const station = resolveTargetStation(this._hass, this._config);
    if (!station) {
      return;
    }
    if (force || !this._hasLoadedOnce) {
      this._fetchStats();
    }
  }

  async _fetchStats() {
    if (!this._hass) {
      return;
    }
    const t = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    if (!station) {
      return;
    }

    const serviceData = {};
    if (station.configEntryId) {
      serviceData.config_entry_id = station.configEntryId;
    }

    if (this._activePreset === "custom") {
      if (
        !this._customStart ||
        !this._customEnd ||
        this._customEnd < this._customStart
      ) {
        this._error = t.statsInvalidRange;
        this._loading = false;
        this._render();
        return;
      }
      serviceData.start_time = this._customStart;
      serviceData.end_time = this._customEnd;
    } else {
      serviceData.preset = this._activePreset;
    }

    this._hasLoadedOnce = true;
    const seq = ++this._fetchSeq;
    this._loading = true;
    this._error = null;
    this._render();

    try {
      const resp = await this._hass.callWS({
        type: "call_service",
        domain: DOMAIN,
        service: "get_incident_stats",
        service_data: serviceData,
        return_response: true,
      });
      if (seq !== this._fetchSeq) {
        return;
      }
      this._stats = resp?.response || resp || null;
    } catch (err) {
      if (seq !== this._fetchSeq) {
        return;
      }
      this._error = err?.message || t.statsError;
    } finally {
      if (seq === this._fetchSeq) {
        this._loading = false;
        this._render();
      }
    }
  }

  _buildFlipDigits(count, digitWidth, rowKey) {
    const num = Math.max(0, Math.floor(Number(count) || 0));
    const padded = String(num).padStart(digitWidth, "0");
    const prevPadded = this._prevCounts.get(rowKey);
    const wrap = document.createElement("div");
    wrap.className = "flip-digits";
    wrap.setAttribute("aria-label", String(num));

    let seenNonZero = false;
    for (let i = 0; i < padded.length; i++) {
      const ch = padded[i];
      const isLast = i === padded.length - 1;
      if (ch !== "0") {
        seenNonZero = true;
      }
      const isLeading = !seenNonZero && !isLast;
      const tile = document.createElement("span");
      tile.className = isLeading ? "flip-tile is-leading" : "flip-tile";
      tile.textContent = ch;
      const changed =
        !prevPadded || prevPadded.length !== padded.length || prevPadded[i] !== ch;
      if (changed) {
        tile.classList.add("is-flipping");
        tile.style.animationDelay = `${i * 45}ms`;
      }
      wrap.appendChild(tile);
    }
    this._prevCounts.set(rowKey, padded);
    return wrap;
  }

  _renderFlipRow(label, count, digitWidth, rowKey, modifier) {
    const row = document.createElement("div");
    row.className = modifier ? `flip-row ${modifier}` : "flip-row";

    const labelEl = document.createElement("span");
    labelEl.className = "flip-label";
    labelEl.textContent = label;

    row.append(labelEl, this._buildFlipDigits(count, digitWidth, rowKey));
    return row;
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }
    const t = getStrings(this._hass);
    const r = this._refs;
    const station = resolveTargetStation(this._hass, this._config);

    r.title.textContent =
      this._config.title || t.incidentStatsDefaultTitle;
    r.refreshBtn.textContent = t.statsRefresh;

    if (!station) {
      r.subtitle.textContent = "";
      r.emptyState.textContent = t.noStation;
      r.emptyState.classList.remove("hidden");
      r.errorBox.classList.add("hidden");
      r.statusNote.classList.add("hidden");
      r.statsBoard.classList.add("hidden");
      r.truncatedNote.classList.add("hidden");
      return;
    }

    r.emptyState.classList.add("hidden");

    if (this._stats?.start_time && this._stats?.end_time) {
      const startText = formatStatsDateLabel(
        this._stats.start_time,
        this._hass.language
      );
      const endText = formatStatsDateLabel(
        this._stats.end_time,
        this._hass.language
      );
      r.subtitle.textContent = `${station.name} · ${startText} – ${endText}`;
    } else {
      r.subtitle.textContent = `${station.name} · ${getStatsPresetLabel(this._activePreset, t)}`;
    }

    if (this._error) {
      r.errorBox.textContent = this._error;
      r.errorBox.classList.remove("hidden");
    } else {
      r.errorBox.classList.add("hidden");
    }

    if (this._loading) {
      r.statusNote.textContent = t.statsLoading;
      r.statusNote.classList.remove("hidden");
    } else {
      r.statusNote.classList.add("hidden");
    }

    const total = Math.max(0, Math.floor(Number(this._stats?.total_incidents ?? 0)));
    const tasks = Array.isArray(this._stats?.tasks) ? this._stats.tasks : [];
    const unassigned = Math.max(
      0,
      Math.floor(Number(this._stats?.unassigned_incidents ?? 0))
    );
    const showZero = Boolean(this._config.show_zero_tasks);

    const visibleTasks = showZero
      ? tasks
      : tasks.filter((item) => Number(item.count) > 0);
    const maxVal = Math.max(
      total,
      unassigned,
      ...visibleTasks.map((item) => Number(item.count) || 0)
    );
    const digitWidth = Math.max(3, String(maxVal).length);

    const rows = visibleTasks.map((item) =>
      this._renderFlipRow(
        item.name || `Task ${item.task_id}`,
        Number(item.count) || 0,
        digitWidth,
        `task:${item.task_id}`,
        ""
      )
    );
    if (unassigned > 0) {
      rows.push(
        this._renderFlipRow(
          t.statsOtherTask,
          unassigned,
          digitWidth,
          "unassigned",
          "is-other"
        )
      );
    }

    if (rows.length > 0) {
      rows.push(
        this._renderFlipRow(
          t.statsTotalLabel,
          total,
          digitWidth,
          "total",
          "is-total"
        )
      );
      r.statsBoard.replaceChildren(...rows);
      r.statsBoard.classList.remove("hidden");
    } else if (!this._loading && this._stats) {
      r.statsBoard.replaceChildren();
      r.statsBoard.classList.add("hidden");
      r.statusNote.textContent = t.statsEmpty;
      r.statusNote.classList.remove("hidden");
    } else {
      r.statsBoard.replaceChildren();
      r.statsBoard.classList.add("hidden");
    }

    r.truncatedNote.textContent = t.statsTruncated;
    r.truncatedNote.classList.toggle("hidden", !this._stats?.truncated);
  }
}

class BrandweerroosterIncidentStatsCardEditor extends HTMLElement {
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
    this._syncStations();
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
        <label data-ref="presetLabel"></label>
        <select data-ref="presetSelect"></select>
      </div>
      <div class="field hidden" data-ref="startDateField">
        <label data-ref="startDateLabel"></label>
        <input type="date" data-ref="startDateInput" />
      </div>
      <div class="field hidden" data-ref="endDateField">
        <label data-ref="endDateLabel"></label>
        <input type="date" data-ref="endDateInput" />
      </div>
      <div class="field">
        <label data-ref="titleLabel"></label>
        <input type="text" data-ref="titleInput" />
      </div>
      <label class="toggle-row">
        <input type="checkbox" data-ref="showZeroTasks" />
        <span data-ref="showZeroTasksLabel"></span>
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

    this._refs.presetSelect.addEventListener("change", () => {
      const value = this._refs.presetSelect.value;
      const next = { ...this._config, default_preset: value };
      if (value !== "custom") {
        delete next.start_date;
        delete next.end_date;
      }
      this._emitConfig(next);
      this._syncValues();
    });

    this._refs.startDateInput.addEventListener("change", () => {
      const next = { ...this._config };
      if (this._refs.startDateInput.value) {
        next.start_date = this._refs.startDateInput.value;
      } else {
        delete next.start_date;
      }
      this._emitConfig(next);
    });

    this._refs.endDateInput.addEventListener("change", () => {
      const next = { ...this._config };
      if (this._refs.endDateInput.value) {
        next.end_date = this._refs.endDateInput.value;
      } else {
        delete next.end_date;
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

    this._refs.showZeroTasks.addEventListener("change", () => {
      this._emitConfig({
        ...this._config,
        show_zero_tasks: this._refs.showZeroTasks.checked,
      });
    });
  }

  _syncStations() {
    if (!this._domReady || !this._hass) {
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
    r.presetLabel.textContent = t.editorDefaultPreset;
    r.startDateLabel.textContent = t.editorStartDate;
    r.endDateLabel.textContent = t.editorEndDate;
    r.titleLabel.textContent = t.editorTitle;
    r.showZeroTasksLabel.textContent = t.editorShowZeroTasks;

    const presetKey = STATS_PRESET_OPTIONS.map(
      (p) => `${p}:${getStatsPresetLabel(p, t)}`
    ).join("|");
    if (r.presetSelect.dataset.keys !== presetKey) {
      r.presetSelect.dataset.keys = presetKey;
      r.presetSelect.replaceChildren();
      for (const preset of STATS_PRESET_OPTIONS) {
        const opt = document.createElement("option");
        opt.value = preset;
        opt.textContent = getStatsPresetLabel(preset, t);
        r.presetSelect.appendChild(opt);
      }
    }

    const activePreset = this._config.default_preset || "current_year";
    const isCustom = activePreset === "custom";
    r.stationSelect.value = this._config.device_id || "";
    r.presetSelect.value = activePreset;
    r.startDateField.classList.toggle("hidden", !isCustom);
    r.endDateField.classList.toggle("hidden", !isCustom);
    r.startDateInput.value = this._config.start_date || "";
    r.endDateInput.value = this._config.end_date || "";
    if (this.shadowRoot.activeElement !== r.titleInput) {
      r.titleInput.value = this._config.title || "";
    }
    r.showZeroTasks.checked = Boolean(this._config.show_zero_tasks);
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
if (!customElements.get(MAP_CARD_TAG)) {
  customElements.define(MAP_CARD_TAG, BrandweerroosterMapCard);
}
if (!customElements.get(MAP_EDITOR_TAG)) {
  customElements.define(MAP_EDITOR_TAG, BrandweerroosterMapCardEditor);
}
if (!customElements.get(STATION_AVAILABILITY_CARD_TAG)) {
  customElements.define(
    STATION_AVAILABILITY_CARD_TAG,
    BrandweerroosterStationAvailabilityCard
  );
}
if (!customElements.get(STATION_AVAILABILITY_EDITOR_TAG)) {
  customElements.define(
    STATION_AVAILABILITY_EDITOR_TAG,
    BrandweerroosterStationAvailabilityCardEditor
  );
}
if (!customElements.get(INCIDENT_STATS_CARD_TAG)) {
  customElements.define(
    INCIDENT_STATS_CARD_TAG,
    BrandweerroosterIncidentStatsCard
  );
}
if (!customElements.get(INCIDENT_STATS_EDITOR_TAG)) {
  customElements.define(
    INCIDENT_STATS_EDITOR_TAG,
    BrandweerroosterIncidentStatsCardEditor
  );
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
if (!window.customCards.some((card) => card.type === MAP_CARD_TAG)) {
  window.customCards.push({
    type: MAP_CARD_TAG,
    name: "Brandweerrooster Incident Map",
    description:
      "Standard Home Assistant map showing the fire station, incident location, and driving route.",
    preview: true,
  });
}
if (
  !window.customCards.some(
    (card) => card.type === STATION_AVAILABILITY_CARD_TAG
  )
) {
  window.customCards.push({
    type: STATION_AVAILABILITY_CARD_TAG,
    name: "Brandweerrooster Station Availability",
    description:
      "Select an availability requirement and view full staffing broken down by skill with available user names.",
    preview: true,
  });
}
if (
  !window.customCards.some((card) => card.type === INCIDENT_STATS_CARD_TAG)
) {
  window.customCards.push({
    type: INCIDENT_STATS_CARD_TAG,
    name: "Brandweerrooster Incidents per Task",
    description:
      "Count incidents per task (vehicle) over preset periods or a custom date range.",
    preview: true,
  });
}

function isSafeHttpUrl(rawUrl) {
  if (typeof rawUrl !== "string") {
    return false;
  }
  return rawUrl.startsWith("https://") || rawUrl.startsWith("http://");
}

class BrandweerroosterAnnouncementsCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._config = {};
    this._expandedIds = new Set();
    this._domReady = false;
  }

  static getConfigElement() {
    return document.createElement(ANNOUNCEMENTS_EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const stations = discoverStations(hass);
    return {
      ...(stations.length > 0 ? { device_id: stations[0].deviceId } : {}),
      max_items: 5,
      show_content: true,
      show_polls: true,
      show_attachments: true,
      show_system_announcements: true,
    };
  }

  setConfig(config) {
    this._config = {
      max_items: 5,
      show_content: true,
      show_polls: true,
      show_attachments: true,
      show_system_announcements: true,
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

  getCardSize() {
    return 4;
  }

  _ensureDom() {
    if (this._domReady) {
      return;
    }
    this._domReady = true;

    const style = document.createElement("style");
    style.textContent = `
      :host {
        display: block;
      }
      ha-card {
        padding: 16px;
        background: var(--ha-card-background, var(--card-background-color, #fff));
        color: var(--primary-text-color);
      }
      .header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 12px;
      }
      .title-group {
        min-width: 0;
      }
      .title {
        font-size: 16px;
        font-weight: 600;
        line-height: 1.25;
      }
      .subtitle {
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-top: 2px;
      }
      .count-pill {
        font-size: 12px;
        font-weight: 600;
        padding: 2px 10px;
        border-radius: 999px;
        background: var(--secondary-background-color);
        color: var(--primary-text-color);
        white-space: nowrap;
      }
      .list {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .item {
        border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
        border-radius: 10px;
        padding: 12px;
        background: var(--card-background-color, var(--ha-card-background, #fff));
      }
      .item-header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 8px;
      }
      .item-subject {
        font-size: 14px;
        font-weight: 600;
        line-height: 1.3;
        word-break: break-word;
      }
      .system-badge {
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        padding: 2px 7px;
        border-radius: 999px;
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.14);
        color: var(--primary-color);
        white-space: nowrap;
      }
      .meta {
        display: flex;
        align-items: center;
        gap: 6px;
        margin-top: 4px;
        font-size: 12px;
        color: var(--secondary-text-color);
        flex-wrap: wrap;
      }
      .avatar {
        width: 18px;
        height: 18px;
        border-radius: 50%;
        object-fit: cover;
        flex-shrink: 0;
      }
      .content {
        margin-top: 8px;
        font-size: 13px;
        line-height: 1.45;
        white-space: pre-line;
        word-break: break-word;
        color: var(--primary-text-color);
      }
      .toggle-btn {
        margin-top: 4px;
        padding: 0;
        border: none;
        background: transparent;
        color: var(--primary-color);
        font-size: 12px;
        font-weight: 500;
        cursor: pointer;
      }
      .poll {
        margin-top: 10px;
        padding-top: 8px;
        border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
      }
      .poll-subject {
        font-size: 12px;
        font-weight: 600;
        margin-bottom: 6px;
      }
      .poll-row {
        margin-bottom: 5px;
      }
      .poll-label-row {
        display: flex;
        justify-content: space-between;
        font-size: 12px;
        gap: 8px;
        margin-bottom: 2px;
      }
      .poll-bar-bg {
        height: 6px;
        border-radius: 999px;
        background: var(--secondary-background-color);
        overflow: hidden;
      }
      .poll-bar-fill {
        height: 100%;
        border-radius: 999px;
        background: var(--primary-color);
      }
      .attachments {
        margin-top: 8px;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .attachment-link {
        font-size: 12px;
        color: var(--primary-color);
        text-decoration: none;
        padding: 2px 8px;
        border-radius: 999px;
        background: var(--secondary-background-color);
      }
      .attachment-link:hover {
        text-decoration: underline;
      }
      .empty {
        font-size: 13px;
        color: var(--secondary-text-color);
        padding: 8px 0 2px;
      }
    `;

    const card = document.createElement("ha-card");
    const header = document.createElement("div");
    header.className = "header";

    const titleGroup = document.createElement("div");
    titleGroup.className = "title-group";
    const titleEl = document.createElement("div");
    titleEl.className = "title";
    const subtitleEl = document.createElement("div");
    subtitleEl.className = "subtitle";
    titleGroup.appendChild(titleEl);
    titleGroup.appendChild(subtitleEl);

    const countPill = document.createElement("div");
    countPill.className = "count-pill";

    header.appendChild(titleGroup);
    header.appendChild(countPill);

    const body = document.createElement("div");
    body.className = "list";

    card.appendChild(header);
    card.appendChild(body);
    this.shadowRoot.appendChild(style);
    this.shadowRoot.appendChild(card);

    this._titleEl = titleEl;
    this._subtitleEl = subtitleEl;
    this._countPill = countPill;
    this._bodyEl = body;
  }

  _buildAnnouncementItem(item, strings) {
    const card = document.createElement("div");
    card.className = "item";

    const itemHeader = document.createElement("div");
    itemHeader.className = "item-header";
    const subjectEl = document.createElement("div");
    subjectEl.className = "item-subject";
    subjectEl.textContent = item.subject || strings.announcementUntitled;
    itemHeader.appendChild(subjectEl);
    if (item.system_announcement) {
      const badge = document.createElement("span");
      badge.className = "system-badge";
      badge.textContent = strings.announcementSystem;
      itemHeader.appendChild(badge);
    }
    card.appendChild(itemHeader);

    const meta = document.createElement("div");
    meta.className = "meta";
    if (isSafeHttpUrl(item.creator_photo_url)) {
      const avatar = document.createElement("img");
      avatar.className = "avatar";
      avatar.src = item.creator_photo_url;
      avatar.alt = item.creator_name || "";
      meta.appendChild(avatar);
    }
    const metaParts = [];
    if (item.creator_name) {
      metaParts.push(item.creator_name);
    }
    const refTs = item.publish_from || item.created_at;
    if (refTs) {
      metaParts.push(formatShortTime(refTs, this._hass?.language));
    }
    if (metaParts.length > 0) {
      const metaText = document.createElement("span");
      metaText.textContent = metaParts.join(" · ");
      meta.appendChild(metaText);
      card.appendChild(meta);
    }

    if (this._config.show_content !== false && item.content) {
      const fullText = String(item.content);
      const isLong = fullText.length > 220;
      const expanded = this._expandedIds.has(item.announcement_id);
      const contentEl = document.createElement("div");
      contentEl.className = "content";
      contentEl.textContent =
        isLong && !expanded ? `${fullText.slice(0, 220).trimEnd()}…` : fullText;
      card.appendChild(contentEl);

      if (isLong) {
        const toggleBtn = document.createElement("button");
        toggleBtn.type = "button";
        toggleBtn.className = "toggle-btn";
        toggleBtn.textContent = expanded
          ? strings.announcementShowLess
          : strings.announcementReadMore;
        toggleBtn.addEventListener("click", () => {
          if (this._expandedIds.has(item.announcement_id)) {
            this._expandedIds.delete(item.announcement_id);
          } else {
            this._expandedIds.add(item.announcement_id);
          }
          this._render();
        });
        card.appendChild(toggleBtn);
      }
    }

    if (
      this._config.show_polls !== false &&
      item.poll &&
      Array.isArray(item.poll.answers) &&
      item.poll.answers.length > 0
    ) {
      const pollWrap = document.createElement("div");
      pollWrap.className = "poll";
      if (item.poll.subject) {
        const pollSubject = document.createElement("div");
        pollSubject.className = "poll-subject";
        pollSubject.textContent = item.poll.subject;
        pollWrap.appendChild(pollSubject);
      }
      const totalVotes = Number(item.poll.total_votes) || 0;
      for (const ans of item.poll.answers) {
        const votes = Number(ans.votes) || 0;
        const pct = totalVotes > 0 ? Math.round((votes / totalVotes) * 100) : 0;
        const row = document.createElement("div");
        row.className = "poll-row";

        const labelRow = document.createElement("div");
        labelRow.className = "poll-label-row";
        const labelEl = document.createElement("span");
        labelEl.textContent = String(ans.answer || "");
        const countEl = document.createElement("span");
        const voteWord =
          votes === 1
            ? strings.announcementPollVoteSingular
            : strings.announcementPollVotes;
        countEl.textContent = `${votes} ${voteWord} (${pct}%)`;
        labelRow.appendChild(labelEl);
        labelRow.appendChild(countEl);

        const barBg = document.createElement("div");
        barBg.className = "poll-bar-bg";
        const barFill = document.createElement("div");
        barFill.className = "poll-bar-fill";
        barFill.style.width = `${pct}%`;
        barBg.appendChild(barFill);

        row.appendChild(labelRow);
        row.appendChild(barBg);
        pollWrap.appendChild(row);
      }
      card.appendChild(pollWrap);
    }

    if (
      this._config.show_attachments !== false &&
      Array.isArray(item.attachments) &&
      item.attachments.length > 0
    ) {
      const attWrap = document.createElement("div");
      attWrap.className = "attachments";
      for (const att of item.attachments) {
        if (!att || !isSafeHttpUrl(att.url)) {
          continue;
        }
        const link = document.createElement("a");
        link.className = "attachment-link";
        link.href = att.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = `📎 ${att.file_name || strings.announcementAttachments}`;
        attWrap.appendChild(link);
      }
      if (attWrap.childElementCount > 0) {
        card.appendChild(attWrap);
      }
    }

    return card;
  }

  _render() {
    if (!this._domReady || !this._hass) {
      return;
    }
    const strings = getStrings(this._hass);
    const station = resolveTargetStation(this._hass, this._config);
    this._titleEl.textContent = this._config.title || strings.announcementsTitle;
    this._bodyEl.replaceChildren();

    if (!station || !station.latestAnnouncementEntityId) {
      this._subtitleEl.textContent = "";
      this._countPill.textContent = "0";
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = strings.noStation;
      this._bodyEl.appendChild(empty);
      return;
    }

    this._subtitleEl.textContent = station.name || "";
    const stateObj = this._hass.states[station.latestAnnouncementEntityId];
    const attrs = stateObj?.attributes || {};
    let items = Array.isArray(attrs.announcements) ? attrs.announcements : [];
    if (this._config.show_system_announcements === false) {
      items = items.filter((item) => !item?.system_announcement);
    }
    const maxItems = Math.min(Math.max(Number(this._config.max_items) || 5, 1), 10);
    this._countPill.textContent = String(items.length);

    const visible = items.slice(0, maxItems);
    if (visible.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = strings.announcementsEmpty;
      this._bodyEl.appendChild(empty);
      return;
    }

    for (const item of visible) {
      this._bodyEl.appendChild(this._buildAnnouncementItem(item, strings));
    }
  }
}

class BrandweerroosterAnnouncementsCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._config = {};
    this._domReady = false;
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _emitConfig(next) {
    this._config = next;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: next },
        bubbles: true,
        composed: true,
      })
    );
  }

  _render() {
    if (!this._hass) {
      return;
    }
    const strings = getStrings(this._hass);
    const stations = discoverStations(this._hass);

    this.shadowRoot.replaceChildren();
    const style = document.createElement("style");
    style.textContent = `
      .editor { display: flex; flex-direction: column; gap: 12px; padding: 8px 0; }
      label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
      label.toggle { flex-direction: row; align-items: center; justify-content: space-between; }
      input[type="text"], input[type="number"], select {
        padding: 8px 10px;
        border-radius: 6px;
        border: 1px solid var(--divider-color, #ccc);
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color);
        font-size: 14px;
      }
    `;
    const wrap = document.createElement("div");
    wrap.className = "editor";

    const stationLabel = document.createElement("label");
    stationLabel.textContent = strings.editorStation;
    const stationSelect = document.createElement("select");
    for (const st of stations) {
      const opt = document.createElement("option");
      opt.value = st.deviceId;
      opt.textContent = st.name;
      opt.selected = st.deviceId === this._config.device_id;
      stationSelect.appendChild(opt);
    }
    stationSelect.addEventListener("change", () => {
      this._emitConfig({ ...this._config, device_id: stationSelect.value });
    });
    stationLabel.appendChild(stationSelect);
    wrap.appendChild(stationLabel);

    const titleLabel = document.createElement("label");
    titleLabel.textContent = strings.editorTitle;
    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.value = this._config.title || "";
    titleInput.placeholder = strings.announcementsTitle;
    titleInput.addEventListener("input", () => {
      const next = { ...this._config };
      if (titleInput.value.trim()) {
        next.title = titleInput.value;
      } else {
        delete next.title;
      }
      this._emitConfig(next);
    });
    titleLabel.appendChild(titleInput);
    wrap.appendChild(titleLabel);

    const maxLabel = document.createElement("label");
    maxLabel.textContent = strings.editorMaxItems;
    const maxInput = document.createElement("input");
    maxInput.type = "number";
    maxInput.min = "1";
    maxInput.max = "10";
    maxInput.value = String(this._config.max_items ?? 5);
    maxInput.addEventListener("change", () => {
      const parsed = Math.min(Math.max(Number(maxInput.value) || 5, 1), 10);
      this._emitConfig({ ...this._config, max_items: parsed });
    });
    maxLabel.appendChild(maxInput);
    wrap.appendChild(maxLabel);

    const toggles = [
      ["show_content", strings.editorShowContent, true],
      ["show_polls", strings.editorShowPolls, true],
      ["show_attachments", strings.editorShowAttachments, true],
      ["show_system_announcements", strings.editorShowSystem, true],
    ];
    for (const [key, labelText, defVal] of toggles) {
      const row = document.createElement("label");
      row.className = "toggle";
      const span = document.createElement("span");
      span.textContent = labelText;
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = this._config[key] ?? defVal;
      checkbox.addEventListener("change", () => {
        this._emitConfig({ ...this._config, [key]: checkbox.checked });
      });
      row.appendChild(span);
      row.appendChild(checkbox);
      wrap.appendChild(row);
    }

    this.shadowRoot.appendChild(style);
    this.shadowRoot.appendChild(wrap);
  }
}

if (!customElements.get(ANNOUNCEMENTS_CARD_TAG)) {
  customElements.define(
    ANNOUNCEMENTS_CARD_TAG,
    BrandweerroosterAnnouncementsCard
  );
}
if (!customElements.get(ANNOUNCEMENTS_EDITOR_TAG)) {
  customElements.define(
    ANNOUNCEMENTS_EDITOR_TAG,
    BrandweerroosterAnnouncementsCardEditor
  );
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === ANNOUNCEMENTS_CARD_TAG)) {
  window.customCards.push({
    type: ANNOUNCEMENTS_CARD_TAG,
    name: "Brandweerrooster Announcements",
    description:
      "Display recent station announcements with author, text, polls, and attachments.",
    preview: true,
  });
}
