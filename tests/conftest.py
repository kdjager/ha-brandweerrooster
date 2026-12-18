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
        "title": "PRIO 1 Brand gebouw",
        "created_at": "2026-06-15T10:15:00+02:00",
    },
]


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
