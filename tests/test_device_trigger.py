# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for task fetching and vehicle/task device triggers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.components import automation
from homeassistant.components.device_automation import (
    DeviceAutomationType,
    InvalidDeviceAutomationConfig,
)
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_DOMAIN,
    CONF_PASSWORD,
    CONF_PLATFORM,
    CONF_TYPE,
    CONF_USERNAME,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_get_device_automation_capabilities,
    async_get_device_automations,
)

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_TASK_IDS,
    CONF_USER_ID,
    DOMAIN,
    TRIGGER_TYPE_INCIDENT_ALERT,
)
from custom_components.brandweerrooster.coordinator import parse_incident, parse_tasks

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant

FROZEN_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)

SAMPLE_TASKS: list[dict[str, Any]] = [
    {
        "id": 102,
        "name": "HV 4571",
        "description": "Hulpverleningsvoertuig",
        "group_ids": [10],
        "station_ids": [10],
        "alertable": True,
        "order": 2,
    },
    {
        "id": 101,
        "name": "TS 4531",
        "description": "Tankautospuit",
        "group_ids": [10],
        "station_ids": [10],
        "alertable": True,
        "order": 1,
    },
    {
        "id": 103,
        "name": "Admin Taak",
        "description": "Not alertable",
        "group_ids": [10],
        "station_ids": [10],
        "alertable": False,
        "order": 3,
    },
    {
        "id": 201,
        "name": "Other Station Vehicle",
        "group_ids": [20],
        "station_ids": [20],
        "alertable": True,
        "order": 1,
    },
]


def _create_mock_entry(
    *,
    group_id: int = 10,
    membership_id: int = 1001,
    station_name: str = "0123 — Kazerne Centrum",
) -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=station_name,
        unique_id=f"42_{group_id}",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: membership_id,
            CONF_GROUP_ID: group_id,
            CONF_STATION_NAME: station_name,
        },
    )


def _configure_mock_client(
    mock_client_cls: MagicMock,
    *,
    tasks: list[dict[str, Any]] | None = None,
) -> MagicMock:
    """Configure mocked API client instance with tasks and happy-path data."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_tasks = AsyncMock(
        return_value=SAMPLE_TASKS if tasks is None else tasks
    )
    client.async_get_incident = AsyncMock(return_value={})
    return client


# ---------------------------------------------------------------------------
# API client & parser unit tests
# ---------------------------------------------------------------------------


async def test_api_client_get_tasks() -> None:
    """async_get_tasks calls GET /api/v2/tasks with group_ids and in_hierarchy."""
    response = MagicMock()
    response.status = HTTPStatus.OK
    response.json = AsyncMock(return_value=SAMPLE_TASKS[:2])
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

    result = await client.async_get_tasks(group_id=10, in_hierarchy=True)
    assert len(result) == 2
    assert session.request.call_args.kwargs["method"] == "GET"
    assert (
        session.request.call_args.kwargs["url"]
        == "https://www.brandweerrooster.nl/api/v2/tasks?group_ids=10&in_hierarchy=true"
    )


def test_parse_tasks_and_incident_resolution() -> None:
    """parse_tasks sorts, filters, merges embedded group tasks, and resolves names."""
    groups_with_embedded = [
        {
            **SAMPLE_GROUPS[0],
            "tasks": [
                {"id": 101, "name": "Ignored Duplicate"},
                {"id": 104, "name": "AL 4551", "alertable": True, "order": 4},
            ],
        },
        {
            **SAMPLE_GROUPS[1],
            "tasks": [{"id": 299, "name": "Unrelated Station Task"}],
        },
    ]
    tasks = parse_tasks(
        SAMPLE_TASKS,
        groups=groups_with_embedded,
        station_group_ids={10},
    )

    # Sorted by order (101, 102, 103, 104), deduplicated, and excludes station 20
    assert list(tasks.keys()) == [101, 102, 103, 104]
    assert tasks[101].name == "TS 4531"
    assert tasks[104].name == "AL 4551"

    incident = parse_incident(
        {**SAMPLE_NEW_WS_INCIDENT, "task_ids": [101, 104, 999]},
        tasks=tasks,
    )
    assert incident is not None
    assert incident.task_ids == [101, 104, 999]
    assert incident.task_names == ["TS 4531", "AL 4551"]


# ---------------------------------------------------------------------------
# Device trigger discovery, capabilities, and end-to-end automation firing
# ---------------------------------------------------------------------------


async def test_device_trigger_discovery_and_capabilities(
    hass: HomeAssistant,
) -> None:
    """Station device exposes incident_alert trigger with alertable vehicle options."""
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
    ):
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        device = dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, entry.entry_id),
            entry.entry_id,
        )
        assert device is not None

        triggers = await async_get_device_automations(
            hass,
            DeviceAutomationType.TRIGGER,
            device.id,
        )
        domain_triggers = [item for item in triggers if item[CONF_DOMAIN] == DOMAIN]
        assert domain_triggers == [
            {
                CONF_PLATFORM: "device",
                CONF_DOMAIN: DOMAIN,
                CONF_DEVICE_ID: device.id,
                CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
                "metadata": {},
            }
        ]

        capabilities = await async_get_device_automation_capabilities(
            hass,
            DeviceAutomationType.TRIGGER,
            {
                CONF_PLATFORM: "device",
                CONF_DOMAIN: DOMAIN,
                CONF_DEVICE_ID: device.id,
                CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
            },
        )
        extra_fields = capabilities["extra_fields"]
        assert len(extra_fields) == 1
        field = extra_fields[0]
        assert field["name"] == CONF_TASK_IDS
        assert field["selector"]["select"]["multiple"] is True
        assert field["selector"]["select"]["custom_value"] is True
        assert field["selector"]["select"]["options"] == [
            {"value": "101", "label": "TS 4531"},
            {"value": "102", "label": "HV 4571"},
        ]

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_device_trigger_filters_by_task_ids_and_names(
    hass: HomeAssistant,
) -> None:
    """Automation triggers filter incidents by selected vehicle/task IDs or names."""
    entry_a = _create_mock_entry(
        group_id=10,
        membership_id=1001,
        station_name="0123 — Kazerne Centrum",
    )
    entry_b = _create_mock_entry(
        group_id=20,
        membership_id=1002,
        station_name="0456 — Kazerne Noord",
    )
    entry_a.add_to_hass(hass)
    entry_b.add_to_hass(hass)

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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        device_a = dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, entry_a.entry_id),
            entry_a.entry_id,
        )
        assert device_a is not None

        assert await async_setup_component(
            hass,
            automation.DOMAIN,
            {
                automation.DOMAIN: [
                    {
                        "alias": "All Station A Alerts",
                        "trigger": {
                            CONF_PLATFORM: "device",
                            CONF_DOMAIN: DOMAIN,
                            CONF_DEVICE_ID: device_a.id,
                            CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
                        },
                        "action": {
                            "event": "test_triggered",
                            "event_data": {
                                "rule": "all",
                                "incident_id": "{{ trigger.incident_id }}",
                                "task_names": "{{ trigger.task_names }}",
                            },
                        },
                    },
                    {
                        "alias": "HV Only",
                        "trigger": {
                            CONF_PLATFORM: "device",
                            CONF_DOMAIN: DOMAIN,
                            CONF_DEVICE_ID: device_a.id,
                            CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
                            CONF_TASK_IDS: ["102"],
                        },
                        "action": {
                            "event": "test_triggered",
                            "event_data": {
                                "rule": "hv_only",
                                "incident_id": "{{ trigger.incident_id }}",
                            },
                        },
                    },
                    {
                        "alias": "TS By Custom Name",
                        "trigger": {
                            CONF_PLATFORM: "device",
                            CONF_DOMAIN: DOMAIN,
                            CONF_DEVICE_ID: device_a.id,
                            CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
                            CONF_TASK_IDS: ["ts 4531"],
                        },
                        "action": {
                            "event": "test_triggered",
                            "event_data": {
                                "rule": "ts_by_name",
                                "incident_id": "{{ trigger.incident_id }}",
                            },
                        },
                    },
                ]
            },
        )
        await hass.async_block_till_done()

        fired: list[Event] = []
        hass.bus.async_listen("test_triggered", fired.append)

        # 1. Incident involving HV 4571 (102) on Station A -> matches 'all' & 'hv_only'
        await entry_a.runtime_data.coordinator.async_handle_ws_incident(
            {**SAMPLE_NEW_WS_INCIDENT, "id": 9801, "groups": [10], "task_ids": [102]}
        )
        await hass.async_block_till_done()

        rules_1 = {ev.data["rule"]: ev.data for ev in fired}
        assert set(rules_1) == {"all", "hv_only"}
        assert str(rules_1["all"]["incident_id"]) == "9801"
        assert rules_1["all"]["task_names"] == ["HV 4571"]

        fired.clear()

        # 2. Incident involving TS 4531 (101) & Admin (103) -> matches 'ts_by_name'
        await entry_a.runtime_data.coordinator.async_handle_ws_incident(
            {
                **SAMPLE_NEW_WS_INCIDENT,
                "id": 9802,
                "groups": [10],
                "task_ids": [101, 103],
            }
        )
        await hass.async_block_till_done()

        rules_2 = {ev.data["rule"]: ev.data for ev in fired}
        assert set(rules_2) == {"all", "ts_by_name"}

        fired.clear()

        # 3. Incident on Station B (even with task 102) must NOT fire Station A rules
        await entry_b.runtime_data.coordinator.async_handle_ws_incident(
            {
                **SAMPLE_NEW_WS_INCIDENT,
                "id": 9803,
                "groups": [20],
                "task_ids": [201, 102],
            }
        )
        await hass.async_block_till_done()
        assert fired == []

        assert await hass.config_entries.async_unload(entry_a.entry_id)
        assert await hass.config_entries.async_unload(entry_b.entry_id)


async def test_coordinator_survives_task_endpoint_failure(
    hass: HomeAssistant,
) -> None:
    """Coordinator setup succeeds even if GET /tasks raises an API error."""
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
    ):
        client = _configure_mock_client(mock_client_cls)
        client.async_get_tasks.side_effect = (
            BrandweerroosterApiClientCommunicationError("tasks endpoint unavailable")
        )
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.runtime_data.coordinator.data is not None
        assert entry.runtime_data.coordinator.data.tasks == {}
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_device_trigger_edge_cases(hass: HomeAssistant) -> None:
    """Device trigger helpers handle missing devices, empty data, and bad IDs."""
    from custom_components.brandweerrooster.device_trigger import (  # noqa: PLC0415
        _event_matches_tasks,
        _get_station_tasks,
        _parse_task_filters,
        _resolve_entry_id_for_device,
        async_attach_trigger,
        async_get_triggers,
    )

    assert _resolve_entry_id_for_device(hass, "nonexistent") is None
    assert _get_station_tasks(hass, "nonexistent") == []
    assert await async_get_triggers(hass, "nonexistent") == []

    with pytest.raises(InvalidDeviceAutomationConfig):
        await async_attach_trigger(
            hass,
            {
                CONF_PLATFORM: "device",
                CONF_DOMAIN: DOMAIN,
                CONF_DEVICE_ID: "nonexistent",
                CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
            },
            AsyncMock(),
            {"trigger_data": {}, "variables": {}},  # type: ignore[typeddict-item]
        )

    # Device with no DOMAIN identifier falls back to config_entries
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    other_entry = MockConfigEntry(domain="other", data={})
    other_entry.add_to_hass(hass)
    dev_reg = dr.async_get(hass)
    fallback_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("other_domain", "abc")},
    )
    assert _resolve_entry_id_for_device(hass, fallback_dev.id) == entry.entry_id
    # Entry without runtime_data returns []
    assert _get_station_tasks(hass, fallback_dev.id) == []

    # Entry with runtime_data.coordinator.data is None returns []
    entry.runtime_data = MagicMock()
    entry.runtime_data.coordinator.data = None
    assert _get_station_tasks(hass, fallback_dev.id) == []

    # Device bound only to non-DOMAIN entry returns None
    non_domain_dev = dev_reg.async_get_or_create(
        config_entry_id=other_entry.entry_id,
        identifiers={("other", "xyz")},
    )
    assert _resolve_entry_id_for_device(hass, non_domain_dev.id) is None

    # Filter parsing & event matching ignore blanks, booleans, and invalid values
    ids, names = _parse_task_filters([" ", "101", "TS 4531"])
    assert ids == frozenset({101})
    assert names == frozenset({"ts 4531"})
    assert (
        _event_matches_tasks(
            {"task_ids": [True, "bad", None, 202], "task_names": ["  "]},
            ids,
            names,
        )
        is False
    )
    assert _event_matches_tasks({"task_ids": [101]}, ids, names) is True
