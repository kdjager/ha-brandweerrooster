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

CONF_USER_ID = "user_id"
CONF_MEMBERSHIP_ID = "membership_id"
CONF_GROUP_ID = "group_id"
CONF_STATION_NAME = "station_name"
