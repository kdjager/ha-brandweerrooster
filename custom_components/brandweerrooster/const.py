# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Constants for Brandweerrooster."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "brandweerrooster"
ATTRIBUTION = "Data provided by Brandweerrooster"

DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)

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
