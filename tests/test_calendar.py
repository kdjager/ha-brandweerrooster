# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for the Brandweerrooster calendar platform."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta, timezone
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlparse

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, STATE_OFF, STATE_ON
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.calendar import (
    build_availability_events,
    build_duty_events,
    is_availability_calendar_interval,
    is_duty_interval,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DEFAULT_SCHEDULE_LOOKAHEAD_DAYS,
    DOMAIN,
)
from custom_components.brandweerrooster.coordinator import (
    parse_availability_codes,
    parse_duty_functions,
)
from custom_components.brandweerrooster.data import (
    BrandweerroosterAvailability,
    BrandweerroosterCoordinatorData,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

SAMPLE_DUTY_FUNCTIONS: list[dict[str, Any]] = [
    {
        "id": 3,
        "name": "Bevelvoerder",
        "short_code": "BV",
        "active": True,
        "display_order": 1,
    },
    {
        "id": 1,
        "name": "Chauffeur",
        "short_code": "CH",
        "active": True,
        "display_order": 2,
    },
]

SAMPLE_AVAILABILITY_CODES: list[dict[str, Any]] = [
    {
        "id": 77,
        "name": "Kazernewacht",
        "short_code": "KW",
        "description": "Geroosterde kazernewacht",
        "html_color": "#e53935",
        "available_for_crewing": True,
    },
    {
        "id": 88,
        "name": "Verlof",
        "short_code": "VL",
        "description": "Goedgekeurd verlof",
        "html_color": "#9e9e9e",
        "available_for_crewing": False,
    },
]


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


def _create_http_api_client(
    response_payload: Any,
) -> tuple[BrandweerroosterApiClient, MagicMock]:
    """Create an API client backed by a mocked aiohttp session."""
    response = MagicMock()
    response.status = HTTPStatus.OK
    response.json = AsyncMock(return_value=response_payload)
    response.raise_for_status = MagicMock()

    session = MagicMock(spec=aiohttp.ClientSession)
    session.request = AsyncMock(return_value=response)

    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=session,
        tokens=BrandweerroosterTokens(
            access_token="valid-token",
            refresh_token="refresh-token",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
    )
    return client, session


def _configure_mock_client(
    mock_client_cls: MagicMock,
    *,
    schedule: list[dict[str, Any]] | None = None,
) -> MagicMock:
    """Configure mocked API client instance with happy-path calendar responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_group = AsyncMock(return_value=SAMPLE_GROUPS[0])
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE if schedule is None else schedule}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(
        return_value=SAMPLE_DUTY_FUNCTIONS
    )
    client.async_get_availability_codes = AsyncMock(
        return_value=SAMPLE_AVAILABILITY_CODES
    )
    client.async_create_schedule_exception = AsyncMock(return_value={"id": 99})
    return client


def _make_coordinator_data(
    schedule: list[dict[str, Any]],
) -> BrandweerroosterCoordinatorData:
    """Construct minimal typed coordinator data for pure helper tests."""
    return BrandweerroosterCoordinatorData(
        user=SINGLE_STATION_USER,
        groups=SAMPLE_GROUPS,
        station=SAMPLE_GROUPS[0],
        schedule=schedule,
        incidents=[],
        availability=BrandweerroosterAvailability(state="available"),
        duty_functions=parse_duty_functions(SAMPLE_DUTY_FUNCTIONS),
        availability_codes=parse_availability_codes(SAMPLE_AVAILABILITY_CODES),
    )


# ---------------------------------------------------------------------------
# API client & pure helper tests
# ---------------------------------------------------------------------------


async def test_api_client_schedule_lookahead_and_midnight_alignment() -> None:
    """Default schedule lookahead is 14 days and non-midnight ends round up."""
    client, session = _create_http_api_client({"intervals": []})

    await client.async_get_membership_schedule(1001)
    first_url = urlparse(session.request.call_args.kwargs["url"])
    first_qs = parse_qs(first_url.query)
    first_start = datetime.fromisoformat(first_qs["start_time"][0])
    first_end = datetime.fromisoformat(first_qs["end_time"][0])
    assert first_end - first_start == timedelta(days=DEFAULT_SCHEDULE_LOOKAHEAD_DAYS)
    assert first_start.hour == 0
    assert first_start.minute == 0
    assert first_end.hour == 0
    assert first_end.minute == 0

    await client.async_get_membership_schedule(
        1001,
        start_time=datetime(2026, 7, 1, 14, 30, tzinfo=UTC),
        end_time=datetime(2026, 7, 3, 9, 15, tzinfo=UTC),
    )
    second_url = urlparse(session.request.call_args.kwargs["url"])
    second_qs = parse_qs(second_url.query)
    second_start = datetime.fromisoformat(second_qs["start_time"][0])
    second_end = datetime.fromisoformat(second_qs["end_time"][0])
    assert second_start.hour == 0
    assert second_start.minute == 0
    assert second_end.hour == 0
    assert second_end.minute == 0
    assert second_end >= second_start + timedelta(days=2)


async def test_api_client_duty_functions_and_availability_codes() -> None:
    """Auxiliary schedule metadata endpoints pass group_ids and in_hierarchy."""
    client, session = _create_http_api_client(SAMPLE_DUTY_FUNCTIONS)
    result = await client.async_get_standby_duty_functions(
        group_id=10, in_hierarchy=True
    )
    assert len(result) == 2
    assert (
        session.request.call_args.kwargs["url"]
        == "https://www.brandweerrooster.nl/api/v2/standby_duty_functions?group_ids=10&in_hierarchy=true"
    )

    await client.async_get_availability_codes(group_id=10, in_hierarchy=True)
    assert (
        session.request.call_args.kwargs["url"]
        == "https://www.brandweerrooster.nl/api/v2/availability_codes?group_ids=10&in_hierarchy=true"
    )


def test_duty_and_availability_interval_classifiers() -> None:
    """Interval classifiers separate duties from general availability and gaps."""
    assert is_duty_interval({"standby_duty": True, "available": True}) is True
    assert (
        is_duty_interval(
            {
                "available": True,
                "assigned_function_ids": [1],
                "detailed_availability": {"standby_duty": None},
            }
        )
        is True
    )
    assert (
        is_duty_interval(
            {
                "available": False,
                "standby_duty": False,
                "assigned_function_ids": [1],
            }
        )
        is False
    )
    assert (
        is_duty_interval(
            {
                "available": True,
                "standby_duty": None,
                "assigned_function_ids": [],
                "type": "recurring",
            }
        )
        is False
    )

    assert is_availability_calendar_interval({"available": True}) is True
    assert is_availability_calendar_interval({"available": False}) is False
    assert (
        is_availability_calendar_interval(
            {"available": False, "availability_code_id": 88}
        )
        is True
    )
    assert (
        is_availability_calendar_interval({"available": False, "comments": "Training"})
        is True
    )


def test_build_duty_events_resolves_merges_and_bounds() -> None:
    """Duty events resolve metadata, override station, merge splits, and bound."""
    schedule = [
        # Split across midnight with identical resolved attributes -> should merge
        {
            "start_time": "2026-06-15T20:00:00+02:00",
            "end_time": "2026-06-16T00:00:00+02:00",
            "available": True,
            "standby_duty": True,
            "assigned_function_ids": [1, 3],  # should sort as 3 (order 1), 1 (order 2)
            "availability_code_id": 77,
            "comments": "Nachtdienst",
            "station_id": 20,
        },
        {
            "start_time": "2026-06-16T00:00:00+02:00",
            "end_time": "2026-06-16T07:00:00+02:00",
            "available": True,
            "standby_duty": True,
            "assigned_function_ids": [1, 3],
            "availability_code_id": 77,
            "comments": "Nachtdienst",
            "station_id": 20,
        },
        # Plain available block (not a duty) -> excluded
        {
            "start_time": "2026-06-16T08:00:00+02:00",
            "end_time": "2026-06-16T12:00:00+02:00",
            "available": True,
            "standby_duty": None,
            "assigned_function_ids": [],
        },
        # Unavailable absence -> excluded from duties
        {
            "start_time": "2026-06-17T08:00:00+02:00",
            "end_time": "2026-06-17T18:00:00+02:00",
            "available": False,
            "availability_code_id": 88,
        },
    ]
    data = _make_coordinator_data(schedule)

    events = build_duty_events(schedule, data, "Kazerne Centrum")
    assert len(events) == 1
    duty = events[0]
    assert duty.summary == "Bevelvoerder, Chauffeur (Kazernewacht)"
    assert duty.location == "Kazerne Noord"
    assert duty.description == (
        "Functions: Bevelvoerder (BV), Chauffeur (CH)\n"
        "Code: Kazernewacht\n"
        "Notes: Nachtdienst"
    )
    cet = timezone(timedelta(hours=2))
    assert duty.start == dt_util.as_local(datetime(2026, 6, 15, 20, 0, tzinfo=cet))
    assert duty.end == dt_util.as_local(datetime(2026, 6, 16, 7, 0, tzinfo=cet))

    # Strict end bound excludes events starting at or after end_bound
    excluded = build_duty_events(
        schedule,
        data,
        "Kazerne Centrum",
        end_bound=dt_util.as_local(datetime(2026, 6, 15, 20, 0, tzinfo=cet)),
    )
    assert excluded == []


def test_build_availability_events_skips_plain_unavailable_gaps() -> None:
    """Availability events include available blocks and labeled exceptions."""
    schedule = [
        {
            "start_time": "2026-06-15T08:00:00+02:00",
            "end_time": "2026-06-15T12:00:00+02:00",
            "available": True,
            "assigned_function_ids": [],
        },
        {
            "start_time": "2026-06-15T12:00:00+02:00",
            "end_time": "2026-06-15T16:00:00+02:00",
            "available": True,
            "assigned_function_ids": [],
        },
        {
            "start_time": "2026-06-15T16:00:00+02:00",
            "end_time": "2026-06-15T20:00:00+02:00",
            "available": False,
        },
        {
            "start_time": "2026-06-16T09:00:00+02:00",
            "end_time": "2026-06-16T17:00:00+02:00",
            "available": False,
            "availability_code_id": 88,
            "comments": "Dagje weg",
        },
    ]
    data = _make_coordinator_data(schedule)
    events = build_availability_events(schedule, data, "Kazerne Centrum")

    assert len(events) == 2
    assert events[0].summary == "Available"
    assert events[0].end - events[0].start == timedelta(hours=8)
    assert events[1].summary == "Verlof"
    assert "Details: Goedgekeurd verlof" in (events[1].description or "")
    assert "Notes: Dagje weg" in (events[1].description or "")


# ---------------------------------------------------------------------------
# Calendar entity & coordinator integration tests
# ---------------------------------------------------------------------------


async def test_calendar_entities_state_options_and_upcoming_transitions(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Calendar entities expose active and upcoming duties and unload cleanly."""
    freezer.move_to("2026-06-15T10:00:00+00:00")  # 12:00 +02:00 (inside active duty)
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    schedule = [
        {
            "start_time": "2026-06-15T08:00:00+02:00",
            "end_time": "2026-06-15T14:00:00+02:00",
            "available": True,
            "standby_duty": True,
            "assigned_function_ids": [1, 3],
            "comments": "Dagdienst",
        },
        {
            "start_time": "2026-06-16T18:00:00+02:00",
            "end_time": "2026-06-17T06:00:00+02:00",
            "available": True,
            "standby_duty": True,
            "assigned_function_ids": [3],
        },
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
    ):
        client = _configure_mock_client(mock_client_cls, schedule=schedule)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        cal_entries = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item
            for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
            if item.domain == "calendar"
        }
        assert set(cal_entries.keys()) == {"duties", "availability_calendar"}
        assert cal_entries["duties"].options == {"calendar": {"color": "#e53935"}}
        assert cal_entries["availability_calendar"].options == {
            "calendar": {"color": "#43a047"}
        }

        duties_state = hass.states.get(cal_entries["duties"].entity_id)
        assert duties_state is not None
        assert duties_state.state == STATE_ON
        assert duties_state.attributes["message"] == "Bevelvoerder, Chauffeur"
        assert duties_state.attributes["location"] == "Kazerne Centrum"
        assert "Notes: Dagdienst" in duties_state.attributes["description"]

        # After first duty finishes (15:00 +02:00), calendar transitions OFF
        freezer.move_to("2026-06-15T13:00:00+00:00")
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        duties_after = hass.states.get(cal_entries["duties"].entity_id)
        assert duties_after is not None
        assert duties_after.state == STATE_OFF
        assert duties_after.attributes["message"] == "Bevelvoerder"

        # Soft failure of metadata endpoints still refreshes and falls back cleanly
        client.async_get_standby_duty_functions.side_effect = (
            BrandweerroosterApiClientCommunicationError("temporary failure")
        )
        client.async_get_availability_codes.side_effect = (
            BrandweerroosterApiClientCommunicationError("temporary failure")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        duties_fallback = hass.states.get(cal_entries["duties"].entity_id)
        assert duties_fallback is not None
        assert duties_fallback.attributes["message"] == "Function 3"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED


async def test_calendar_get_events_caching_dedup_and_invalidation(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """calendar.get_events shares concurrent fetches and invalidates on updates."""
    freezer.move_to("2026-06-15T10:00:00+00:00")
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    july_schedule = [
        {
            "start_time": "2026-07-10T08:00:00+02:00",
            "end_time": "2026-07-10T18:00:00+02:00",
            "available": True,
            "standby_duty": True,
            "assigned_function_ids": [3],
        },
        {
            "start_time": "2026-07-11T08:00:00+02:00",
            "end_time": "2026-07-11T18:00:00+02:00",
            "available": False,
            "availability_code_id": 88,
        },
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
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        cal_entries = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
            if item.domain == "calendar"
        }

        client.async_get_membership_schedule.reset_mock()
        client.async_get_membership_schedule.return_value = {"intervals": july_schedule}

        # Concurrent queries for both calendars share a single API request
        duties_resp, avail_resp = await asyncio.gather(
            hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": cal_entries["duties"],
                    "start_date_time": "2026-07-01T00:00:00+02:00",
                    "end_date_time": "2026-08-01T00:00:00+02:00",
                },
                blocking=True,
                return_response=True,
            ),
            hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": cal_entries["availability_calendar"],
                    "start_date_time": "2026-07-01T00:00:00+02:00",
                    "end_date_time": "2026-08-01T00:00:00+02:00",
                },
                blocking=True,
                return_response=True,
            ),
        )
        assert client.async_get_membership_schedule.await_count == 1
        assert [
            ev["summary"] for ev in duties_resp[cal_entries["duties"]]["events"]
        ] == ["Bevelvoerder"]
        assert [
            ev["summary"]
            for ev in avail_resp[cal_entries["availability_calendar"]]["events"]
        ] == ["Available", "Verlof"]

        # Cache hit on immediate repeat query
        await hass.services.async_call(
            "calendar",
            "get_events",
            {
                "entity_id": cal_entries["duties"],
                "start_date_time": "2026-07-01T00:00:00+02:00",
                "end_date_time": "2026-08-01T00:00:00+02:00",
            },
            blocking=True,
            return_response=True,
        )
        assert client.async_get_membership_schedule.await_count == 1

        # Availability update invalidates cache and refreshes schedule
        client.async_get_membership_schedule.reset_mock()
        await entry.runtime_data.coordinator.async_set_availability(
            available=False,
            start_time=datetime(2026, 7, 10, 8, 0, tzinfo=UTC),
            end_time=datetime(2026, 7, 10, 18, 0, tzinfo=UTC),
        )
        await hass.async_block_till_done()
        # 1 call during coordinator refresh
        assert client.async_get_membership_schedule.await_count == 1

        await hass.services.async_call(
            "calendar",
            "get_events",
            {
                "entity_id": cal_entries["duties"],
                "start_date_time": "2026-07-01T00:00:00+02:00",
                "end_date_time": "2026-08-01T00:00:00+02:00",
            },
            blocking=True,
            return_response=True,
        )
        # Re-fetches because cache was invalidated
        assert client.async_get_membership_schedule.await_count == 2


def test_calendar_helper_and_entity_edge_cases() -> None:
    """Calendar builders cover activity attendance, fallback labels, and None data."""
    from custom_components.brandweerrooster.calendar import (  # noqa: PLC0415
        CALENDAR_DESCRIPTIONS,
        BrandweerroosterCalendar,
        _merge_and_filter_events,
        _resolve_duty_function_labels,
        build_availability_events,
        build_duty_events,
        is_duty_interval,
    )
    from custom_components.brandweerrooster.data import (  # noqa: PLC0415
        BrandweerroosterAvailability,
        BrandweerroosterCoordinatorData,
        BrandweerroosterDutyFunction,
    )

    assert is_duty_interval({"detailed_availability": {"activity_attendance": True}})
    names, details = _resolve_duty_function_labels(
        {"assigned_function_ids": [1]},
        {
            1: BrandweerroosterDutyFunction(
                function_id=1, name="Driver", short_code=None
            )
        },
    )
    assert names == ["Driver"]
    assert details == ["Driver"]
    start = datetime(2026, 6, 15, 0, 0, tzinfo=UTC)
    end = datetime(2026, 6, 16, 0, 0, tzinfo=UTC)
    assert (
        _merge_and_filter_events(
            [], uid_prefix="duty", start_bound=start, end_bound=end
        )
        == []
    )

    data = BrandweerroosterCoordinatorData(
        user={},
        groups=[],
        station=None,
        station_group_ids=frozenset({10}),
        schedule=[],
        incidents=[],
        availability=BrandweerroosterAvailability(state="available"),
    )
    duty_events = build_duty_events(
        [
            {
                "start_time": "2026-06-15T12:00:00+00:00",
                "end_time": "2026-06-15T10:00:00+00:00",
                "standby_duty": True,
            },
            {
                "start_time": "2026-06-15T08:00:00+00:00",
                "end_time": "2026-06-15T10:00:00+00:00",
                "standby_duty": True,
            },
        ],
        data,
        start_bound=start,
        end_bound=end,
    )
    assert duty_events[0].summary == "Standby duty"

    avail_events = build_availability_events(
        [
            {
                "start_time": "2026-06-15T12:00:00+00:00",
                "end_time": "2026-06-15T10:00:00+00:00",
                "available": False,
                "comments": "Invalid range",
            },
            {
                "start_time": "2026-06-15T08:00:00+00:00",
                "end_time": "2026-06-15T10:00:00+00:00",
                "available": False,
                "comments": "Holiday",
            },
        ],
        data,
        start_bound=start,
        end_bound=end,
    )
    assert avail_events[0].summary == "Unavailable"

    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "e1"
    coordinator.config_entry.title = "Weesp"
    coordinator.config_entry.data = {CONF_GROUP_ID: 10, CONF_STATION_NAME: "Weesp"}
    coordinator.data = None
    cal = BrandweerroosterCalendar(coordinator, CALENDAR_DESCRIPTIONS[0])
    assert cal._default_station_name() == "Weesp"
    assert cal.event is None
