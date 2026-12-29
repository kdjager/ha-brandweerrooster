# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for confirming and declining incident responses."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_PASSWORD,
    CONF_USERNAME,
    STATE_UNAVAILABLE,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientValidationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    ATTR_CHANNEL,
    ATTR_INCIDENT_ID,
    ATTR_STATUS,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    RESPONSE_STATUS_ACKNOWLEDGED,
    RESPONSE_STATUS_REJECTED,
    SERVICE_RESPOND_TO_INCIDENT,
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
    from homeassistant.core import HomeAssistant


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


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client instance with happy-path responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_respond_to_incident = AsyncMock(
        return_value={"id": 77, "status": RESPONSE_STATUS_ACKNOWLEDGED}
    )
    return client


def _get_entities_by_key(
    hass: HomeAssistant,
    entry: MockConfigEntry,
) -> dict[str, str]:
    """Map entity unique_id suffix to entity_id for a config entry."""
    prefix = f"{entry.entry_id}_"
    return {
        item.unique_id.removeprefix(prefix): item.entity_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }


# ---------------------------------------------------------------------------
# Unit tests: API client & incident response parsing
# ---------------------------------------------------------------------------


async def test_api_client_respond_to_incident() -> None:
    """POST /incidents/{id}/incident_responses sends expected JSON payload."""
    ok_response = MagicMock()
    ok_response.status = HTTPStatus.CREATED
    ok_response.json = AsyncMock(
        return_value={"id": 77, "status": RESPONSE_STATUS_ACKNOWLEDGED}
    )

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

    res = await client.async_respond_to_incident(
        incident_id=9002,
        status=RESPONSE_STATUS_ACKNOWLEDGED,
        membership_id=1001,
    )
    assert res == {"id": 77, "status": RESPONSE_STATUS_ACKNOWLEDGED}
    call_kwargs = session.request.call_args.kwargs
    assert call_kwargs["method"] == "POST"
    assert call_kwargs["url"].endswith("/incidents/9002/incident_responses")
    assert call_kwargs["json"] == {
        "status": RESPONSE_STATUS_ACKNOWLEDGED,
        "channel": "home_automation",
        "membership_id": 1001,
    }


def test_parse_incident_extracts_my_response_status() -> None:
    """parse_incident extracts user's response status by membership or user ID."""
    payload = {
        **SAMPLE_NEW_WS_INCIDENT,
        "incident_responses": [
            {"membership_id": 999, "user_id": 88, "status": "rejected"},
            {"membership_id": 1001, "user_id": 42, "status": "ACKNOWLEDGED"},
        ],
    }
    parsed = parse_incident(payload, membership_id=1001, user_id=42)
    assert parsed is not None
    assert parsed.my_response_status == "acknowledged"

    fallback_parsed = parse_incident(payload, membership_id=5555, user_id=88)
    assert fallback_parsed is not None
    assert fallback_parsed.my_response_status == "rejected"


# ---------------------------------------------------------------------------
# Integration tests: Response buttons & service action
# ---------------------------------------------------------------------------


async def test_incident_response_buttons_lifecycle_and_updates(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Response buttons enable on active alert, submit status, and expire."""
    freezer.move_to("2026-06-15T10:00:00+00:00")  # past 9001 expired at 10:25 +02:00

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

        entities = _get_entities_by_key(hass, entry)
        confirm_id = entities["confirm_incident_response"]
        decline_id = entities["decline_incident_response"]
        active_alert_id = entities["active_alert"]
        latest_incident_id = entities["latest_incident"]

        # No active alert -> buttons are unavailable
        assert hass.states.get(confirm_id).state == STATE_UNAVAILABLE
        assert hass.states.get(decline_id).state == STATE_UNAVAILABLE

        # Active WS alert arrives -> buttons become available
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            SAMPLE_NEW_WS_INCIDENT
        )
        await hass.async_block_till_done()

        assert hass.states.get(confirm_id).state != STATE_UNAVAILABLE
        assert hass.states.get(decline_id).state != STATE_UNAVAILABLE

        # Press Confirm button -> posts acknowledged & updates my_response_status
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: confirm_id},
            blocking=True,
        )
        await hass.async_block_till_done()

        client.async_respond_to_incident.assert_awaited_with(
            incident_id=9002,
            status=RESPONSE_STATUS_ACKNOWLEDGED,
            membership_id=1001,
            channel="home_automation",
        )
        assert (
            hass.states.get(active_alert_id).attributes["my_response_status"]
            == RESPONSE_STATUS_ACKNOWLEDGED
        )
        assert (
            hass.states.get(latest_incident_id).attributes["my_response_status"]
            == RESPONSE_STATUS_ACKNOWLEDGED
        )

        # Press Decline button -> posts rejected & updates my_response_status
        client.async_respond_to_incident.return_value = {
            "id": 77,
            "status": RESPONSE_STATUS_REJECTED,
        }
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: decline_id},
            blocking=True,
        )
        await hass.async_block_till_done()

        assert (
            hass.states.get(active_alert_id).attributes["my_response_status"]
            == RESPONSE_STATUS_REJECTED
        )

        # Expiry -> buttons automatically become unavailable again
        expiry = datetime(2026, 6, 15, 10, 15, 0, tzinfo=UTC)
        freezer.move_to(expiry)
        async_fire_time_changed(hass, expiry)
        await hass.async_block_till_done()

        assert hass.states.get(confirm_id).state == STATE_UNAVAILABLE
        assert hass.states.get(decline_id).state == STATE_UNAVAILABLE

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_respond_to_incident_service_multi_station_and_errors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """respond_to_incident resolves station by incident_id and maps errors."""
    freezer.move_to("2026-06-15T10:00:00+00:00")

    entry_a = _create_mock_entry(group_id=10, membership_id=1001)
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
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        # No active incident and no incident_id -> ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_RESPOND_TO_INCIDENT,
                {ATTR_STATUS: "confirm"},
                blocking=True,
            )

        # Station B receives incident 9055 -> passing incident_id resolves entry_b
        station_b_incident = {**SAMPLE_NEW_WS_INCIDENT, "id": 9055, "groups": [20]}
        await entry_b.runtime_data.coordinator.async_handle_ws_incident(
            station_b_incident
        )
        await hass.async_block_till_done()

        await hass.services.async_call(
            DOMAIN,
            SERVICE_RESPOND_TO_INCIDENT,
            {
                ATTR_STATUS: "decline",
                ATTR_INCIDENT_ID: 9055,
                ATTR_CHANNEL: "smartphone_app",
            },
            blocking=True,
        )
        client.async_respond_to_incident.assert_awaited_with(
            incident_id=9055,
            status=RESPONSE_STATUS_REJECTED,
            membership_id=1002,
            channel="smartphone_app",
        )

        # Validation error (422) -> HomeAssistantError
        client.async_respond_to_incident.side_effect = (
            BrandweerroosterApiClientValidationError("Response window closed")
        )
        with pytest.raises(HomeAssistantError) as err_val:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_RESPOND_TO_INCIDENT,
                {ATTR_STATUS: RESPONSE_STATUS_ACKNOWLEDGED, ATTR_INCIDENT_ID: 9055},
                blocking=True,
            )
        assert err_val.value.translation_domain == DOMAIN
        assert err_val.value.translation_key == "api_validation_error"
        assert err_val.value.translation_placeholders == {
            "error": "Response window closed"
        }

        # Auth error -> triggers reauth and raises HomeAssistantError
        client.async_respond_to_incident.side_effect = (
            BrandweerroosterApiClientAuthenticationError("revoked")
        )
        with (
            patch.object(entry_b, "async_start_reauth") as mock_reauth,
            pytest.raises(HomeAssistantError),
        ):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_RESPOND_TO_INCIDENT,
                {ATTR_STATUS: RESPONSE_STATUS_ACKNOWLEDGED, ATTR_INCIDENT_ID: 9055},
                blocking=True,
            )
        mock_reauth.assert_called_once_with(hass)

        assert await hass.config_entries.async_unload(entry_a.entry_id)
        assert await hass.config_entries.async_unload(entry_b.entry_id)
        await hass.async_block_till_done()
