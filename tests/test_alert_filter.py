# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for configurable alert filtering."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.const import (
    ALERT_FILTER_ALERTED_ONLY,
    ALERT_FILTER_ALL,
    CONF_ALERT_FILTER,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
)
from custom_components.brandweerrooster.coordinator import (
    parse_incident,
    resolve_latest_incident,
    resolve_scan_interval,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant

FROZEN_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)  # 12:00 +02:00


def _create_mock_entry(
    *,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry with optional options."""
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
        options=options or {},
    )


def _configure_mock_client(
    mock_client_cls: MagicMock,
    *,
    incidents: list[dict[str, Any]] | None = None,
) -> MagicMock:
    """Configure mocked API client with default responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(
        return_value=SAMPLE_INCIDENTS if incidents is None else incidents
    )
    client.async_get_incident = AsyncMock(return_value={})
    return client


def _get_entity_id(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    key: str,
) -> str:
    """Resolve an entity ID by unique_id suffix."""
    target_uid = f"{entry.entry_id}_{key}"
    for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if item.unique_id == target_uid:
            return item.entity_id
    raise AssertionError(target_uid)


# ---------------------------------------------------------------------------
# Unit tests: incident response alerting detection
# ---------------------------------------------------------------------------


def test_parse_incident_extracts_user_alerted_status() -> None:
    """parse_incident detects whether the user was specifically alerted."""
    base = {**SAMPLE_NEW_WS_INCIDENT, "id": 9101}

    with_alerted_at = parse_incident(
        {
            **base,
            "incident_responses": [
                {
                    "id": 1,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "not_sent",
                    "alerted_at": "2026-06-15T12:05:01+02:00",
                }
            ],
        },
        membership_id=1001,
        user_id=42,
    )
    assert with_alerted_at is not None
    assert with_alerted_at.user_was_alerted is True
    assert with_alerted_at.alerted_at == "2026-06-15T12:05:01+02:00"

    for status in ("pending", "acknowledged", "rejected", "expired"):
        by_status = parse_incident(
            {
                **base,
                "incident_responses": [
                    {
                        "id": 2,
                        "membership_id": 1001,
                        "user_id": 42,
                        "status": status,
                        "alerted_at": None,
                    }
                ],
            },
            membership_id=1001,
            user_id=42,
        )
        assert by_status is not None
        assert by_status.user_was_alerted is True

    not_sent = parse_incident(
        {
            **base,
            "incident_responses": [
                {
                    "id": 3,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "not_sent",
                    "alerted_at": None,
                }
            ],
        },
        membership_id=1001,
        user_id=42,
    )
    assert not_sent is not None
    assert not_sent.user_was_alerted is False
    assert not_sent.alerted_at is None

    other_user = parse_incident(
        {
            **base,
            "incident_responses": [
                {
                    "id": 4,
                    "membership_id": 9999,
                    "user_id": 99,
                    "status": "pending",
                    "alerted_at": "2026-06-15T12:05:01+02:00",
                }
            ],
        },
        membership_id=1001,
        user_id=42,
    )
    assert other_user is not None
    assert other_user.user_was_alerted is False

    # Crew membership entry matching user_id takes priority over non-alerted station row
    crew_alerted = parse_incident(
        {
            **base,
            "incident_responses": [
                {
                    "id": 5,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "not_sent",
                    "alerted_at": None,
                },
                {
                    "id": 6,
                    "membership_id": 2002,
                    "user_id": 42,
                    "status": "pending",
                    "alerted_at": "2026-06-15T12:05:05+02:00",
                },
            ],
        },
        membership_id=1001,
        user_id=42,
    )
    assert crew_alerted is not None
    assert crew_alerted.user_was_alerted is True
    assert crew_alerted.my_response_status == "pending"
    assert crew_alerted.alerted_at == "2026-06-15T12:05:05+02:00"


# ---------------------------------------------------------------------------
# Options flow tests
# ---------------------------------------------------------------------------


async def test_options_flow_updates_alert_filter_and_reloads(
    hass: HomeAssistant,
) -> None:
    """Users can update options via options flow and entry reloads cleanly."""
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
        assert entry.state is ConfigEntryState.LOADED
        assert entry.runtime_data.coordinator.alert_filter == ALERT_FILTER_ALL
        assert entry.runtime_data.coordinator.update_interval == timedelta(minutes=5)

        # Open options flow -> defaults are all_station_alerts and 5 minutes
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "init"

        result2 = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={
                CONF_ALERT_FILTER: ALERT_FILTER_ALERTED_ONLY,
                CONF_SCAN_INTERVAL: 15.0,
            },
        )
        await hass.async_block_till_done()

        assert result2["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options == {
            CONF_ALERT_FILTER: ALERT_FILTER_ALERTED_ONLY,
            CONF_SCAN_INTERVAL: 15,
        }
        assert entry.state is ConfigEntryState.LOADED
        assert entry.runtime_data.coordinator.alert_filter == ALERT_FILTER_ALERTED_ONLY
        assert entry.runtime_data.coordinator.update_interval == timedelta(minutes=15)

        # Re-open options flow and switch back to defaults
        result3 = await hass.config_entries.options.async_init(entry.entry_id)
        assert result3["type"] is FlowResultType.FORM
        result4 = await hass.config_entries.options.async_configure(
            result3["flow_id"],
            user_input={
                CONF_ALERT_FILTER: ALERT_FILTER_ALL,
                CONF_SCAN_INTERVAL: 5,
            },
        )
        await hass.async_block_till_done()
        assert result4["type"] is FlowResultType.CREATE_ENTRY
        assert entry.options == {
            CONF_ALERT_FILTER: ALERT_FILTER_ALL,
            CONF_SCAN_INTERVAL: 5,
        }
        assert entry.runtime_data.coordinator.alert_filter == ALERT_FILTER_ALL
        assert entry.runtime_data.coordinator.update_interval == timedelta(minutes=5)


def test_resolve_scan_interval_bounds_and_defaults() -> None:
    """resolve_scan_interval validates, clamps (1-60m), and defaults safely."""
    assert resolve_scan_interval({}) == timedelta(minutes=5)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: 10}) == timedelta(minutes=10)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: 12.0}) == timedelta(minutes=12)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: 0}) == timedelta(minutes=1)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: 120}) == timedelta(minutes=60)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: "bad"}) == timedelta(minutes=5)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: None}) == timedelta(minutes=5)
    assert resolve_scan_interval({CONF_SCAN_INTERVAL: True}) == timedelta(minutes=5)


# ---------------------------------------------------------------------------
# Polling & WebSocket filtering tests
# ---------------------------------------------------------------------------


def test_resolve_latest_incident_respects_alert_filter() -> None:
    """resolve_latest_incident filters out unalerted incidents in alerted_only mode."""
    older_alerted = {
        **SAMPLE_INCIDENTS[0],
        "id": 9001,
        "created_at": "2026-06-15T10:00:00+02:00",
        "incident_responses": [
            {
                "id": 1,
                "membership_id": 1001,
                "user_id": 42,
                "status": "pending",
                "alerted_at": "2026-06-15T10:00:01+02:00",
            }
        ],
    }
    newer_unalerted = {
        **SAMPLE_NEW_WS_INCIDENT,
        "id": 9002,
        "created_at": "2026-06-15T12:05:00+02:00",
        "incident_responses": [
            {
                "id": 2,
                "membership_id": 9999,
                "user_id": 99,
                "status": "pending",
                "alerted_at": "2026-06-15T12:05:01+02:00",
            }
        ],
    }

    all_mode = resolve_latest_incident(
        [older_alerted, newer_unalerted],
        station_group_ids={10},
        membership_id=1001,
        user_id=42,
        alert_filter=ALERT_FILTER_ALL,
    )
    assert all_mode is not None
    assert all_mode.incident_id == 9002

    alerted_only = resolve_latest_incident(
        [older_alerted, newer_unalerted],
        station_group_ids={10},
        membership_id=1001,
        user_id=42,
        alert_filter=ALERT_FILTER_ALERTED_ONLY,
    )
    assert alerted_only is not None
    assert alerted_only.incident_id == 9001

    none_alerted = resolve_latest_incident(
        [newer_unalerted],
        station_group_ids={10},
        membership_id=1001,
        user_id=42,
        alert_filter=ALERT_FILTER_ALERTED_ONLY,
    )
    assert none_alerted is None


async def test_ws_alerted_only_ignores_unalerted_and_allows_escalation(
    hass: HomeAssistant,
) -> None:
    """In alerted_only mode, unalerted pushes wait for escalation."""
    active_unalerted_poll = {
        **SAMPLE_INCIDENTS[0],
        "id": 9500,
        "created_at": FROZEN_NOW.isoformat(),
        "can_respond_until": (FROZEN_NOW + timedelta(minutes=10)).isoformat(),
        "incident_responses": [
            {
                "id": 10,
                "membership_id": 9999,
                "user_id": 99,
                "status": "pending",
                "alerted_at": FROZEN_NOW.isoformat(),
            }
        ],
    }
    entry = _create_mock_entry(options={CONF_ALERT_FILTER: ALERT_FILTER_ALERTED_ONLY})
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
        patch(
            "custom_components.brandweerrooster.binary_sensor.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
    ):
        client = _configure_mock_client(
            mock_client_cls, incidents=[active_unalerted_poll]
        )
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        coordinator = entry.runtime_data.coordinator
        active_alert_id = _get_entity_id(hass, entry, "active_alert")
        latest_incident_id = _get_entity_id(hass, entry, "latest_incident")

        # Polling saw active incident 9500 where user was NOT alerted -> filtered
        assert coordinator.data.latest_incident is None
        assert hass.states.get(active_alert_id).state == STATE_OFF
        assert hass.states.get(latest_incident_id).state == "unknown"

        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        # Case 1: New WS push includes responses showing user was NOT alerted -> ignored
        unalerted_ws = {
            **SAMPLE_NEW_WS_INCIDENT,
            "id": 9501,
            "incident_responses": [
                {
                    "id": 11,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "not_sent",
                    "alerted_at": None,
                }
            ],
        }
        assert await coordinator.async_handle_ws_incident(unalerted_ws) is False
        client.async_get_incident.assert_not_awaited()
        assert len(events) == 0
        assert hass.states.get(active_alert_id).state == STATE_OFF

        # Case 2: Empty incident_responses -> REST returns unalerted -> ignored
        partial_ws = {
            **SAMPLE_NEW_WS_INCIDENT,
            "id": 9502,
            "state": "alerting",
            "can_respond_until": (FROZEN_NOW + timedelta(minutes=10)).isoformat(),
            "incident_responses": [],
        }
        client.async_get_incident.return_value = {
            **partial_ws,
            "incident_responses": [
                {
                    "id": 12,
                    "membership_id": 9999,
                    "user_id": 99,
                    "status": "pending",
                    "alerted_at": FROZEN_NOW.isoformat(),
                }
            ],
        }
        assert await coordinator.async_handle_ws_incident(partial_ws) is False
        client.async_get_incident.assert_awaited_once_with(9502)
        assert len(events) == 0
        assert hass.states.get(active_alert_id).state == STATE_OFF

        # Case 3: Escalation push 2 for incident 9502 alerts user -> processed!
        client.async_get_incident.reset_mock()
        escalated_ws = {
            **partial_ws,
            "state": "alerted",
            "incident_responses": [
                {
                    "id": 13,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "pending",
                    "alerted_at": FROZEN_NOW.isoformat(),
                }
            ],
        }
        assert await coordinator.async_handle_ws_incident(escalated_ws) is True
        await hass.async_block_till_done()
        # WS already had location + address + responses -> no extra REST call needed
        client.async_get_incident.assert_not_awaited()
        assert len(events) == 1
        assert events[0].data["incident_id"] == 9502
        assert events[0].data["user_was_alerted"] is True
        assert hass.states.get(active_alert_id).state == STATE_ON
        assert hass.states.get(latest_incident_id).attributes["incident_id"] == 9502

        # Push 4 for 9502 (e.g. another user responds) is deduplicated and ignored
        assert (
            await coordinator.async_handle_ws_incident(
                {
                    **escalated_ws,
                    "incident_responses": [
                        *escalated_ws["incident_responses"],
                        {"id": 14, "membership_id": 9999, "status": "acknowledged"},
                    ],
                }
            )
            is False
        )
        assert len(events) == 1

        # Case 4: Polled active unalerted incident 9500 was NOT marked seen, so
        # subsequent escalation via WS for 9500 still triggers!
        assert (
            await coordinator.async_handle_ws_incident(
                {
                    **active_unalerted_poll,
                    "incident_responses": [
                        {
                            "id": 15,
                            "membership_id": 1001,
                            "user_id": 42,
                            "status": "pending",
                            "alerted_at": FROZEN_NOW.isoformat(),
                        }
                    ],
                }
            )
            is True
        )
        await hass.async_block_till_done()
        assert len(events) == 2

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_ws_alerted_only_enriches_once_when_rest_confirms_alerted(
    hass: HomeAssistant,
) -> None:
    """When WS omits incident_responses and REST confirms alerted, REST runs once."""
    entry = _create_mock_entry(options={CONF_ALERT_FILTER: ALERT_FILTER_ALERTED_ONLY})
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
        client = _configure_mock_client(mock_client_cls, incidents=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        minimal_ws = {
            "id": 9600,
            "type": "incident_alert",
            "body": "P 1 Brandmelding",
            "state": "alerted",
            "created_at": FROZEN_NOW.isoformat(),
            "groups": [10],
        }
        client.async_get_incident.return_value = {
            **minimal_ws,
            "address": {
                "formatted_address": "Kerkstraat 1, Weesp",
                "latitude": 52.31,
                "longitude": 5.04,
            },
            "incident_responses": [
                {
                    "id": 21,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "pending",
                    "alerted_at": FROZEN_NOW.isoformat(),
                }
            ],
        }

        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        assert (
            await entry.runtime_data.coordinator.async_handle_ws_incident(minimal_ws)
            is True
        )
        await hass.async_block_till_done()

        client.async_get_incident.assert_awaited_once_with(9600)
        assert len(events) == 1
        assert events[0].data["formatted_address"] == "Kerkstraat 1, Weesp"
        assert events[0].data["user_was_alerted"] is True

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_ws_all_station_alerts_still_accepts_unalerted_station_incidents(
    hass: HomeAssistant,
) -> None:
    """In default all_station_alerts mode, unalerted station alerts still trigger."""
    entry = _create_mock_entry(options={CONF_ALERT_FILTER: ALERT_FILTER_ALL})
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
        _configure_mock_client(mock_client_cls, incidents=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        unalerted_ws = {
            **SAMPLE_NEW_WS_INCIDENT,
            "id": 9700,
            "incident_responses": [
                {
                    "id": 31,
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "not_sent",
                    "alerted_at": None,
                }
            ],
        }
        assert (
            await entry.runtime_data.coordinator.async_handle_ws_incident(unalerted_ws)
            is True
        )
        assert len(events) == 1
        assert events[0].data["incident_id"] == 9700
        assert events[0].data["user_was_alerted"] is False

        assert await hass.config_entries.async_unload(entry.entry_id)
