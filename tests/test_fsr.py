# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for FireServiceRota (FSR) multi-host support."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DEFAULT_HOST,
    DOMAIN,
    HOST_BRANDWEERROOSTER,
    HOST_FIRESERVICEROTA,
    build_api_url,
    build_base_url,
    build_oauth_token_url,
    build_ws_url,
    normalize_host,
    resolve_service_name,
)
from custom_components.brandweerrooster.coordinator import normalize_media_url
from custom_components.brandweerrooster.websocket import (
    BrandweerroosterIncidentWebsocket,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def test_host_normalization_and_url_builders() -> None:
    """Host helpers normalize input, build FSR/NL URLs, and pick service name."""
    assert normalize_host(None) == DEFAULT_HOST
    assert normalize_host("   ") == DEFAULT_HOST
    assert (
        normalize_host("  https://www.fireservicerota.co.uk/apidocs/ ")
        == HOST_FIRESERVICEROTA
    )
    assert normalize_host("wss://www.brandweerrooster.nl/cable") == (
        HOST_BRANDWEERROOSTER
    )

    assert resolve_service_name(HOST_BRANDWEERROOSTER) == "Brandweerrooster"
    assert resolve_service_name(HOST_FIRESERVICEROTA) == "FireServiceRota"
    assert resolve_service_name(None) == "Brandweerrooster"

    assert build_base_url(HOST_FIRESERVICEROTA) == "https://www.fireservicerota.co.uk"
    assert (
        build_api_url(HOST_FIRESERVICEROTA)
        == "https://www.fireservicerota.co.uk/api/v2"
    )
    assert (
        build_oauth_token_url(HOST_FIRESERVICEROTA)
        == "https://www.fireservicerota.co.uk/oauth/token"
    )
    assert build_ws_url(HOST_FIRESERVICEROTA) == (
        "wss://www.fireservicerota.co.uk/cable"
    )
    assert (
        normalize_media_url("/tts/9001.mp3", host=HOST_FIRESERVICEROTA)
        == "https://www.fireservicerota.co.uk/tts/9001.mp3"
    )


async def test_api_client_uses_fireservicerota_endpoints() -> None:
    """API client sends OAuth and REST requests to FireServiceRota when configured."""
    oauth_response = MagicMock()
    oauth_response.status = HTTPStatus.OK
    oauth_response.json = AsyncMock(
        return_value={"access_token": "fsr-token", "refresh_token": "fsr-refresh"}
    )
    oauth_response.raise_for_status = MagicMock()

    api_response = MagicMock()
    api_response.status = HTTPStatus.OK
    api_response.json = AsyncMock(return_value=SINGLE_STATION_USER)
    api_response.raise_for_status = MagicMock()

    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(return_value=oauth_response)
    session.request = AsyncMock(return_value=api_response)

    client = BrandweerroosterApiClient(
        username="ff@fireservicerota.co.uk",
        password="secret",
        session=session,
        host=HOST_FIRESERVICEROTA,
    )
    assert client.host == HOST_FIRESERVICEROTA

    await client.async_authenticate()
    assert (
        session.post.call_args.kwargs["url"]
        == "https://www.fireservicerota.co.uk/oauth/token"
    )

    await client.async_get_current_user()
    assert (
        session.request.call_args.kwargs["url"]
        == "https://www.fireservicerota.co.uk/api/v2/users/current"
    )


async def test_websocket_connects_to_fireservicerota_host() -> None:
    """WebSocket client connects to wss://www.fireservicerota.co.uk/cable."""
    client = MagicMock()
    client.host = HOST_FIRESERVICEROTA
    client.async_get_access_token = AsyncMock(
        return_value=BrandweerroosterTokens(
            access_token="fsr-token",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ).access_token
    )

    async def _empty_stream() -> aiohttp.WSMessage:
        if False:
            yield

    fake_ws = AsyncMock()
    fake_ws.send_json = AsyncMock()
    fake_ws.close = AsyncMock()
    fake_ws.__aiter__ = MagicMock(return_value=_empty_stream())

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=fake_ws)
    ctx.__aexit__ = AsyncMock(return_value=False)

    session = MagicMock(spec=aiohttp.ClientSession)
    session.ws_connect = MagicMock(return_value=ctx)

    ws = BrandweerroosterIncidentWebsocket(
        session=session,
        client=client,
        group_id=10,
        on_incident=AsyncMock(),
        host=HOST_FIRESERVICEROTA,
    )
    await ws._async_run_connection("fsr-token")

    assert (
        session.ws_connect.call_args.args[0]
        == "wss://www.fireservicerota.co.uk/cable?access_token=fsr-token"
    )


async def test_fsr_integration_setup_device_info_and_media_urls(
    hass: HomeAssistant,
) -> None:
    """Full setup with FSR host passes host through and brands device as FSR."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Station UK",
        unique_id=f"{HOST_FIRESERVICEROTA}_42_10",
        data={
            CONF_HOST: HOST_FIRESERVICEROTA,
            CONF_USERNAME: "ff@fireservicerota.co.uk",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Station UK",
        },
    )
    entry.add_to_hass(hass)

    relative_tts_incident = {
        **SAMPLE_INCIDENTS[0],
        "message_to_speech_url": "/tts/uk_9001.mp3",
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
    ):
        client = mock_client_cls.return_value
        client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
        client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
        client.async_get_group = AsyncMock(return_value=SAMPLE_GROUPS[0])
        client.async_get_membership_schedule = AsyncMock(
            return_value={"intervals": SAMPLE_SCHEDULE}
        )
        client.async_get_incidents = AsyncMock(return_value=[relative_tts_incident])
        client.async_get_tasks = AsyncMock(return_value=[])
        client.async_get_standby_duty_functions = AsyncMock(return_value=[])
        client.async_get_availability_codes = AsyncMock(return_value=[])
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert mock_client_cls.call_args.kwargs["host"] == HOST_FIRESERVICEROTA
        assert mock_ws_cls.call_args.kwargs["host"] == HOST_FIRESERVICEROTA

        device = dr.async_get(hass).async_get_device_by_identifier(
            (DOMAIN, entry.entry_id),
            entry.entry_id,
        )
        assert device is not None
        assert device.name == "FireServiceRota (Station UK)"
        assert device.manufacturer == "FireServiceRota"
        assert device.configuration_url == "https://www.fireservicerota.co.uk"

        by_key = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
        }
        incident_state = hass.states.get(by_key["latest_incident"])
        assert incident_state is not None
        assert incident_state.attributes["message_to_speech_url"] == (
            "https://www.fireservicerota.co.uk/tts/uk_9001.mp3"
        )
        assert incident_state.attributes["attribution"] == (
            "Data provided by FireServiceRota"
        )
