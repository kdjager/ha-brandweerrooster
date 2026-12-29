# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for the Brandweerrooster event platform."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.event import ATTR_EVENT_TYPE, ATTR_EVENT_TYPES
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, STATE_UNKNOWN
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
)
from custom_components.brandweerrooster.event import (
    EVENT_TYPE_INCIDENT_ALERT,
    INCIDENT_EVENT_TYPES,
    _resolve_event_type,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FROZEN_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)


def _create_mock_entry(
    *,
    group_id: int = 10,
    station_name: str = "Kazerne Centrum",
) -> MockConfigEntry:
    """Build a test config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=station_name,
        unique_id=f"42_{group_id}",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: group_id,
            CONF_STATION_NAME: station_name,
        },
    )


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client for integration setup."""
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
    client.async_get_incident = AsyncMock(return_value=SAMPLE_NEW_WS_INCIDENT)
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    client.async_get_skills = AsyncMock(return_value=[])
    client.async_get_announcements = AsyncMock(return_value=[])
    client.async_get_availability_requirements = AsyncMock(return_value=[])
    client.async_get_memberships = AsyncMock(return_value=[])
    client.async_get_users = AsyncMock(return_value=[])
    return client


@pytest.mark.parametrize(
    ("raw_prio", "expected"),
    [
        ("prio1", "prio1"),
        (" PRIO2 ", "prio2"),
        ("Prio3", "prio3"),
        ("unknown", EVENT_TYPE_INCIDENT_ALERT),
        (None, EVENT_TYPE_INCIDENT_ALERT),
        (123, EVENT_TYPE_INCIDENT_ALERT),
    ],
)
def test_resolve_event_type(raw_prio: Any, expected: str) -> None:
    """_resolve_event_type normalizes known priorities and falls back safely."""
    assert _resolve_event_type(raw_prio) == expected


async def test_incident_event_entity_records_matching_alerts_and_ignores_others(
    hass: HomeAssistant,
) -> None:
    """Event entity records own station alerts without entry_id and ignores others."""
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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entity_id = ent_reg.async_get_entity_id(
            "event", DOMAIN, f"{entry.entry_id}_incident_alert"
        )
        assert entity_id is not None

        initial_state = hass.states.get(entity_id)
        assert initial_state is not None
        assert initial_state.state == STATE_UNKNOWN
        assert initial_state.attributes[ATTR_EVENT_TYPES] == list(INCIDENT_EVENT_TYPES)

        # Event belonging to another entry must be ignored.
        hass.bus.async_fire(
            EVENT_INCIDENT,
            {"entry_id": "other-entry", "incident_id": 1111, "prio": "prio2"},
        )
        await hass.async_block_till_done()
        still_unknown = hass.states.get(entity_id)
        assert still_unknown is not None
        assert still_unknown.state == STATE_UNKNOWN

        # WebSocket incident for this station triggers the event entity.
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            SAMPLE_NEW_WS_INCIDENT
        )
        await hass.async_block_till_done()

        triggered = hass.states.get(entity_id)
        assert triggered is not None
        assert triggered.state != STATE_UNKNOWN
        assert triggered.attributes[ATTR_EVENT_TYPE] == "prio1"
        assert triggered.attributes["incident_id"] == 9002
        assert triggered.attributes["body"] == SAMPLE_NEW_WS_INCIDENT["body"]
        assert "entry_id" not in triggered.attributes

        # Unknown priority falls back to incident_alert.
        hass.bus.async_fire(
            EVENT_INCIDENT,
            {"entry_id": entry.entry_id, "incident_id": 9999, "prio": "special"},
        )
        await hass.async_block_till_done()
        fallback_state = hass.states.get(entity_id)
        assert fallback_state is not None
        assert fallback_state.attributes[ATTR_EVENT_TYPE] == EVENT_TYPE_INCIDENT_ALERT
        assert fallback_state.attributes["incident_id"] == 9999

        # Unload detaches bus listener cleanly.
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        hass.bus.async_fire(
            EVENT_INCIDENT,
            {"entry_id": entry.entry_id, "incident_id": 10000, "prio": "prio3"},
        )
        await hass.async_block_till_done()
        after_unload = hass.states.get(entity_id)
        assert after_unload is not None
        assert after_unload.state == "unavailable"
