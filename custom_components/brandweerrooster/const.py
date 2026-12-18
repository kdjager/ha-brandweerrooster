# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Constants for Brandweerrooster."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "brandweerrooster"
ATTRIBUTION = "Data provided by Brandweerrooster"

DEFAULT_SCAN_INTERVAL_MINUTES = 5
MIN_SCAN_INTERVAL_MINUTES = 1
MAX_SCAN_INTERVAL_MINUTES = 60
DEFAULT_SCAN_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES)
DEFAULT_SCHEDULE_LOOKAHEAD_DAYS = 14
CALENDAR_RANGE_CACHE_TTL_SECONDS = 60

AVAILABILITY_AVAILABLE = "available"
AVAILABILITY_UNAVAILABLE = "unavailable"

EVENT_INCIDENT = f"{DOMAIN}_incident"
INCIDENT_TYPE_ALERT = "incident_alert"
ACTIVE_ALERT_FALLBACK_WINDOW = timedelta(minutes=10)
INACTIVE_INCIDENT_STATES = frozenset({"finished", "failed"})

WS_BASE_URL = "wss://www.brandweerrooster.nl/cable"
WS_CHANNEL_INCIDENTS = "IncidentNotificationsChannel"
WS_RECONNECT_INITIAL_DELAY = 5
WS_RECONNECT_MAX_DELAY = 300
WS_HEARTBEAT_INTERVAL = 30.0
WS_RECEIVE_TIMEOUT = 90.0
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
