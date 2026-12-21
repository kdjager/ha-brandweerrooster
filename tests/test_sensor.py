# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster sensor platform."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.sensor import ATTR_OPTIONS, SensorDeviceClass
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_ATTRIBUTION,
    ATTR_DEVICE_CLASS,
    CONF_PASSWORD,
    CONF_USERNAME,
    STATE_UNAVAILABLE,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClientCommunicationError,
)
from custom_components.brandweerrooster.const import (
    ATTRIBUTION,
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
)
from custom_components.brandweerrooster.sensor import MAX_STATE_LENGTH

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


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client instance with happy-path responses."""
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
    return client


async def test_sensors_setup_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Setting up entry registers device and availability + latest_incident sensors."""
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
        ws_instance = mock_ws_cls.return_value
        ws_instance.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.LOADED
        ws_instance.start.assert_called_once()

        entity_entries = [
            item
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
            if item.domain == "sensor"
        ]
        assert len(entity_entries) == 3
        by_unique_id = {item.unique_id: item for item in entity_entries}
        avail_entry = by_unique_id[f"{entry.entry_id}_availability"]
        incident_entry = by_unique_id[f"{entry.entry_id}_latest_incident"]
        station_loc_entry = by_unique_id[f"{entry.entry_id}_station_location"]

        device_entry = dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, entry.entry_id),
            entry.entry_id,
        )
        assert device_entry is not None
        assert device_entry.name == "Brandweerrooster (0123 — Kazerne Centrum)"
        assert device_entry.manufacturer == "Brandweerrooster"

        avail_state = hass.states.get(avail_entry.entity_id)
        assert avail_state is not None
        assert avail_state.state == AVAILABILITY_AVAILABLE
        assert avail_state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.ENUM
        assert avail_state.attributes[ATTR_OPTIONS] == [
            AVAILABILITY_AVAILABLE,
            AVAILABILITY_UNAVAILABLE,
        ]
        assert avail_state.attributes[ATTR_ATTRIBUTION] == ATTRIBUTION
        assert avail_state.attributes["station_name"] == "Kazerne Centrum"

        incident_state = hass.states.get(incident_entry.entity_id)
        assert incident_state is not None
        assert incident_state.state == SAMPLE_INCIDENTS[0]["body"]
        assert incident_state.attributes["incident_id"] == 9001
        assert incident_state.attributes["prio"] == "prio1"
        assert incident_state.attributes["city"] == "Weesp"

        station_loc_state = hass.states.get(station_loc_entry.entity_id)
        assert station_loc_state is not None
        assert station_loc_state.state == "Kazerne Centrum"
        assert station_loc_state.attributes["latitude"] == 52.3026675
        assert station_loc_state.attributes["longitude"] == 5.0448121
        assert station_loc_state.attributes["station_name"] == "Kazerne Centrum"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        ws_instance.async_stop.assert_awaited_once()


async def test_sensor_updates_ws_dedup_and_truncation(
    hass: HomeAssistant,
) -> None:
    """Sensors reflect WS incident once, truncate >255 chars, and handle errors."""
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
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        by_unique_id = {
            item.unique_id: item
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
        }
        avail_id = by_unique_id[f"{entry.entry_id}_availability"].entity_id
        incident_id = by_unique_id[f"{entry.entry_id}_latest_incident"].entity_id

        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        # New real-time incident with long body (> 255 chars)
        long_body = "A" * 300
        long_ws_incident = {**SAMPLE_NEW_WS_INCIDENT, "body": long_body}
        await entry.runtime_data.coordinator.async_handle_ws_incident(long_ws_incident)
        await hass.async_block_till_done()

        incident_state = hass.states.get(incident_id)
        assert incident_state is not None
        assert len(incident_state.state) == MAX_STATE_LENGTH
        assert incident_state.state.endswith("...")
        assert incident_state.attributes["body"] == long_body
        assert len(events) == 1

        # Duplicate push (attendance confirmation) leaves state & event count unchanged
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            {**long_ws_incident, "state": "alerted"}
        )
        await hass.async_block_till_done()
        assert len(events) == 1
        assert hass.states.get(incident_id).attributes["state"] == "alerting"

        # Refresh failure marks entities unavailable
        client.async_get_membership_schedule.side_effect = (
            BrandweerroosterApiClientCommunicationError("network down")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        assert hass.states.get(avail_id).state == STATE_UNAVAILABLE
        assert hass.states.get(incident_id).state == STATE_UNAVAILABLE

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED


def test_sensor_none_data_and_station_helpers() -> None:
    """Sensor classes and helpers handle missing data and above-buffer icon."""
    from custom_components.brandweerrooster.const import (  # noqa: PLC0415
        WARNING_LEVEL_ABOVE_BUFFER,
    )
    from custom_components.brandweerrooster.sensor import (  # noqa: PLC0415
        SENSOR_DESCRIPTIONS,
        BrandweerroosterRequirementSensor,
        BrandweerroosterRequirementSkillSensor,
        BrandweerroosterSensor,
        _requirement_icon,
        _station_location_value,
    )

    data = MagicMock()
    data.station = None
    assert _station_location_value(data) is None
    data.station = {"name": None}
    assert _station_location_value(data) is None
    assert _requirement_icon(WARNING_LEVEL_ABOVE_BUFFER) == "mdi:shield-check"

    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "e1"
    coordinator.config_entry.title = "Weesp"
    coordinator.config_entry.data = {CONF_GROUP_ID: 10}
    coordinator.data = None

    base = BrandweerroosterSensor(coordinator, SENSOR_DESCRIPTIONS[0])
    assert base.native_value is None
    assert base.extra_state_attributes is None

    req_sensor = BrandweerroosterRequirementSensor(coordinator, 501, "TS")
    assert req_sensor._requirement is None
    assert req_sensor.extra_state_attributes is None

    skill_sensor = BrandweerroosterRequirementSkillSensor(
        coordinator, 501, "TS", 201, "BV"
    )
    assert skill_sensor._requirement_and_skill == (None, None)
    assert skill_sensor.extra_state_attributes is None
