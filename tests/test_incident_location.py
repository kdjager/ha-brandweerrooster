# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for incident location & GPS attributes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
)
from custom_components.brandweerrooster.coordinator import parse_incident

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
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


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client instance with happy-path responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(
        return_value=[
            {
                **SAMPLE_GROUPS[0],
                "coordinates": {"latitude": 52.3070, "longitude": 5.0400},
            },
            *SAMPLE_GROUPS[1:],
        ]
    )
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_incident = AsyncMock(return_value=SAMPLE_NEW_WS_INCIDENT)
    return client


# ---------------------------------------------------------------------------
# Unit tests: API & location/GPS parsing
# ---------------------------------------------------------------------------


async def test_api_client_get_incident() -> None:
    """async_get_incident calls GET /incidents/{id} and returns parsed JSON."""
    ok_response = MagicMock()
    ok_response.status = HTTPStatus.OK
    ok_response.json = AsyncMock(return_value=SAMPLE_NEW_WS_INCIDENT)

    session = MagicMock()
    session.request = AsyncMock(return_value=ok_response)

    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=session,
        tokens=BrandweerroosterTokens(
            access_token="tok",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
    )

    result = await client.async_get_incident(9002)
    assert result == SAMPLE_NEW_WS_INCIDENT
    call_kwargs = session.request.call_args.kwargs
    assert call_kwargs["method"] == "GET"
    assert call_kwargs["url"].endswith("/incidents/9002")


def test_parse_incident_full_address_and_station_distance() -> None:
    """parse_incident extracts full address fields, maps_url, and distance."""
    raw = {
        **SAMPLE_NEW_WS_INCIDENT,
        "address": {
            "address_line1": "Dorpsstraat 5",
            "address_line2": "Bedrijventerrein",
            "street_name": "Dorpsstraat",
            "house_number": "5",
            "postcode": "1381 AC",
            "city": "Weesp",
            "state": "Noord-Holland",
            "country": "Nederland",
            "latitude": 52.3081,
            "longitude": 5.0444,
        },
    }
    station = {"id": 10, "coordinates": {"latitude": 52.3070, "longitude": 5.0400}}

    parsed = parse_incident(raw, station=station)
    assert parsed is not None
    assert parsed.address_line1 == "Dorpsstraat 5"
    assert parsed.address_line2 == "Bedrijventerrein"
    assert parsed.address_state == "Noord-Holland"
    assert parsed.country == "Nederland"
    assert parsed.formatted_address == "Dorpsstraat 5, Bedrijventerrein, 1381 AC Weesp"
    assert parsed.latitude == 52.3081
    assert parsed.longitude == 5.0444
    assert (
        parsed.maps_url
        == "https://www.google.com/maps/search/?api=1&query=52.3081,5.0444"
    )
    assert parsed.distance_from_station_km is not None
    assert 0.2 <= parsed.distance_from_station_km <= 0.5


def test_parse_incident_coordinate_fallbacks_and_validation() -> None:
    """Coordinates extract from location/coordinates and reject invalid ranges."""
    from_str = parse_incident(
        {"id": 1, "type": "incident_alert", "location": "52.3075, 5.0412"}
    )
    assert from_str is not None
    assert (from_str.latitude, from_str.longitude) == (52.3075, 5.0412)
    assert from_str.formatted_address is None

    from_dict = parse_incident(
        {"id": 2, "type": "incident_alert", "location": {"lat": 52.1, "lng": 5.2}}
    )
    assert from_dict is not None
    assert (from_dict.latitude, from_dict.longitude) == (52.1, 5.2)
    assert from_dict.location == "52.1, 5.2"

    from_list = parse_incident(
        {"id": 3, "type": "incident_alert", "location": [52.2, 5.3]}
    )
    assert from_list is not None
    assert (from_list.latitude, from_list.longitude) == (52.2, 5.3)

    from_coords_obj = parse_incident(
        {
            "id": 4,
            "type": "incident_alert",
            "coordinates": {"latitude": 52.4, "longitude": 5.4},
            "location": "Kerkstraat 12 Weesp",
        }
    )
    assert from_coords_obj is not None
    assert (from_coords_obj.latitude, from_coords_obj.longitude) == (52.4, 5.4)
    assert from_coords_obj.formatted_address == "Kerkstraat 12 Weesp"

    invalid = parse_incident(
        {"id": 5, "type": "incident_alert", "location": "95.0, 200.0"}
    )
    assert invalid is not None
    assert invalid.latitude is None
    assert invalid.longitude is None
    assert invalid.maps_url is None


# ---------------------------------------------------------------------------
# Integration tests: WebSocket location enrichment & entity attributes
# ---------------------------------------------------------------------------


async def test_ws_incident_enriches_missing_location_via_rest(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """WS incident without GPS/address enriches via GET /incidents/{id}."""
    freezer.move_to("2026-06-15T10:06:00+00:00")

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
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        entities = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
        }
        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        ws_minimal: dict[str, Any] = {
            "id": 9002,
            "type": "incident_alert",
            "body": "P 1 BMD-02 OMS brandmelding",
            "state": "alerting",
            "prio": "prio1",
            "created_at": "2026-06-15T12:05:00+02:00",
            "can_respond_until": "2026-06-15T12:15:00+02:00",
            "groups": [10],
        }
        assert await entry.runtime_data.coordinator.async_handle_ws_incident(ws_minimal)
        await hass.async_block_till_done()

        client.async_get_incident.assert_awaited_once_with(9002)

        for entity_key in ("latest_incident", "active_alert"):
            attrs = hass.states.get(entities[entity_key]).attributes
            assert attrs["latitude"] == 52.3081
            assert attrs["longitude"] == 5.0444
            assert attrs["formatted_address"] == "Dorpsstraat 5, 1381 AC Weesp"
            assert (
                attrs["maps_url"]
                == "https://www.google.com/maps/search/?api=1&query=52.3081,5.0444"
            )
            assert attrs["distance_from_station_km"] is not None

        assert len(events) == 1
        assert events[0].data["latitude"] == 52.3081
        assert events[0].data["longitude"] == 5.0444

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_ws_incident_skips_enrichment_when_present_and_survives_error(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Enrichment is skipped when GPS+address exist and falls back on REST error."""
    freezer.move_to("2026-06-15T10:06:00+00:00")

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
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        # Already has latitude, longitude, formatted_address -> no REST call
        assert await entry.runtime_data.coordinator.async_handle_ws_incident(
            SAMPLE_NEW_WS_INCIDENT
        )
        await hass.async_block_till_done()
        client.async_get_incident.assert_not_awaited()
        assert len(events) == 1

        # Missing GPS + enrichment fails -> incident still fires event cleanly
        client.async_get_incident.side_effect = (
            BrandweerroosterApiClientCommunicationError("timeout")
        )
        partial_ws = {
            "id": 9099,
            "type": "incident_alert",
            "body": "P 1 Brand zonder adres",
            "state": "alerting",
            "created_at": "2026-06-15T12:06:00+02:00",
            "can_respond_until": "2026-06-15T12:16:00+02:00",
            "groups": [10],
        }
        assert await entry.runtime_data.coordinator.async_handle_ws_incident(partial_ws)
        await hass.async_block_till_done()

        assert len(events) == 2
        assert events[1].data["incident_id"] == 9099
        assert events[1].data["latitude"] is None

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_api_client_get_group() -> None:
    """async_get_group calls GET /groups/{id} and returns parsed JSON."""
    payload = {
        "id": 5586,
        "name": "Demo Kimi",
        "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
    }
    ok_response = MagicMock()
    ok_response.status = HTTPStatus.OK
    ok_response.json = AsyncMock(return_value=payload)

    session = MagicMock()
    session.request = AsyncMock(return_value=ok_response)

    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=session,
        tokens=BrandweerroosterTokens(
            access_token="tok",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
    )

    result = await client.async_get_group(5586)
    assert result == payload
    call_kwargs = session.request.call_args.kwargs
    assert call_kwargs["method"] == "GET"
    assert call_kwargs["url"].endswith("/groups/5586")


async def test_station_location_sensor_enriches_via_group_endpoint_and_survives_error(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Coordinator fetches /groups/{id} for station coordinates and survives errors."""
    freezer.move_to("2026-06-15T10:06:00+00:00")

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
        # Simulate /groups omitting coordinates while /groups/10 returns them
        client.async_get_groups.return_value = SAMPLE_GROUPS
        client.async_get_group = AsyncMock(
            return_value={
                **SAMPLE_GROUPS[0],
                "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
            }
        )
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        client.async_get_group.assert_awaited_once_with(10)

        entities = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
        }
        station_state = hass.states.get(entities["station_location"])
        assert station_state is not None
        assert station_state.attributes["latitude"] == 52.3026675
        assert station_state.attributes["longitude"] == 5.0448121

        latest_state = hass.states.get(entities["latest_incident"])
        assert latest_state is not None
        assert latest_state.attributes["distance_from_station_km"] is not None

        # Verify soft fallback when /groups/{id} raises an error
        client.async_get_group.side_effect = (
            BrandweerroosterApiClientCommunicationError("group lookup failed")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert entry.runtime_data.coordinator.data is not None

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
