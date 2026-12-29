# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for station availability requirements, skills, sensors, and automations."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.automation import DOMAIN as AUTOMATION_DOMAIN
from homeassistant.components.diagnostics.const import REDACTED
from homeassistant.components.sensor import ATTR_OPTIONS, SensorDeviceClass
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import BrandweerroosterApiClient
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    SERVICE_LEVEL_IN_SERVICE,
    WARNING_LEVEL_ABOVE_BUFFER,
    WARNING_LEVEL_BELOW_REQUIRED,
    WARNING_LEVEL_ON_REQUIRED,
    WARNING_LEVEL_OPTIONS,
)
from custom_components.brandweerrooster.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.brandweerrooster.station_availability import (
    build_membership_name_lookup,
    collect_unresolved_user_ids,
    filter_station_availability_requirements,
    needs_membership_lookup,
    parse_availability_requirement_schedule,
    parse_skills,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FROZEN_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)

SAMPLE_SKILLS: list[dict[str, Any]] = [
    {
        "id": 201,
        "name": "Bevelvoerder",
        "short_code": "BV",
        "order": 1,
        "group_ids": [10],
        "icon": {"present": True, "url": "/icons/bv.png"},
        "icon_dark": {"present": True, "url": "https://cdn.example.nl/bv_dark.png"},
    },
    {
        "id": 202,
        "name": "Chauffeur",
        "short_code": "CH",
        "order": 2,
        "group_ids": [10],
        "icon": {"present": False, "url": "/icons/missing.png"},
    },
    {
        "id": 203,
        "name": "Other Station Skill",
        "short_code": "OS",
        "order": 3,
        "group_ids": [999],
    },
]

SAMPLE_REQUIREMENTS: list[dict[str, Any]] = [
    {
        "id": 501,
        "name": "TS 4531",
        "short_code": "TS",
        "html_color": "#e53935",
        "composite": False,
        "order": 1,
        "single_skill_availability_requirements": [
            {"id": 1, "skill_id": 201, "assigned": 1, "standby": 1},
            {"id": 2, "skill_id": 202, "assigned": 1, "standby": 0},
        ],
        "task_ids": [101],
        "group_ids": [10],
    },
    {
        "id": 502,
        "name": "Other Station Vehicle",
        "short_code": "OSV",
        "order": 2,
        "group_ids": [999],
    },
]

SAMPLE_SCHEDULE_501: dict[str, Any] = {
    "availability_requirement": SAMPLE_REQUIREMENTS[0],
    "start_time": "2026-06-15T00:00:00+02:00",
    "end_time": "2026-06-17T00:00:00+02:00",
    "intervals": [
        {
            "start_time": "2026-06-15T08:00:00+00:00",
            "end_time": "2026-06-15T14:00:00+00:00",
            "service_level": "in_service",
            "warning_level": "on_required",
            "available_memberships": [
                {"id": 1001, "user": {"id": 42, "name": "Jan Jansen"}},
                {"id": 1002, "user": {"id": 43, "full_name": "Piet Pieters"}},
            ],
            "skill_statuses": [
                {
                    "skill_id": 201,
                    "short_code": "BV",
                    "icon_url": "/icons/bv.png",
                    "level": "above_buffer",
                    "minimum": 1,
                    "buffer": 1,
                    "assigned_count": 2,
                    "available_memberships": [
                        {"id": 1001, "user": {"id": 42, "name": "Jan Jansen"}},
                        {"id": 1002, "user": {"id": 43, "full_name": "Piet Pieters"}},
                    ],
                },
                {
                    "skill_id": 202,
                    "short_code": "CH",
                    "icon_url": "",
                    "level": "on_required",
                    "minimum": 1,
                    "buffer": 0,
                    "assigned_count": 1,
                    "available_memberships": [
                        {"id": 1001, "user": {"id": 42, "name": "Jan Jansen"}},
                    ],
                },
            ],
            "unchecked_skill_statuses": [
                {
                    "skill_id": 203,
                    "short_code": "OS",
                    "level": "above_buffer",
                    "minimum": 0,
                    "buffer": 0,
                    "assigned_count": 0,
                    "available_memberships": [],
                }
            ],
        },
        {
            "start_time": "2026-06-15T14:00:00+00:00",
            "end_time": "2026-06-15T18:00:00+00:00",
            "service_level": "in_service",
            "warning_level": "below_required",
            "available_memberships": [],
            "skill_statuses": [],
        },
    ],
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


def _mock_response(payload: Any) -> MagicMock:
    """Create a mock aiohttp JSON response."""
    response = MagicMock()
    response.status = HTTPStatus.OK
    response.json = AsyncMock(return_value=payload)
    response.raise_for_status = MagicMock()
    return response


# ---------------------------------------------------------------------------
# API client tests
# ---------------------------------------------------------------------------


async def test_api_client_station_availability_endpoints() -> None:
    """API client builds correct URLs and aligns schedule bounds to local midnight."""
    session = MagicMock()
    captured_urls: list[str] = []

    async def _fake_request(**kwargs: Any) -> MagicMock:
        captured_urls.append(kwargs["url"])
        return _mock_response([])

    session.request = AsyncMock(side_effect=_fake_request)
    client = BrandweerroosterApiClient(
        username="u@example.nl",
        password="p",
        session=session,
    )
    client._ensure_valid_token = AsyncMock()  # type: ignore[method-assign]

    await client.async_get_availability_requirements(
        ids=[501, 502], include_hidden=True
    )
    await client.async_get_availability_requirement_schedule(
        501,
        start_time=datetime(2026, 6, 15, 13, 45, tzinfo=UTC),
    )
    await client.async_get_skills(group_id=10)
    await client.async_get_memberships(group_id=10)
    await client.async_get_users(group_id=10)
    await client.async_get_users(ids=[42, 43])

    assert (
        "availability_requirements?ids=501%2C502&include_hidden=true"
        in (captured_urls[0])
    )
    assert "/availability_requirements/501/schedule?" in captured_urls[1]
    assert "00%3A00%3A00" in captured_urls[1]
    assert "/skills?group_ids=10&in_hierarchy=true" in captured_urls[2]
    assert (
        "/memberships?page=1&per_page=100&group_ids=10&in_hierarchy=true"
        in captured_urls[3]
    )
    assert (
        "/users?page=1&per_page=100&group_ids=10&in_hierarchy=true" in captured_urls[4]
    )
    assert "/users?page=1&per_page=100&ids=42%2C43" in captured_urls[5]


# ---------------------------------------------------------------------------
# Pure parsing tests
# ---------------------------------------------------------------------------


def test_parse_skills_and_filter_requirements() -> None:
    """Skills and requirements filter by station groups/tasks and sort by order."""
    skills = parse_skills(SAMPLE_SKILLS, station_group_ids={10})
    assert list(skills.keys()) == [201, 202]
    assert skills[201].icon_url == "https://www.brandweerrooster.nl/icons/bv.png"
    assert skills[201].icon_dark_url == "https://cdn.example.nl/bv_dark.png"
    assert skills[202].icon_url is None

    reqs = [
        *SAMPLE_REQUIREMENTS,
        {
            "id": 503,
            "name": "Task Matched",
            "order": 0,
            "group_ids": [],
            "task_ids": [101],
        },
        {
            "id": 504,
            "name": "Other Task",
            "order": 4,
            "group_ids": [],
            "task_ids": [999],
        },
        # Duplicate ID should be ignored
        {"id": 501, "name": "Duplicate"},
    ]
    filtered = filter_station_availability_requirements(
        reqs,
        station_group_ids={10},
        station_task_ids={101},
    )
    assert [item["id"] for item in filtered] == [503, 501]


def test_parse_schedule_with_lookup_and_fallback() -> None:
    """Schedule parser resolves names via lookup fallback and falls back when empty."""
    skills = parse_skills(SAMPLE_SKILLS, station_group_ids={10})

    id_only_schedule = {
        "intervals": [
            {
                "start_time": "2026-06-15T09:00:00+00:00",
                "end_time": "2026-06-15T12:00:00+00:00",
                "service_level": "in_service",
                "warning_level": "above_buffer",
                "available_memberships": [{"id": 1001}, 1002, {"id": 9999}],
                "skill_statuses": [
                    {
                        "skill_id": 201,
                        "short_code": "BV",
                        "level": "above_buffer",
                        "minimum": 1,
                        "buffer": 1,
                        "assigned_count": 2,
                        "available_memberships": [{"id": 1001}, {"id": 1002}],
                    }
                ],
            }
        ]
    }
    assert needs_membership_lookup([id_only_schedule], FROZEN_NOW) is True
    assert needs_membership_lookup([SAMPLE_SCHEDULE_501], FROZEN_NOW) is False

    by_membership, by_user = build_membership_name_lookup(
        [
            {
                "id": 1001,
                "user": {"id": 42, "first_name": "Jan", "last_name": "Jansen"},
            },
            {"id": 1002, "user_id": 43, "name": "Piet Pieters"},
        ]
    )
    parsed = parse_availability_requirement_schedule(
        SAMPLE_REQUIREMENTS[0],
        id_only_schedule,
        FROZEN_NOW,
        skills=skills,
        membership_names_by_id=by_membership,
        user_names_by_id=by_user,
    )
    assert parsed is not None
    assert parsed.warning_level == WARNING_LEVEL_ABOVE_BUFFER
    assert parsed.service_level == SERVICE_LEVEL_IN_SERVICE
    assert [m.name for m in parsed.available_members] == [
        "Jan Jansen",
        "Member #9999",
        "Piet Pieters",
    ]
    assert parsed.skill_statuses[0].name == "Bevelvoerder"
    assert [m.name for m in parsed.skill_statuses[0].available_members] == [
        "Jan Jansen",
        "Piet Pieters",
    ]

    # Empty schedule falls back to single_skill_availability_requirements
    fallback = parse_availability_requirement_schedule(
        SAMPLE_REQUIREMENTS[0],
        {"intervals": []},
        FROZEN_NOW,
        skills=skills,
    )
    assert fallback is not None
    assert fallback.warning_level is None
    assert [(s.skill_id, s.minimum, s.buffer) for s in fallback.skill_statuses] == [
        (201, 1, 1),
        (202, 1, 0),
    ]


def test_membership_lookup_cross_links_users_and_infixes() -> None:
    """Lookup cross-links nameless memberships with users and handles Dutch infixes."""
    raw_memberships = [
        {"id": 70470, "user_id": 42},
        {"id": 97383, "user_id": 99},
    ]
    raw_users = [
        {
            "id": 42,
            "first_name": "Jan",
            "middle_name": "van der",
            "last_name": "Berg",
        },
        {
            "id": 43,
            "full_name": "Piet Bakker",
            "memberships": [{"id": 53839}],
        },
    ]
    by_membership, by_user = build_membership_name_lookup(raw_memberships, raw_users)
    assert by_membership[70470] == "Jan van der Berg"
    assert by_membership[53839] == "Piet Bakker"
    assert by_user[42] == "Jan van der Berg"
    assert collect_unresolved_user_ids(raw_memberships, by_user.keys()) == [99]


# ---------------------------------------------------------------------------
# Integration tests: sensors, dynamic discovery, automation trigger, diagnostics
# ---------------------------------------------------------------------------


def _configure_integration_mocks(
    mock_client_cls: MagicMock,
    mock_ws_cls: MagicMock,
) -> MagicMock:
    """Configure API client and WebSocket mocks for station availability tests."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_group = AsyncMock(
        return_value={
            **SAMPLE_GROUPS[0],
            "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
        }
    )
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    client.async_get_skills = AsyncMock(return_value=SAMPLE_SKILLS)
    client.async_get_announcements = AsyncMock(return_value=[])
    client.async_get_availability_requirements = AsyncMock(
        return_value=SAMPLE_REQUIREMENTS
    )
    client.async_get_availability_requirement_schedule = AsyncMock(
        return_value=SAMPLE_SCHEDULE_501
    )
    client.async_get_memberships = AsyncMock(return_value=[])
    client.async_get_users = AsyncMock(return_value=[])
    mock_ws_cls.return_value.async_stop = AsyncMock()
    mock_ws_cls.return_value.ws_url = "wss://www.brandweerrooster.nl/cable"
    mock_ws_cls.return_value.group_id = 10
    mock_ws_cls.return_value.is_running = True
    mock_ws_cls.return_value.is_connected = True
    return client


async def test_requirement_sensors_automation_and_redacted_diagnostics(
    hass: HomeAssistant,
) -> None:
    """Requirement + skill sensors expose full staffing, trigger automations, redact."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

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
    ):
        client = _configure_integration_mocks(mock_client_cls, mock_ws_cls)

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        by_unique_id = {
            item.unique_id: item
            for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
            if item.domain == "sensor"
        }
        req_entry = by_unique_id[f"{entry.entry_id}_availability_requirement_501"]
        bv_entry = by_unique_id[
            f"{entry.entry_id}_availability_requirement_501_skill_201"
        ]
        ch_entry = by_unique_id[
            f"{entry.entry_id}_availability_requirement_501_skill_202"
        ]

        req_state = hass.states.get(req_entry.entity_id)
        assert req_state is not None
        assert req_state.state == WARNING_LEVEL_ON_REQUIRED
        assert req_state.attributes["device_class"] == SensorDeviceClass.ENUM
        assert req_state.attributes[ATTR_OPTIONS] == list(WARNING_LEVEL_OPTIONS)
        assert req_state.attributes["service_level"] == SERVICE_LEVEL_IN_SERVICE
        assert req_state.attributes["available_users"] == [
            "Jan Jansen",
            "Piet Pieters",
        ]
        assert req_state.attributes["skills_by_code"]["BV"]["available_users"] == [
            "Jan Jansen",
            "Piet Pieters",
        ]
        assert len(req_state.attributes["unchecked_skills"]) == 1

        bv_state = hass.states.get(bv_entry.entity_id)
        assert bv_state is not None
        assert bv_state.state == WARNING_LEVEL_ABOVE_BUFFER
        assert bv_state.attributes["available_users"] == ["Jan Jansen", "Piet Pieters"]
        assert bv_state.attributes["assigned_count"] == 2

        ch_state = hass.states.get(ch_entry.entity_id)
        assert ch_state is not None
        assert ch_state.state == WARNING_LEVEL_ON_REQUIRED
        assert ch_state.attributes["available_users"] == ["Jan Jansen"]

        # Verify a state-trigger automation fires when BV drops to below_required.
        triggered: list[Any] = []
        hass.bus.async_listen("test_understaffed", triggered.append)
        assert await async_setup_component(
            hass,
            AUTOMATION_DOMAIN,
            {
                AUTOMATION_DOMAIN: [
                    {
                        "alias": "BV understaffed",
                        "trigger": {
                            "platform": "state",
                            "entity_id": bv_entry.entity_id,
                            "to": WARNING_LEVEL_BELOW_REQUIRED,
                        },
                        "action": {"event": "test_understaffed"},
                    }
                ]
            },
        )
        await hass.async_block_till_done()

        dropped_schedule = {
            **SAMPLE_SCHEDULE_501,
            "intervals": [
                {
                    **SAMPLE_SCHEDULE_501["intervals"][0],
                    "warning_level": WARNING_LEVEL_BELOW_REQUIRED,
                    "skill_statuses": [
                        {
                            **SAMPLE_SCHEDULE_501["intervals"][0]["skill_statuses"][0],
                            "level": WARNING_LEVEL_BELOW_REQUIRED,
                            "assigned_count": 0,
                            "available_memberships": [],
                        },
                        SAMPLE_SCHEDULE_501["intervals"][0]["skill_statuses"][1],
                    ],
                }
            ],
        }
        client.async_get_availability_requirement_schedule.return_value = (
            dropped_schedule
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        bv_state_after = hass.states.get(bv_entry.entity_id)
        assert bv_state_after is not None
        assert bv_state_after.state == WARNING_LEVEL_BELOW_REQUIRED
        assert len(triggered) == 1

        # Dynamically added availability requirement creates sensors on refresh.
        await _verify_dynamic_requirement_and_diagnostics(hass, entry, client, ent_reg)


async def _verify_dynamic_requirement_and_diagnostics(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    client: MagicMock,
    ent_reg: er.EntityRegistry,
) -> None:
    """Verify newly added requirements spawn sensors and diagnostics stay redacted."""
    new_req = {
        "id": 505,
        "name": "AL 4551",
        "short_code": "AL",
        "order": 2,
        "group_ids": [10],
        "single_skill_availability_requirements": [
            {"id": 9, "skill_id": 202, "assigned": 1, "standby": 0}
        ],
    }
    client.async_get_availability_requirements.return_value = [
        *SAMPLE_REQUIREMENTS,
        new_req,
    ]
    client.async_get_availability_requirement_schedule.return_value = {"intervals": []}
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert (
        ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_availability_requirement_505"
        )
        is not None
    )

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(diagnostics)
    assert "Jan Jansen" not in serialized
    assert "Piet Pieters" not in serialized
    assert diagnostics["entry"]["data"][CONF_PASSWORD] == REDACTED
    req_summaries = diagnostics["data"]["availability_requirements"]
    assert [item["requirement_id"] for item in req_summaries] == [501, 505]


async def test_coordinator_resolves_id_only_members_via_memberships_and_users(
    hass: HomeAssistant,
) -> None:
    """Coordinator cross-links ID-only schedule members via /memberships and /users."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    id_only_schedule = {
        "intervals": [
            {
                "start_time": "2026-06-15T09:00:00+00:00",
                "end_time": "2026-06-15T12:00:00+00:00",
                "service_level": "in_service",
                "warning_level": "on_required",
                "available_memberships": [{"id": 70470}, {"id": 97383}],
                "skill_statuses": [
                    {
                        "skill_id": 201,
                        "short_code": "BV",
                        "level": "on_required",
                        "minimum": 1,
                        "buffer": 0,
                        "assigned_count": 2,
                        "available_memberships": [{"id": 70470}, {"id": 97383}],
                    }
                ],
            }
        ]
    }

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
    ):
        client = _configure_integration_mocks(mock_client_cls, mock_ws_cls)
        client.async_get_availability_requirements = AsyncMock(
            return_value=[SAMPLE_REQUIREMENTS[0]]
        )
        client.async_get_availability_requirement_schedule = AsyncMock(
            return_value=id_only_schedule
        )
        client.async_get_memberships = AsyncMock(
            return_value=[
                {"id": 70470, "user_id": 42},
                {"id": 97383, "user_id": 99},
            ]
        )

        async def _fake_get_users(**kwargs: Any) -> list[dict[str, Any]]:
            if kwargs.get("ids") == [99]:
                return [{"id": 99, "full_name": "Klaas de Vries"}]
            return [
                {
                    "id": 42,
                    "first_name": "Jan",
                    "middle_name": "van der",
                    "last_name": "Berg",
                }
            ]

        client.async_get_users = AsyncMock(side_effect=_fake_get_users)

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        req = entry.runtime_data.coordinator.data.availability_requirements[501]
        assert [m.name for m in req.available_members] == [
            "Jan van der Berg",
            "Klaas de Vries",
        ]
        assert [m.name for m in req.skill_statuses[0].available_members] == [
            "Jan van der Berg",
            "Klaas de Vries",
        ]


def test_station_availability_parser_edge_cases() -> None:
    """Station availability parsers handle malformed, relative, and duplicate data."""
    from custom_components.brandweerrooster.station_availability import (  # noqa: PLC0415
        _extract_icon_url,
        _fallback_skills_from_requirement,
        _normalize_icon_url,
        _parse_available_members,
        _parse_iso_datetime,
        _parse_optional_int,
        _parse_skill_status_list,
        _select_active_interval,
        build_membership_name_lookup,
        collect_unresolved_user_ids,
        filter_station_availability_requirements,
        needs_membership_lookup,
        parse_availability_requirement_schedule,
        parse_skills,
    )

    assert _parse_optional_int("bad") is None
    assert _parse_iso_datetime(None) is None
    assert _parse_iso_datetime("not-iso") is None
    assert _parse_iso_datetime("2026-06-15T10:00:00") == datetime(
        2026, 6, 15, 10, 0, tzinfo=UTC
    )
    assert _normalize_icon_url(
        "//cdn.example.com/i.png", "www.brandweerrooster.nl"
    ) == ("https://cdn.example.com/i.png")
    assert _normalize_icon_url("ftp://bad", "www.brandweerrooster.nl") is None
    assert _extract_icon_url("/img/a.png", "www.brandweerrooster.nl") == (
        "https://www.brandweerrooster.nl/img/a.png"
    )

    assert _select_active_interval("bad", FROZEN_NOW) == (None, None)  # type: ignore[arg-type]
    assert _select_active_interval({"intervals": "bad"}, FROZEN_NOW) == (None, None)
    assert _select_active_interval({"intervals": ["skip"]}, FROZEN_NOW) == (None, None)

    skills = parse_skills(
        ["skip", {"id": None}, {"id": 1, "name": "BV"}, {"id": 1}],
        station_group_ids={10},
    )
    assert list(skills) == [1]
    assert (
        filter_station_availability_requirements(
            ["skip", {"id": None}], station_group_ids={10}
        )
        == []
    )
    assert build_membership_name_lookup(["skip", {"id": None}], ["skip", {}]) == (
        {},
        {},
    )
    assert collect_unresolved_user_ids(["skip", {"user_id": 7}], []) == [7]

    active_interval = {
        "start_time": "2026-06-15T00:00:00+00:00",
        "end_time": "2026-06-16T00:00:00+00:00",
        "available_memberships": [123],
    }
    assert needs_membership_lookup([{"intervals": [active_interval]}], FROZEN_NOW)
    skill_interval = {
        "start_time": "2026-06-15T00:00:00+00:00",
        "end_time": "2026-06-16T00:00:00+00:00",
        "available_memberships": [],
        "skill_statuses": [
            "skip",
            {"available_memberships": "bad"},
            {"available_memberships": [{"id": 55}]},
        ],
    }
    assert needs_membership_lookup([{"intervals": [skill_interval]}], FROZEN_NOW)
    assert _parse_available_members("bad") == []
    members = _parse_available_members([{}, {"id": 5}, {"id": 5}])
    assert [m.name for m in members] == ["Member #5"]

    statuses = _parse_skill_status_list(
        ["skip", {"skill_id": None}, {"skill_id": 1}, {"skill_id": 1}],
        checked=True,
        skills={},
        membership_names_by_id={},
        user_names_by_id={},
        host="www.brandweerrooster.nl",
    )
    assert len(statuses) == 1
    assert _fallback_skills_from_requirement({}, None) == []
    fallback = _fallback_skills_from_requirement(
        {
            "single_skill_availability_requirements": [
                "skip",
                {"skill_id": None},
                {"skill_id": 2},
                {"skill_id": 2},
            ]
        },
        None,
    )
    assert len(fallback) == 1
    assert (
        parse_availability_requirement_schedule({"id": None}, None, FROZEN_NOW) is None
    )
    merged = parse_availability_requirement_schedule(
        {"id": 7, "name": "Base"},
        {
            "intervals": [
                {
                    "start_time": "2026-06-15T00:00:00+00:00",
                    "end_time": "2026-06-16T00:00:00+00:00",
                    "availability_requirement": {"name": "Override"},
                }
            ]
        },
        FROZEN_NOW,
    )
    assert merged is not None
    assert merged.name == "Override"


def test_parse_dynamic_sensor_unique_id() -> None:
    """_parse_dynamic_sensor_unique_id parses requirement/skill IDs and rejects junk."""
    from custom_components.brandweerrooster.sensor import (  # noqa: PLC0415
        _parse_dynamic_sensor_unique_id,
    )

    prefix = "entry1_availability_requirement_"
    assert _parse_dynamic_sensor_unique_id(f"{prefix}501", prefix) == (501, None)
    assert _parse_dynamic_sensor_unique_id(f"{prefix}501_skill_201", prefix) == (
        501,
        201,
    )
    assert _parse_dynamic_sensor_unique_id("entry1_latest_incident", prefix) is None
    assert _parse_dynamic_sensor_unique_id(f"{prefix}abc", prefix) is None
    assert _parse_dynamic_sensor_unique_id(f"{prefix}501_skill_bad", prefix) is None


async def test_stale_dynamic_sensors_cleanup_and_outage_safety(
    hass: HomeAssistant,
) -> None:
    """Removed requirements/skills are cleaned up, while API errors keep entities."""
    from custom_components.brandweerrooster.api import (  # noqa: PLC0415
        BrandweerroosterApiClientCommunicationError,
    )

    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    ent_reg = er.async_get(hass)
    orphan_uid = f"{entry.entry_id}_availability_requirement_999"
    ent_reg.async_get_or_create(
        "sensor",
        DOMAIN,
        orphan_uid,
        config_entry=entry,
    )
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, orphan_uid) is not None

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
    ):
        client = _configure_integration_mocks(mock_client_cls, mock_ws_cls)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        req_uid = f"{entry.entry_id}_availability_requirement_501"
        bv_uid = f"{entry.entry_id}_availability_requirement_501_skill_201"
        ch_uid = f"{entry.entry_id}_availability_requirement_501_skill_202"

        # Pre-existing orphan sensor was cleaned up on setup.
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, orphan_uid) is None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, req_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, ch_uid) is not None

        # Transient /availability_requirements failure preserves all entities.
        client.async_get_availability_requirements.side_effect = (
            BrandweerroosterApiClientCommunicationError("temporary error")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, req_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, ch_uid) is not None
        client.async_get_availability_requirements.side_effect = None

        # Transient schedule failure preserves existing skill entities.
        client.async_get_availability_requirement_schedule.side_effect = (
            BrandweerroosterApiClientCommunicationError("schedule error")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, ch_uid) is not None
        client.async_get_availability_requirement_schedule.side_effect = None

        # Removing skill 202 from schedule removes only skill 202 sensor.
        reduced_schedule = {
            **SAMPLE_SCHEDULE_501,
            "intervals": [
                {
                    **SAMPLE_SCHEDULE_501["intervals"][0],
                    "skill_statuses": [
                        SAMPLE_SCHEDULE_501["intervals"][0]["skill_statuses"][0]
                    ],
                }
            ],
        }
        client.async_get_availability_requirement_schedule.return_value = (
            reduced_schedule
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, req_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is not None
        assert ent_reg.async_get_entity_id("sensor", DOMAIN, ch_uid) is None

        # Removing requirement 501 removes both requirement and remaining skill sensor.
        await _verify_requirement_removal_and_readd(
            hass,
            entry,
            client,
            ent_reg,
            req_uid=req_uid,
            bv_uid=bv_uid,
            ch_uid=ch_uid,
        )


async def _verify_requirement_removal_and_readd(  # noqa: PLR0913
    hass: HomeAssistant,
    entry: MockConfigEntry,
    client: MagicMock,
    ent_reg: er.EntityRegistry,
    *,
    req_uid: str,
    bv_uid: str,
    ch_uid: str,
) -> None:
    """Verify full requirement removal cleans up entities and re-adding restores."""
    client.async_get_availability_requirements.return_value = []
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, req_uid) is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is None
    # Static sensors remain intact.
    assert (
        ent_reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_availability")
        is not None
    )

    # Re-adding requirement 501 restores its sensors cleanly.
    client.async_get_availability_requirements.return_value = [SAMPLE_REQUIREMENTS[0]]
    client.async_get_availability_requirement_schedule.return_value = (
        SAMPLE_SCHEDULE_501
    )
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, req_uid) is not None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, bv_uid) is not None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, ch_uid) is not None
