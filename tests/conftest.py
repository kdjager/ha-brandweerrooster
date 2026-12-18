# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Shared test fixtures for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, patch

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator

SINGLE_STATION_USER: dict[str, Any] = {
    "id": 42,
    "email": "firefighter@brandweer.nl",
    "memberships": [
        {
            "id": 1001,
            "group_id": 10,
            "status": "active",
            "active_from": "2024-01-01T00:00:00+00:00",
            "active_until": None,
        },
    ],
}

MULTI_STATION_USER: dict[str, Any] = {
    "id": 42,
    "email": "firefighter@brandweer.nl",
    "memberships": [
        {
            "id": 1001,
            "group_id": 10,
            "status": "active",
            "active_from": "2024-01-01T00:00:00+00:00",
            "active_until": None,
        },
        {
            "id": 1002,
            "group_id": 21,
            "status": "active",
            "active_from": "2024-06-01T00:00:00+00:00",
            "active_until": None,
        },
    ],
}

SAMPLE_GROUPS: list[dict[str, Any]] = [
    {
        "id": 10,
        "name": "Kazerne Centrum",
        "short_code": "0123",
        "type": "station",
        "parent_group_id": None,
    },
    {
        "id": 20,
        "name": "Kazerne Noord",
        "short_code": "0456",
        "type": "station",
        "parent_group_id": None,
    },
    {
        "id": 21,
        "name": "Ploeg A",
        "short_code": None,
        "type": "team",
        "parent_group_id": 20,
    },
]

SAMPLE_SCHEDULE: list[dict[str, Any]] = [
    {
        "id": 501,
        "start_time": "2026-06-15T08:00:00+02:00",
        "end_time": "2026-06-15T18:00:00+02:00",
        "available": True,
        "type": "standby_duty",
        "standby_duty": True,
        "assigned_function_ids": [1, 3],
    },
    {
        "id": 502,
        "start_time": "2026-06-15T18:00:00+02:00",
        "end_time": "2026-06-15T23:00:00+02:00",
        "available": False,
        "type": "unavailable",
        "standby_duty": False,
    },
]

SAMPLE_INCIDENTS: list[dict[str, Any]] = [
    {
        "id": 9001,
        "type": "incident_alert",
        "body": "P 1 BMD-01 Brand bijgebouw Kerkstraat 12 Weesp",
        "description": "Brand bijgebouw",
        "state": "alerted",
        "prio": "prio1",
        "created_at": "2026-06-15T10:15:00+02:00",
        "start_time": "2026-06-15T10:15:00+02:00",
        "location": "52.3075, 5.0412",
        "groups": [10],
        "radio_channels": ["1201"],
        "message_to_speech_url": "https://www.brandweerrooster.nl/tts/9001.mp3",
        "alert_tone_url": "https://www.brandweerrooster.nl/tones/prio1.mp3",
        "can_respond_until": "2026-06-15T10:25:00+02:00",
        "external_id": "EXT-9001",
        "backup_alert": False,
        "address": {
            "formatted_address": "Kerkstraat 12, 1381 AB Weesp",
            "street_name": "Kerkstraat",
            "house_number": "12",
            "postcode": "1381 AB",
            "city": "Weesp",
            "latitude": 52.3075,
            "longitude": 5.0412,
        },
        "incident_responses": [],
    },
]

SAMPLE_NEW_WS_INCIDENT: dict[str, Any] = {
    "id": 9002,
    "type": "incident_alert",
    "body": "P 1 BMD-02 OMS brandmelding Dorpsstraat 5 Weesp",
    "description": "OMS brandmelding",
    "state": "alerting",
    "prio": "prio1",
    "created_at": "2026-06-15T12:05:00+02:00",
    "start_time": "2026-06-15T12:05:00+02:00",
    "location": "52.3081, 5.0444",
    "groups": [10],
    "radio_channels": ["1202"],
    "message_to_speech_url": "https://www.brandweerrooster.nl/tts/9002.mp3",
    "alert_tone_url": "https://www.brandweerrooster.nl/tones/prio1.mp3",
    "can_respond_until": "2026-06-15T12:15:00+02:00",
    "external_id": "EXT-9002",
    "backup_alert": True,
    "address": {
        "formatted_address": "Dorpsstraat 5, 1381 AC Weesp",
        "street_name": "Dorpsstraat",
        "house_number": "5",
        "postcode": "1381 AC",
        "city": "Weesp",
        "latitude": 52.3081,
        "longitude": 5.0444,
    },
    "incident_responses": [],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    enable_custom_integrations: None,
) -> None:
    """Enable loading custom integrations in all tests."""


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Mock async_setup_entry so config flow tests don't perform real setup."""
    with patch(
        "custom_components.brandweerrooster.async_setup_entry",
        return_value=True,
    ) as mock_setup:
        yield mock_setup


@pytest.fixture
def mock_api_client() -> Generator[AsyncMock]:
    """Mock BrandweerroosterApiClient used during config flow."""
    with patch(
        "custom_components.brandweerrooster.config_flow.BrandweerroosterApiClient",
        autospec=True,
    ) as mock_client_cls:
        client = mock_client_cls.return_value
        client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
        client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
        yield client
