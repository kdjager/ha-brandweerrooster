# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster binary sensor platform."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_ICON,
    CONF_PASSWORD,
    CONF_USERNAME,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClientCommunicationError,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
)
from custom_components.brandweerrooster.coordinator import (
    get_incident_active_until,
    is_incident_active,
)
from custom_components.brandweerrooster.data import BrandweerroosterIncident

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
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


def _get_binary_sensor_entity_id(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    """Return the entity_id for the active_alert binary sensor."""
    entries = [
        item
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if item.domain == "binary_sensor"
    ]
    assert len(entries) == 1
    assert entries[0].unique_id == f"{entry.entry_id}_active_alert"
    return entries[0].entity_id


# ---------------------------------------------------------------------------
# Pure helper tests
# ---------------------------------------------------------------------------


def test_incident_active_window_helpers() -> None:
    """Active window respects can_respond_until, state, and fallback window."""
    now = datetime(2026, 6, 15, 10, 5, 0, tzinfo=UTC)

    assert is_incident_active(None, now) is False

    active = BrandweerroosterIncident(
        incident_id=1,
        incident_type="incident_alert",
        state="alerting",
        can_respond_until="2026-06-15T10:15:00+00:00",
    )
    assert get_incident_active_until(active) == datetime(
        2026, 6, 15, 10, 15, 0, tzinfo=UTC
    )
    assert is_incident_active(active, now) is True
    assert is_incident_active(active, datetime(2026, 6, 15, 10, 15, 0, tzinfo=UTC)) is (
        False
    )

    finished = BrandweerroosterIncident(
        incident_id=2,
        incident_type="incident_alert",
        state="finished",
        can_respond_until="2026-06-15T10:15:00+00:00",
    )
    assert get_incident_active_until(finished) is None
    assert is_incident_active(finished, now) is False

    failed = BrandweerroosterIncident(
        incident_id=3,
        incident_type="incident_alert",
        state="failed",
        can_respond_until="2026-06-15T10:15:00+00:00",
    )
    assert is_incident_active(failed, now) is False

    fallback = BrandweerroosterIncident(
        incident_id=4,
        incident_type="incident_alert",
        state="alerting",
        created_at="2026-06-15T10:00:00+00:00",
    )
    assert get_incident_active_until(fallback) == datetime(
        2026, 6, 15, 10, 10, 0, tzinfo=UTC
    )
    assert is_incident_active(fallback, now) is True


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


async def test_active_alert_ws_lifecycle_and_auto_expiry(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Binary sensor turns on for WS alert and off automatically at expiry."""
    # 12:00 +02:00 (past incident 9001 expired at 10:25 +02:00)
    freezer.move_to("2026-06-15T10:00:00+00:00")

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

        entity_id = _get_binary_sensor_entity_id(hass, entry)
        initial_state = hass.states.get(entity_id)
        assert initial_state is not None
        assert initial_state.state == STATE_OFF
        assert initial_state.attributes[ATTR_ICON] == "mdi:alarm-light-outline"
        assert "incident_id" not in initial_state.attributes

        # Push active WS alert (can_respond_until = 12:15 +02:00 = 10:15 UTC)
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            SAMPLE_NEW_WS_INCIDENT
        )
        await hass.async_block_till_done()

        active_state = hass.states.get(entity_id)
        assert active_state is not None
        assert active_state.state == STATE_ON
        assert active_state.attributes[ATTR_ICON] == "mdi:alarm-light"
        assert active_state.attributes["incident_id"] == 9002
        assert active_state.attributes["prio"] == "prio1"
        assert active_state.attributes["body"] == SAMPLE_NEW_WS_INCIDENT["body"]
        assert (
            active_state.attributes["can_respond_until"] == "2026-06-15T12:15:00+02:00"
        )
        assert (
            active_state.attributes["formatted_address"]
            == "Dorpsstraat 5, 1381 AC Weesp"
        )

        # Advance time to can_respond_until -> timer fires and turns binary sensor off
        expiry = datetime(2026, 6, 15, 10, 15, 0, tzinfo=UTC)
        freezer.move_to(expiry)
        async_fire_time_changed(hass, expiry)
        await hass.async_block_till_done()

        expired_state = hass.states.get(entity_id)
        assert expired_state is not None
        assert expired_state.state == STATE_OFF
        assert expired_state.attributes[ATTR_ICON] == "mdi:alarm-light-outline"
        assert "incident_id" not in expired_state.attributes

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_active_alert_early_finish_unavailable_and_unload(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Binary sensor clears on finished state, handles errors, and unloads cleanly."""
    freezer.move_to("2026-06-15T10:06:00+00:00")  # 12:06 +02:00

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
        client.async_get_incidents = AsyncMock(return_value=[SAMPLE_NEW_WS_INCIDENT])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        entity_id = _get_binary_sensor_entity_id(hass, entry)
        assert hass.states.get(entity_id).state == STATE_ON

        # REST poll reports incident finished before can_respond_until
        finished_incident = {**SAMPLE_NEW_WS_INCIDENT, "state": "finished"}
        client.async_get_incidents.return_value = [finished_incident]
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        assert hass.states.get(entity_id).state == STATE_OFF

        # Coordinator error marks binary sensor unavailable
        client.async_get_incidents.side_effect = (
            BrandweerroosterApiClientCommunicationError("timeout")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

        # Unload cleanly even after re-arming timer
        client.async_get_incidents.side_effect = None
        client.async_get_incidents.return_value = [
            {
                **SAMPLE_NEW_WS_INCIDENT,
                "id": 9009,
                "created_at": (
                    datetime(2026, 6, 15, 10, 6, 0, tzinfo=UTC) + timedelta(seconds=1)
                ).isoformat(),
            }
        ]
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == STATE_ON

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED


def test_binary_sensor_none_data_and_default_icon() -> None:
    """Binary sensor handles coordinator.data=None and falls back to default icon."""
    from custom_components.brandweerrooster.binary_sensor import (  # noqa: PLC0415
        BINARY_SENSOR_DESCRIPTIONS,
        BrandweerroosterBinarySensor,
    )

    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "e1"
    coordinator.config_entry.title = "Weesp"
    coordinator.config_entry.data = {CONF_GROUP_ID: 10}
    coordinator.data = None

    sensor = BrandweerroosterBinarySensor(coordinator, BINARY_SENSOR_DESCRIPTIONS[0])
    assert sensor._get_refresh_expiry() is None
    assert sensor.is_on is None
    assert sensor.extra_state_attributes is None
    assert sensor.icon == BINARY_SENSOR_DESCRIPTIONS[0].icon
