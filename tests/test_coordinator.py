# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster DataUpdateCoordinator."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientError,
    BrandweerroosterApiClientRateLimitError,
)
from custom_components.brandweerrooster.const import (
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
)
from custom_components.brandweerrooster.coordinator import (
    BrandweerroosterDataUpdateCoordinator,
    _extract_list,
    resolve_availability,
)
from custom_components.brandweerrooster.data import BrandweerroosterCoordinatorData

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def _create_mock_entry() -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="0123 — Kazerne Centrum",
        unique_id="42_10",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "0123 — Kazerne Centrum",
        },
    )


def _create_mock_client() -> MagicMock:
    """Create a mocked API client returning valid payloads."""
    client = MagicMock()
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    return client


# ---------------------------------------------------------------------------
# Pure helper tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "key", "nested_key", "expected"),
    [
        ([{"id": 1}, "bad"], "intervals", None, [{"id": 1}]),
        ({"intervals": [{"id": 2}]}, "intervals", None, [{"id": 2}]),
        (
            {"combined_schedule": {"intervals": [{"id": 3}]}},
            "intervals",
            "combined_schedule",
            [{"id": 3}],
        ),
        ({"other": []}, "intervals", "combined_schedule", []),
        ("invalid", "intervals", None, []),
    ],
)
def test_extract_list_handles_shapes(
    raw: Any,
    key: str,
    nested_key: str | None,
    expected: list[dict[str, Any]],
) -> None:
    """List extraction handles list, wrapped dict, nested dict, and invalid payloads."""
    assert _extract_list(raw, key, nested_key=nested_key) == expected


def test_resolve_availability_active_available_interval() -> None:
    """Active interval with available=True resolves full availability snapshot."""
    now = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)  # 12:00 +02:00
    availability = resolve_availability(SAMPLE_SCHEDULE, now)

    assert availability.state == AVAILABILITY_AVAILABLE
    assert availability.start_time == "2026-06-15T08:00:00+02:00"
    assert availability.end_time == "2026-06-15T18:00:00+02:00"
    assert availability.schedule_type == "standby_duty"
    assert availability.standby_duty is True
    assert availability.assigned_function_ids == [1, 3]
    assert availability.next_change == "2026-06-15T18:00:00+02:00"


def test_resolve_availability_active_unavailable_interval() -> None:
    """Active interval with available=False resolves unavailable."""
    now = datetime(2026, 6, 15, 17, 0, 0, tzinfo=UTC)  # 19:00 +02:00
    availability = resolve_availability(SAMPLE_SCHEDULE, now)

    assert availability.state == AVAILABILITY_UNAVAILABLE
    assert availability.schedule_type == "unavailable"
    assert availability.standby_duty is False
    assert availability.next_change == "2026-06-15T23:00:00+02:00"


def test_resolve_availability_falls_back_to_type_or_status() -> None:
    """Intervals without explicit boolean available use type/status keywords."""
    now = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)

    duty = resolve_availability(
        [
            {
                "start_time": "2026-06-15T09:00:00+00:00",
                "end_time": "2026-06-15T12:00:00+00:00",
                "type": "standby_duty",
            },
        ],
        now,
    )
    assert duty.state == AVAILABILITY_AVAILABLE

    absent = resolve_availability(
        [
            {
                "start_time": "2026-06-15T09:00:00+00:00",
                "end_time": "2026-06-15T12:00:00+00:00",
                "status": "absent",
            },
        ],
        now,
    )
    assert absent.state == AVAILABILITY_UNAVAILABLE


def test_resolve_availability_gap_and_empty_schedule() -> None:
    """Gaps before future intervals report unavailable with next_change set."""
    before_shift = datetime(2026, 6, 15, 5, 0, 0, tzinfo=UTC)  # 07:00 +02:00
    gap = resolve_availability(SAMPLE_SCHEDULE, before_shift)

    assert gap.state == AVAILABILITY_UNAVAILABLE
    assert gap.interval is None
    assert gap.next_change == "2026-06-15T08:00:00+02:00"

    empty = resolve_availability([], before_shift)
    assert empty.state == AVAILABILITY_UNAVAILABLE
    assert empty.next_change is None


def test_resolve_availability_skips_malformed_intervals() -> None:
    """Malformed or inverted intervals are ignored without raising."""
    now = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)
    schedule = [
        {"start_time": "bad-date", "end_time": "2026-06-15T12:00:00+00:00"},
        {
            "start_time": "2026-06-15T12:00:00+00:00",
            "end_time": "2026-06-15T08:00:00+00:00",
            "available": True,
        },
        {
            "start_time": "2026-06-15T09:00:00+00:00",
            "end_time": "2026-06-15T11:00:00+00:00",
            "available": True,
        },
    ]
    availability = resolve_availability(schedule, now)
    assert availability.state == AVAILABILITY_AVAILABLE
    assert availability.next_change == "2026-06-15T11:00:00+00:00"


# ---------------------------------------------------------------------------
# Coordinator refresh tests
# ---------------------------------------------------------------------------


async def test_coordinator_refresh_fetches_all_endpoints(
    hass: HomeAssistant,
) -> None:
    """Coordinator polls all four endpoints and populates typed data."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    assert coordinator.update_interval == timedelta(minutes=5)

    frozen_now = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)
    with patch(
        "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
        return_value=frozen_now,
    ):
        data = await coordinator._async_update_data()

    assert isinstance(data, BrandweerroosterCoordinatorData)
    assert data.user == SINGLE_STATION_USER
    assert data.groups == SAMPLE_GROUPS
    assert data.station == SAMPLE_GROUPS[0]
    assert data.schedule == SAMPLE_SCHEDULE
    assert data.incidents == SAMPLE_INCIDENTS
    assert data.availability.state == AVAILABILITY_AVAILABLE

    client.async_get_current_user.assert_awaited_once_with()
    client.async_get_groups.assert_awaited_once_with()
    client.async_get_membership_schedule.assert_awaited_once_with(1001)
    client.async_get_incidents.assert_awaited_once_with()


async def test_coordinator_auth_error_raises_config_entry_auth_failed(
    hass: HomeAssistant,
) -> None:
    """Authentication error maps to ConfigEntryAuthFailed."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()
    client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientAuthenticationError("expired")
    )

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_coordinator_rate_limit_preserves_retry_after(
    hass: HomeAssistant,
) -> None:
    """Rate limit error maps to UpdateFailed with retry_after preserved."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()
    client.async_get_incidents.side_effect = BrandweerroosterApiClientRateLimitError(
        "rate limited",
        retry_after=45,
    )

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )

    with pytest.raises(UpdateFailed) as exc_info:
        await coordinator._async_update_data()

    assert exc_info.value.retry_after == 45


@pytest.mark.parametrize(
    "error",
    [
        BrandweerroosterApiClientCommunicationError("timeout"),
        BrandweerroosterApiClientError("unexpected"),
    ],
)
async def test_coordinator_api_errors_raise_update_failed(
    hass: HomeAssistant,
    error: Exception,
) -> None:
    """Communication and general API errors map to UpdateFailed."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()
    client.async_get_groups.side_effect = error

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
