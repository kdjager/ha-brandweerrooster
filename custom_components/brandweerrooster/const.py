# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Constants for Brandweerrooster."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "brandweerrooster"
ATTRIBUTION = "Data provided by Brandweerrooster"

HOST_BRANDWEERROOSTER = "www.brandweerrooster.nl"
HOST_FIRESERVICEROTA = "www.fireservicerota.co.uk"
DEFAULT_HOST = HOST_BRANDWEERROOSTER
SUPPORTED_HOSTS = (
    HOST_BRANDWEERROOSTER,
    HOST_FIRESERVICEROTA,
)
SERVICE_NAME_BRANDWEERROOSTER = "Brandweerrooster"
SERVICE_NAME_FIRESERVICEROTA = "FireServiceRota"


def normalize_host(raw: str | None) -> str:
    """Normalize a configured Brandweerrooster/FSR host name."""
    text = (raw or "").strip().lower()
    for prefix in ("https://", "http://", "wss://", "ws://"):
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break
    host = text.split("/", maxsplit=1)[0].strip()
    return host or DEFAULT_HOST


def resolve_service_name(host: str | None) -> str:
    """Return the human-readable service name matching the configured host."""
    if "fireservicerota" in normalize_host(host):
        return SERVICE_NAME_FIRESERVICEROTA
    return SERVICE_NAME_BRANDWEERROOSTER


def build_base_url(host: str | None) -> str:
    """Build the HTTPS base URL for the configured host."""
    return f"https://{normalize_host(host)}"


def build_api_url(host: str | None) -> str:
    """Build the REST API v2 base URL for the configured host."""
    return f"{build_base_url(host)}/api/v2"


def build_oauth_token_url(host: str | None) -> str:
    """Build the OAuth2 token endpoint URL for the configured host."""
    return f"{build_base_url(host)}/oauth/token"


def build_ws_url(host: str | None) -> str:
    """Build the ActionCable WebSocket URL for the configured host."""
    return f"wss://{normalize_host(host)}/cable"


DEFAULT_SCAN_INTERVAL_MINUTES = 5
MIN_SCAN_INTERVAL_MINUTES = 1
MAX_SCAN_INTERVAL_MINUTES = 60
DEFAULT_SCAN_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES)
DEFAULT_SCHEDULE_LOOKAHEAD_DAYS = 14
CALENDAR_RANGE_CACHE_TTL_SECONDS = 60

AVAILABILITY_AVAILABLE = "available"
AVAILABILITY_UNAVAILABLE = "unavailable"

WARNING_LEVEL_BELOW_REQUIRED = "below_required"
WARNING_LEVEL_ON_REQUIRED = "on_required"
WARNING_LEVEL_BELOW_BUFFER = "below_buffer"
WARNING_LEVEL_ON_BUFFER = "on_buffer"
WARNING_LEVEL_ABOVE_BUFFER = "above_buffer"
WARNING_LEVEL_OPTIONS = (
    WARNING_LEVEL_BELOW_REQUIRED,
    WARNING_LEVEL_ON_REQUIRED,
    WARNING_LEVEL_BELOW_BUFFER,
    WARNING_LEVEL_ON_BUFFER,
    WARNING_LEVEL_ABOVE_BUFFER,
)
SERVICE_LEVEL_IN_SERVICE = "in_service"
SERVICE_LEVEL_OUT_OF_SERVICE = "out_of_service"
DEFAULT_REQUIREMENT_SCHEDULE_DAYS = 2

EVENT_INCIDENT = f"{DOMAIN}_incident"
INCIDENT_TYPE_ALERT = "incident_alert"
ACTIVE_ALERT_FALLBACK_WINDOW = timedelta(minutes=10)
INACTIVE_INCIDENT_STATES = frozenset({"finished", "failed"})

WS_BASE_URL = build_ws_url(DEFAULT_HOST)
WS_CHANNEL_INCIDENTS = "IncidentNotificationsChannel"
WS_RECONNECT_INITIAL_DELAY = 5
WS_RECONNECT_MAX_DELAY = 300
WS_HEARTBEAT_INTERVAL = 30.0
WS_RECEIVE_TIMEOUT = 90.0
WS_REPAIR_FAILURE_THRESHOLD = 3
API_REPAIR_FAILURE_THRESHOLD = 3
MAX_SEEN_INCIDENT_IDS = 500

CONF_USER_ID = "user_id"
CONF_MEMBERSHIP_ID = "membership_id"
CONF_GROUP_ID = "group_id"
CONF_STATION_NAME = "station_name"

SERVICE_SET_AVAILABILITY = "set_availability"
ATTR_AVAILABLE = "available"
ATTR_START_TIME = "start_time"
ATTR_END_TIME = "end_time"
ATTR_DURATION = "duration"
ATTR_COMMENTS = "comments"
ATTR_AVAILABILITY_CODE_ID = "availability_code_id"
ATTR_IGNORE_SCHEDULE_WARNINGS = "ignore_schedule_warnings"
ATTR_CHANNEL = "channel"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"

SCHEDULE_CHANNELS = (
    "desktop",
    "app",
    "phone",
    "sms",
    "pager",
    "geofencing",
    "heartbeat",
)
DEFAULT_SCHEDULE_CHANNEL = "app"

SERVICE_RESPOND_TO_INCIDENT = "respond_to_incident"
ATTR_STATUS = "status"
ATTR_INCIDENT_ID = "incident_id"
RESPONSE_STATUS_ACKNOWLEDGED = "acknowledged"
RESPONSE_STATUS_REJECTED = "rejected"
INCIDENT_RESPONSE_STATUSES = (
    RESPONSE_STATUS_ACKNOWLEDGED,
    RESPONSE_STATUS_REJECTED,
)
INCIDENT_RESPONSE_CHANNELS = (
    "unknown",
    "phone_call",
    "smartphone_app",
    "pager",
    "home_automation",
    "other",
)
DEFAULT_INCIDENT_RESPONSE_CHANNEL = "home_automation"

CONF_ALERT_FILTER = "alert_filter"
ALERT_FILTER_ALL = "all_station_alerts"
ALERT_FILTER_ALERTED_ONLY = "alerted_only"
DEFAULT_ALERT_FILTER = ALERT_FILTER_ALL
ALERT_FILTER_OPTIONS = (
    ALERT_FILTER_ALL,
    ALERT_FILTER_ALERTED_ONLY,
)
ALERTED_RESPONSE_STATUSES = frozenset(
    {"pending", "acknowledged", "rejected", "expired"}
)

CONF_TASK_IDS = "task_ids"
TRIGGER_TYPE_INCIDENT_ALERT = "incident_alert"

SERVICE_PLAY_INCIDENT_TTS = "play_incident_tts"
ATTR_ANNOUNCE = "announce"
MEDIA_ITEM_TTS = "tts"
MEDIA_ITEM_ALERT_TONE = "alert_tone"

SERVICE_GET_INCIDENT_STATS = "get_incident_stats"
ATTR_PRESET = "preset"
INCIDENT_STATS_PRESET_WEEK = "past_week"
INCIDENT_STATS_PRESET_MONTH = "past_month"
INCIDENT_STATS_PRESET_YEAR = "current_year"
INCIDENT_STATS_PRESET_365_DAYS = "past_365_days"
INCIDENT_STATS_PRESETS = (
    INCIDENT_STATS_PRESET_WEEK,
    INCIDENT_STATS_PRESET_MONTH,
    INCIDENT_STATS_PRESET_YEAR,
    INCIDENT_STATS_PRESET_365_DAYS,
)
DEFAULT_INCIDENT_STATS_PRESET = INCIDENT_STATS_PRESET_YEAR
INCIDENT_STATS_CACHE_TTL_SECONDS = 300
INCIDENT_STATS_PER_PAGE = 50
INCIDENT_STATS_MAX_PAGES = 50
INCIDENT_STATS_REQUEST_TIMEOUT = 30.0
