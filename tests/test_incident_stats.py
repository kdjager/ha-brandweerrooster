# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for incidents-per-task statistics helper, coordinator, and HA service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClientCommunicationError,
)
from custom_components.brandweerrooster.const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_END_TIME,
    ATTR_PRESET,
    ATTR_START_TIME,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    INCIDENT_STATS_MAX_PAGES,
    INCIDENT_STATS_PER_PAGE,
    INCIDENT_STATS_PRESET_365_DAYS,
    INCIDENT_STATS_PRESET_MONTH,
    INCIDENT_STATS_PRESET_WEEK,
    INCIDENT_STATS_PRESET_YEAR,
    INCIDENT_STATS_REQUEST_TIMEOUT,
    SERVICE_GET_INCIDENT_STATS,
)
from custom_components.brandweerrooster.data import BrandweerroosterTask
from custom_components.brandweerrooster.incident_stats import (
    aggregate_incidents_by_task,
    page_is_older_than,
    resolve_stats_date_range,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FROZEN_NOW = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)

SAMPLE_TASKS: dict[int, BrandweerroosterTask] = {
    101: BrandweerroosterTask(task_id=101, name="TS 4531", order=1),
    102: BrandweerroosterTask(task_id=102, name="AL 4551", order=2),
    103: BrandweerroosterTask(task_id=103, name="HV 4571", order=3),
}


def _create_mock_entry() -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Kazerne Centrum",
        unique_id="42_10",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Kazerne Centrum",
        },
    )


def _incident(
    incident_id: int,
    created_at: str,
    *,
    task_ids: list[int] | None = None,
    groups: list[int] | None = None,
    incident_type: str = "incident_alert",
) -> dict[str, Any]:
    """Build a minimal raw incident dict for stats tests."""
    return {
        "id": incident_id,
        "type": incident_type,
        "created_at": created_at,
        "groups": [10] if groups is None else groups,
        "task_ids": [] if task_ids is None else task_ids,
    }


def test_resolve_stats_date_range_presets_and_custom() -> None:
    """Date range resolver handles all presets, custom bounds, and validation."""
    start, end, preset = resolve_stats_date_range(
        FROZEN_NOW, preset=INCIDENT_STATS_PRESET_WEEK
    )
    assert preset == INCIDENT_STATS_PRESET_WEEK
    assert end - start == timedelta(days=7)

    start, end, preset = resolve_stats_date_range(
        FROZEN_NOW, preset=INCIDENT_STATS_PRESET_MONTH
    )
    assert preset == INCIDENT_STATS_PRESET_MONTH
    assert end - start == timedelta(days=30)

    start, end, preset = resolve_stats_date_range(
        FROZEN_NOW, preset=INCIDENT_STATS_PRESET_365_DAYS
    )
    assert preset == INCIDENT_STATS_PRESET_365_DAYS
    assert end - start == timedelta(days=365)

    start, end, preset = resolve_stats_date_range(
        FROZEN_NOW, preset=INCIDENT_STATS_PRESET_YEAR
    )
    assert preset == INCIDENT_STATS_PRESET_YEAR
    assert (start.month, start.day, start.hour, start.minute) == (1, 1, 0, 0)

    custom_start = datetime(2026, 5, 1, 0, 0, tzinfo=UTC)
    custom_end = datetime(2026, 5, 31, 23, 59, tzinfo=UTC)
    start, end, preset = resolve_stats_date_range(
        FROZEN_NOW, start_time=custom_start, end_time=custom_end
    )
    assert preset == "custom"
    assert start == custom_start
    assert end == custom_end

    with pytest.raises(ServiceValidationError):
        resolve_stats_date_range(
            FROZEN_NOW,
            start_time=custom_end,
            end_time=custom_start,
        )

    with pytest.raises(ServiceValidationError):
        resolve_stats_date_range(FROZEN_NOW, preset="invalid_preset")


def test_aggregate_incidents_by_task_filters_dedups_and_sorts() -> None:
    """Aggregator filters type/group/range, dedups IDs/tasks, and preserves 0 tasks."""
    start = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    end = datetime(2026, 6, 30, 23, 59, tzinfo=UTC)
    raw = [
        _incident(1, "2026-06-10T10:00:00+00:00", task_ids=[101, 102, 101]),
        # Duplicate incident ID ignored
        _incident(1, "2026-06-10T10:00:00+00:00", task_ids=[101]),
        _incident(2, "2026-06-11T10:00:00+00:00", task_ids=[101]),
        # Unassigned task incident
        _incident(3, "2026-06-12T10:00:00+00:00", task_ids=[]),
        # Historical unknown task ID
        _incident(4, "2026-06-13T10:00:00+00:00", task_ids=[999]),
        # Non-alert ignored
        _incident(
            5,
            "2026-06-14T10:00:00+00:00",
            task_ids=[103],
            incident_type="note",
        ),
        # Other station ignored
        _incident(6, "2026-06-14T10:00:00+00:00", task_ids=[103], groups=[999]),
        # Out of range ignored
        _incident(7, "2026-05-30T10:00:00+00:00", task_ids=[103]),
    ]

    result = aggregate_incidents_by_task(
        raw,
        start_time=start,
        end_time=end,
        station_group_ids={10},
        tasks=SAMPLE_TASKS,
    )
    assert result["total_incidents"] == 4
    assert result["unassigned_incidents"] == 1
    assert result["truncated"] is False
    assert [
        (t["task_id"], t["name"], t["count"], t["percentage"]) for t in result["tasks"]
    ] == [
        (101, "TS 4531", 2, 50.0),
        (102, "AL 4551", 1, 25.0),
        (999, "Task 999", 1, 25.0),
        (103, "HV 4571", 0, 0.0),
    ]

    assert page_is_older_than(
        [_incident(8, "2026-05-15T10:00:00+00:00")],
        start,
    )
    assert not page_is_older_than(
        [_incident(9, "2026-06-05T10:00:00+00:00")],
        start,
    )


async def test_coordinator_pagination_caching_and_service_response(
    hass: HomeAssistant,
) -> None:
    """Coordinator paginates, caches, invalidates on WS, and serves HA response."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    page_1 = [
        _incident(i, "2026-06-14T10:00:00+00:00", task_ids=[101])
        for i in range(1, INCIDENT_STATS_PER_PAGE + 1)
    ]
    page_2 = [
        _incident(i, "2026-05-20T10:00:00+00:00", task_ids=[102])
        for i in range(INCIDENT_STATS_PER_PAGE + 1, INCIDENT_STATS_PER_PAGE + 6)
    ]
    seen_timeouts: list[float | None] = []

    async def _fake_get_incidents(
        page: int = 1,
        per_page: int = 10,
        *,
        request_timeout: float | None = None,
    ) -> list[dict[str, Any]]:
        if per_page == 10:
            return [_incident(1, "2026-06-14T10:00:00+00:00", task_ids=[101])]
        seen_timeouts.append(request_timeout)
        if page == 1:
            return page_1
        if page == 2:
            return page_2
        return []

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.now",
            return_value=FROZEN_NOW,
        ),
    ):
        client = mock_client_cls.return_value
        client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
        client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
        client.async_get_group = AsyncMock(return_value=SAMPLE_GROUPS[0])
        client.async_get_membership_schedule = AsyncMock(
            return_value={"intervals": SAMPLE_SCHEDULE}
        )
        client.async_get_incidents = AsyncMock(side_effect=_fake_get_incidents)
        client.async_get_tasks = AsyncMock(
            return_value=[
                {"id": 101, "name": "TS 4531", "order": 1},
                {"id": 102, "name": "AL 4551", "order": 2},
            ]
        )
        client.async_get_standby_duty_functions = AsyncMock(return_value=[])
        client.async_get_availability_codes = AsyncMock(return_value=[])
        client.async_get_skills = AsyncMock(return_value=[])
        client.async_get_announcements = AsyncMock(return_value=[])
        client.async_get_availability_requirements = AsyncMock(return_value=[])
        client.async_get_memberships = AsyncMock(return_value=[])
        client.async_get_users = AsyncMock(return_value=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        client.async_get_incidents.reset_mock()

        # Call HA service with preset
        resp = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_INCIDENT_STATS,
            {
                ATTR_CONFIG_ENTRY_ID: entry.entry_id,
                ATTR_PRESET: INCIDENT_STATS_PRESET_MONTH,
            },
            blocking=True,
            return_response=True,
        )
        assert resp is not None
        assert resp["preset"] == INCIDENT_STATS_PRESET_MONTH
        assert resp["total_incidents"] == INCIDENT_STATS_PER_PAGE + 5
        assert resp["tasks"][0]["name"] == "TS 4531"
        assert resp["tasks"][0]["count"] == INCIDENT_STATS_PER_PAGE
        assert resp["tasks"][1]["name"] == "AL 4551"
        assert resp["tasks"][1]["count"] == 5
        assert client.async_get_incidents.await_count == 2
        assert seen_timeouts == [
            INCIDENT_STATS_REQUEST_TIMEOUT,
            INCIDENT_STATS_REQUEST_TIMEOUT,
        ]

        # Repeated identical call hits cache
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_INCIDENT_STATS,
            {
                ATTR_CONFIG_ENTRY_ID: entry.entry_id,
                ATTR_PRESET: INCIDENT_STATS_PRESET_MONTH,
            },
            blocking=True,
            return_response=True,
        )
        assert client.async_get_incidents.await_count == 2

        # Custom YYYY-MM-DD range
        custom_resp = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_INCIDENT_STATS,
            {
                ATTR_CONFIG_ENTRY_ID: entry.entry_id,
                ATTR_START_TIME: "2026-06-01",
                ATTR_END_TIME: "2026-06-15",
            },
            blocking=True,
            return_response=True,
        )
        assert custom_resp is not None
        assert custom_resp["preset"] == "custom"
        assert custom_resp["total_incidents"] == INCIDENT_STATS_PER_PAGE

        # Incoming WS incident invalidates cache
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            _incident(999, "2026-06-15T11:00:00+00:00", task_ids=[101])
        )
        assert len(entry.runtime_data.coordinator._incident_stats_cache) == 0


async def test_coordinator_marks_truncated_when_max_pages_reached(
    hass: HomeAssistant,
) -> None:
    """Stats response sets truncated=True when INCIDENT_STATS_MAX_PAGES is exhausted."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    async def _always_full_page(
        page: int = 1,
        per_page: int = 10,
        *,
        request_timeout: float | None = None,  # noqa: ARG001
    ) -> list[dict[str, Any]]:
        if per_page == 10:
            return []
        base = page * INCIDENT_STATS_PER_PAGE
        return [
            _incident(base + i, "2026-06-14T10:00:00+00:00", task_ids=[101])
            for i in range(INCIDENT_STATS_PER_PAGE)
        ]

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.now",
            return_value=FROZEN_NOW,
        ),
    ):
        client = mock_client_cls.return_value
        client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
        client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
        client.async_get_group = AsyncMock(return_value=SAMPLE_GROUPS[0])
        client.async_get_membership_schedule = AsyncMock(
            return_value={"intervals": SAMPLE_SCHEDULE}
        )
        client.async_get_incidents = AsyncMock(side_effect=_always_full_page)
        client.async_get_tasks = AsyncMock(return_value=[])
        client.async_get_standby_duty_functions = AsyncMock(return_value=[])
        client.async_get_availability_codes = AsyncMock(return_value=[])
        client.async_get_skills = AsyncMock(return_value=[])
        client.async_get_announcements = AsyncMock(return_value=[])
        client.async_get_availability_requirements = AsyncMock(return_value=[])
        client.async_get_memberships = AsyncMock(return_value=[])
        client.async_get_users = AsyncMock(return_value=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        client.async_get_incidents.reset_mock()
        result = await entry.runtime_data.coordinator.async_get_incident_stats(
            preset=INCIDENT_STATS_PRESET_YEAR
        )
        assert result["truncated"] is True
        assert client.async_get_incidents.await_count == INCIDENT_STATS_MAX_PAGES


async def test_coordinator_retries_and_returns_partial_on_timeout(
    hass: HomeAssistant,
) -> None:
    """Stats pagination retries once and returns partial data if a later page fails."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    page_1 = [
        _incident(i, "2026-06-14T10:00:00+00:00", task_ids=[101])
        for i in range(1, INCIDENT_STATS_PER_PAGE + 1)
    ]
    page_2_calls = 0
    fail_both = False

    async def _flaky_incidents(
        page: int = 1,
        per_page: int = 10,
        *,
        request_timeout: float | None = None,  # noqa: ARG001
    ) -> list[dict[str, Any]]:
        nonlocal page_2_calls
        if per_page == 10:
            return []
        if page == 1:
            return page_1
        page_2_calls += 1
        if fail_both or page_2_calls == 1:
            msg = "Timeout error fetching /incidents"
            raise BrandweerroosterApiClientCommunicationError(msg)
        return [_incident(999, "2026-06-13T10:00:00+00:00", task_ids=[102])]

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.now",
            return_value=FROZEN_NOW,
        ),
        patch(
            "custom_components.brandweerrooster.coordinator.asyncio.sleep",
            new=AsyncMock(),
        ),
    ):
        client = mock_client_cls.return_value
        client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
        client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
        client.async_get_group = AsyncMock(return_value=SAMPLE_GROUPS[0])
        client.async_get_membership_schedule = AsyncMock(
            return_value={"intervals": SAMPLE_SCHEDULE}
        )
        client.async_get_incidents = AsyncMock(side_effect=_flaky_incidents)
        client.async_get_tasks = AsyncMock(return_value=[])
        client.async_get_standby_duty_functions = AsyncMock(return_value=[])
        client.async_get_availability_codes = AsyncMock(return_value=[])
        client.async_get_skills = AsyncMock(return_value=[])
        client.async_get_announcements = AsyncMock(return_value=[])
        client.async_get_availability_requirements = AsyncMock(return_value=[])
        client.async_get_memberships = AsyncMock(return_value=[])
        client.async_get_users = AsyncMock(return_value=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        # First call: page 2 times out once, retry succeeds.
        res = await entry.runtime_data.coordinator.async_get_incident_stats(
            preset=INCIDENT_STATS_PRESET_YEAR
        )
        assert res["truncated"] is False
        assert res["total_incidents"] == INCIDENT_STATS_PER_PAGE + 1
        assert page_2_calls == 2

        # Second call: page 2 fails twice -> partial page 1 data returned.
        entry.runtime_data.coordinator._incident_stats_cache.clear()
        fail_both = True
        partial = await entry.runtime_data.coordinator.async_get_incident_stats(
            preset=INCIDENT_STATS_PRESET_YEAR
        )
        assert partial["truncated"] is True
        assert partial["total_incidents"] == INCIDENT_STATS_PER_PAGE


def test_incident_stats_helper_edge_cases() -> None:
    """Incident stats helpers handle naive datetimes, invalid ints, and non-dicts."""
    from custom_components.brandweerrooster.incident_stats import (  # noqa: PLC0415
        _parse_int_list,
        _parse_iso_datetime,
        _parse_optional_int,
    )

    assert _parse_optional_int(True) is None  # noqa: FBT003
    assert _parse_optional_int("abc") is None
    assert _parse_int_list("not-a-list") == []
    assert _parse_iso_datetime("   ") is None
    assert _parse_iso_datetime("bad-timestamp") is None
    assert _parse_iso_datetime("2026-06-15T10:00:00") == datetime(
        2026, 6, 15, 10, 0, tzinfo=UTC
    )

    start, end, preset = resolve_stats_date_range(
        datetime(2026, 6, 15, 12, 0),  # noqa: DTZ001
        preset=INCIDENT_STATS_PRESET_WEEK,
    )
    assert preset == INCIDENT_STATS_PRESET_WEEK
    assert start.tzinfo is not None
    assert end.tzinfo is not None

    assert (
        page_is_older_than(
            ["not-a-dict", {"id": 1}],  # type: ignore[list-item]
            datetime(2026, 6, 15, tzinfo=UTC),
        )
        is False
    )
    result = aggregate_incidents_by_task(
        ["not-a-dict"],  # type: ignore[list-item]
        start_time=datetime(2026, 6, 1, tzinfo=UTC),
        end_time=datetime(2026, 6, 30, tzinfo=UTC),
        station_group_ids=[10],
        tasks={},
    )
    assert result["total_incidents"] == 0
