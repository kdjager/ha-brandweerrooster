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
    EVENT_INCIDENT,
    MAX_SEEN_INCIDENT_IDS,
)
from custom_components.brandweerrooster.coordinator import (
    BrandweerroosterDataUpdateCoordinator,
    _extract_list,
    parse_incident,
    resolve_availability,
    resolve_latest_incident,
    resolve_station_group_ids,
)
from custom_components.brandweerrooster.data import BrandweerroosterCoordinatorData

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant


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
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    client.async_get_skills = AsyncMock(return_value=[])
    client.async_get_announcements = AsyncMock(return_value=[])
    client.async_get_availability_requirements = AsyncMock(return_value=[])
    client.async_get_memberships = AsyncMock(return_value=[])
    client.async_get_users = AsyncMock(return_value=[])
    client.async_get_group = AsyncMock(return_value={})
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


def test_parse_incident_and_resolve_latest_incident() -> None:
    """Incident parsing and latest alert filtering handle types and groups."""
    assert parse_incident({"body": "missing id"}) is None
    assert parse_incident({"id": True}) is None

    parsed = parse_incident(SAMPLE_INCIDENTS[0])
    assert parsed is not None
    assert parsed.incident_id == 9001
    assert parsed.incident_type == "incident_alert"
    assert parsed.city == "Weesp"
    assert parsed.latitude == 52.3075

    incidents = [
        {
            "id": 9003,
            "type": "incident_report",
            "created_at": "2026-06-15T13:00:00+02:00",
            "groups": [10],
        },
        {
            "id": 9004,
            "type": "incident_alert",
            "created_at": "2026-06-15T14:00:00+02:00",
            "groups": [20],
        },
        *SAMPLE_INCIDENTS,
        SAMPLE_NEW_WS_INCIDENT,
    ]
    latest = resolve_latest_incident(incidents, station_group_ids={10})
    assert latest is not None
    assert latest.incident_id == 9002

    crew_latest = resolve_latest_incident(incidents, station_group_ids={5586, 7460})
    assert crew_latest is None

    crew_incident = {**SAMPLE_NEW_WS_INCIDENT, "id": 9005, "groups": [7460]}
    matched_crew = resolve_latest_incident(
        [crew_incident], station_group_ids={5586, 7460}
    )
    assert matched_crew is not None
    assert matched_crew.incident_id == 9005


def test_resolve_station_group_ids_includes_crews_and_descendants() -> None:
    """Station group IDs include descendant_ids, ancestor_ids, and parent links."""
    groups = [
        {"id": 5586, "name": "Demo Kimi", "type": "station", "descendant_ids": [7460]},
        {
            "id": 7460,
            "name": "Ploeg 1",
            "type": "team",
            "parent_group_id": 5586,
            "ancestor_ids": [5586],
        },
        {
            "id": 7461,
            "name": "Subteam",
            "type": "team",
            "parent_group_id": 7460,
        },
        {
            "id": 9999,
            "name": "Other Station",
            "type": "station",
            "descendant_ids": [8888],
        },
    ]

    assert resolve_station_group_ids(groups, 5586) == frozenset({5586, 7460, 7461})
    assert resolve_station_group_ids(SAMPLE_GROUPS, 20) == frozenset({20, 21})
    assert resolve_station_group_ids(SAMPLE_GROUPS, 10) == frozenset({10})


# ---------------------------------------------------------------------------
# Coordinator refresh & WebSocket deduplication tests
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
    assert data.latest_incident is not None
    assert data.latest_incident.incident_id == 9001

    client.async_get_current_user.assert_awaited_once_with()
    client.async_get_groups.assert_awaited_once_with()
    client.async_get_membership_schedule.assert_awaited_once_with(1001)
    client.async_get_incidents.assert_awaited_once_with()
    client.async_get_tasks.assert_awaited_once_with(group_id=10)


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


async def test_coordinator_ws_incident_processes_once_and_ignores_updates(
    hass: HomeAssistant,
) -> None:
    """New WS incident fires one event and ignores subsequent updates for same ID."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    await coordinator.async_refresh()

    events: list[Event] = []
    hass.bus.async_listen(EVENT_INCIDENT, events.append)

    # First arrival of incident 9002 -> processed
    handled_first = await coordinator.async_handle_ws_incident(SAMPLE_NEW_WS_INCIDENT)
    await hass.async_block_till_done()

    assert handled_first is True
    assert len(events) == 1
    assert events[0].data["incident_id"] == 9002
    assert events[0].data["entry_id"] == entry.entry_id
    assert events[0].data["group_id"] == 10
    assert events[0].data["body"] == SAMPLE_NEW_WS_INCIDENT["body"]
    assert coordinator.data.latest_incident is not None
    assert coordinator.data.latest_incident.incident_id == 9002
    assert coordinator.data.incidents[0]["id"] == 9002

    # Second arrival for same incident (e.g. attendance confirmation) -> ignored
    attendance_update = {
        **SAMPLE_NEW_WS_INCIDENT,
        "state": "alerted",
        "incident_responses": [{"id": 1, "status": "acknowledged"}],
    }
    handled_second = await coordinator.async_handle_ws_incident(attendance_update)
    await hass.async_block_till_done()

    assert handled_second is False
    assert len(events) == 1
    assert coordinator.data.latest_incident.state == "alerting"


async def test_coordinator_ws_incident_filters_preseeded_non_alerts_and_groups(
    hass: HomeAssistant,
) -> None:
    """Pre-seeded IDs, non-alert types, and other stations' alerts are ignored."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client()

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    await coordinator.async_refresh()

    events: list[Event] = []
    hass.bus.async_listen(EVENT_INCIDENT, events.append)

    # Pre-seeded from initial REST poll
    assert await coordinator.async_handle_ws_incident(SAMPLE_INCIDENTS[0]) is False

    # Non-alert types
    assert (
        await coordinator.async_handle_ws_incident(
            {**SAMPLE_NEW_WS_INCIDENT, "id": 9010, "type": "incident_report"}
        )
        is False
    )
    assert (
        await coordinator.async_handle_ws_incident(
            {**SAMPLE_NEW_WS_INCIDENT, "id": 9011, "type": "activity_report"}
        )
        is False
    )

    # Different station group_id
    assert (
        await coordinator.async_handle_ws_incident(
            {**SAMPLE_NEW_WS_INCIDENT, "id": 9012, "groups": [99]}
        )
        is False
    )

    await hass.async_block_till_done()
    assert events == []


def test_coordinator_seen_incident_cache_evicts_oldest(
    hass: HomeAssistant,
) -> None:
    """Seen incident ID cache stays bounded at MAX_SEEN_INCIDENT_IDS."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=_create_mock_client(),
    )

    for idx in range(MAX_SEEN_INCIDENT_IDS + 5):
        assert coordinator._mark_incident_seen(idx) is True

    assert len(coordinator._seen_incident_ids) == MAX_SEEN_INCIDENT_IDS
    assert 0 not in coordinator._seen_incident_ids
    assert 4 not in coordinator._seen_incident_ids
    assert 5 in coordinator._seen_incident_ids


async def test_coordinator_ws_incident_matches_responding_crew_group(
    hass: HomeAssistant,
) -> None:
    """WS incident carrying child crew group ID (7460) matches station 5586."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="DEMO-KIMI — Demo Kimi",
        unique_id="42_5586",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 5586,
            CONF_STATION_NAME: "DEMO-KIMI — Demo Kimi",
        },
    )
    entry.add_to_hass(hass)

    client = _create_mock_client()
    client.async_get_groups.return_value = [
        {
            "id": 5586,
            "name": "Demo Kimi",
            "type": "station",
            "parent_group_id": None,
            "descendant_ids": [7460],
            "ancestor_ids": [],
        },
        {
            "id": 7460,
            "name": "Ploeg A",
            "type": "team",
            "parent_group_id": 5586,
            "descendant_ids": [],
            "ancestor_ids": [5586],
        },
    ]
    client.async_get_incidents.return_value = []

    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    await coordinator.async_refresh()

    assert coordinator.data.station_group_ids == frozenset({5586, 7460})

    events: list[Event] = []
    hass.bus.async_listen(EVENT_INCIDENT, events.append)

    crew_incident = {**SAMPLE_NEW_WS_INCIDENT, "id": 3207557, "groups": [7460]}
    assert await coordinator.async_handle_ws_incident(crew_incident) is True
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["incident_id"] == 3207557
    assert events[0].data["group_id"] == 5586
    assert events[0].data["groups"] == [7460]
    assert coordinator.data.latest_incident is not None
    assert coordinator.data.latest_incident.incident_id == 3207557

    # Subsequent update for same incident ID is ignored
    assert (
        await coordinator.async_handle_ws_incident(
            {**crew_incident, "state": "alerted"}
        )
        is False
    )
    await hass.async_block_till_done()
    assert len(events) == 1


def test_coordinator_pure_helper_edge_cases() -> None:
    """Coordinator parsing helpers handle invalid/missing inputs cleanly."""
    from custom_components.brandweerrooster.coordinator import (  # noqa: PLC0415
        _find_station,
        _parse_int_list,
        _parse_iso_datetime,
        _parse_optional_int,
        parse_availability_codes,
        parse_duty_functions,
        parse_tasks,
    )

    assert _parse_iso_datetime("2026-06-15T10:00:00") == datetime(
        2026, 6, 15, 10, 0, tzinfo=UTC
    )
    assert _find_station([{"id": "bad"}], 10) is None
    assert _parse_optional_int("bad") is None
    assert _parse_int_list([True, "bad", 7]) == [7]
    assert parse_tasks(["skip", {"id": None}]) == {}
    assert parse_duty_functions(["skip", {"id": None}]) == {}
    assert parse_availability_codes(["skip", {"id": None}]) == {}
    assert parse_incident({"id": "bad"}) is None


async def test_coordinator_method_error_and_fallback_paths(
    hass: HomeAssistant,
) -> None:
    """Coordinator methods surface HA/validation errors and soft-fail lookups."""
    from homeassistant.exceptions import (  # noqa: PLC0415
        HomeAssistantError,
        ServiceValidationError,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Weesp",
        unique_id="42_10",
        data={
            CONF_USERNAME: "ff@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Weesp",
        },
    )
    entry.add_to_hass(hass)
    client = _create_mock_client()
    client.async_get_incidents.return_value = []
    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    await coordinator.async_refresh()

    with pytest.raises(HomeAssistantError) as err_action:
        coordinator._raise_action_error(
            BrandweerroosterApiClientCommunicationError("boom"),
            "availability_update_failed",
        )
    assert err_action.value.translation_domain == DOMAIN
    assert err_action.value.translation_key == "availability_update_failed"
    assert err_action.value.translation_placeholders == {"error": "boom"}

    with pytest.raises(ServiceValidationError) as err_resp:
        await coordinator.async_respond_to_incident(status="acknowledged")
    assert err_resp.value.translation_domain == DOMAIN
    assert err_resp.value.translation_key == "no_active_incident"

    with pytest.raises(ServiceValidationError) as err_tts_missing:
        await coordinator.async_get_incident_tts_url()
    assert err_tts_missing.value.translation_domain == DOMAIN
    assert err_tts_missing.value.translation_key == "no_tts_url_latest_incident"

    client.async_get_membership_schedule.side_effect = (
        BrandweerroosterApiClientCommunicationError("schedule down")
    )
    with pytest.raises(HomeAssistantError) as err_sched:
        await coordinator.async_get_schedule_for_range(
            datetime(2026, 7, 2, tzinfo=UTC),
            datetime(2026, 7, 1, tzinfo=UTC),
        )
    assert err_sched.value.translation_domain == DOMAIN
    assert err_sched.value.translation_key == "schedule_fetch_failed"

    client.async_get_incident.side_effect = BrandweerroosterApiClientCommunicationError(
        "tts down"
    )
    with pytest.raises(HomeAssistantError) as err_tts:
        await coordinator.async_get_incident_tts_url(incident_id=9999)
    assert err_tts.value.translation_domain == DOMAIN
    assert err_tts.value.translation_key == "incident_tts_fetch_failed"

    client.async_get_memberships.side_effect = (
        BrandweerroosterApiClientCommunicationError("memberships down")
    )
    assert (
        await coordinator._async_fetch_paginated_list(
            lambda page, per_page: client.async_get_memberships(
                group_id=10, page=page, per_page=per_page
            ),
            "memberships",
            "memberships",
            10,
        )
        == []
    )
    client.async_get_availability_requirement_schedule = AsyncMock(
        side_effect=BrandweerroosterApiClientCommunicationError("req down")
    )
    assert await coordinator._async_fetch_requirement_schedule(501) is None
