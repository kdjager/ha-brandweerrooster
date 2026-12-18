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
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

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
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    return client


async def test_availability_sensor_setup_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Setting up entry registers device/entity and exposes availability state."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
    ):
        _configure_mock_client(mock_client_cls)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.LOADED

        entity_registry = er.async_get(hass)
        entity_entries = er.async_entries_for_config_entry(
            entity_registry, entry.entry_id
        )
        assert len(entity_entries) == 1
        entity_entry = entity_entries[0]
        assert entity_entry.unique_id == f"{entry.entry_id}_availability"

        device_registry = dr.async_get(hass)
        device_entry = device_registry.async_get_device(
            identifiers={(DOMAIN, entry.entry_id)}
        )
        assert device_entry is not None
        assert device_entry.name == "Brandweerrooster (0123 — Kazerne Centrum)"
        assert device_entry.manufacturer == "Brandweerrooster"
        assert device_entry.model == "Brandweerrooster API"

        state = hass.states.get(entity_entry.entity_id)
        assert state is not None
        assert state.state == AVAILABILITY_AVAILABLE
        assert state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.ENUM
        assert state.attributes[ATTR_OPTIONS] == [
            AVAILABILITY_AVAILABLE,
            AVAILABILITY_UNAVAILABLE,
        ]
        assert state.attributes[ATTR_ATTRIBUTION] == ATTRIBUTION
        assert state.attributes["start_time"] == "2026-06-15T08:00:00+02:00"
        assert state.attributes["end_time"] == "2026-06-15T18:00:00+02:00"
        assert state.attributes["schedule_type"] == "standby_duty"
        assert state.attributes["standby_duty"] is True
        assert state.attributes["assigned_function_ids"] == [1, 3]
        assert state.attributes["next_change"] == "2026-06-15T18:00:00+02:00"
        assert state.attributes["station_name"] == "Kazerne Centrum"


async def test_availability_sensor_updates_and_unload(
    hass: HomeAssistant,
) -> None:
    """Sensor reflects schedule updates, coordinator errors, and clean unload."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
    ):
        client = _configure_mock_client(mock_client_cls)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        entity_entry = er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )[0]

        client.async_get_membership_schedule.return_value = []
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        updated_state = hass.states.get(entity_entry.entity_id)
        assert updated_state is not None
        assert updated_state.state == AVAILABILITY_UNAVAILABLE
        assert updated_state.attributes["next_change"] is None

        client.async_get_membership_schedule.side_effect = (
            BrandweerroosterApiClientCommunicationError("network down")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        failed_state = hass.states.get(entity_entry.entity_id)
        assert failed_state is not None
        assert failed_state.state == STATE_UNAVAILABLE

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
