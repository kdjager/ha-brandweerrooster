# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for Brandweerrooster / FireServiceRota diagnostics download."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.diagnostics.const import REDACTED
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.const import (
    CONF_ALERT_FILTER,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    HOST_FIRESERVICEROTA,
)
from custom_components.brandweerrooster.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def test_diagnostics_redacts_secrets_and_pii(
    hass: HomeAssistant,
) -> None:
    """Diagnostics output is JSON-serializable and redacts credentials and PII."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Station UK",
        unique_id=f"{HOST_FIRESERVICEROTA}_42_10",
        data={
            CONF_HOST: HOST_FIRESERVICEROTA,
            CONF_USERNAME: "secret.user@fireservicerota.co.uk",
            CONF_PASSWORD: "super-secret-password",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Station UK",
        },
        options={
            CONF_ALERT_FILTER: "alerted_only",
        },
    )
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
        alerted_incident = {
            **SAMPLE_INCIDENTS[0],
            "incident_responses": [
                {
                    "membership_id": 1001,
                    "user_id": 42,
                    "status": "acknowledged",
                    "alerted_at": "2026-06-15T10:15:02+02:00",
                }
            ],
        }
        client.async_get_incidents = AsyncMock(return_value=[alerted_incident])
        client.async_get_tasks = AsyncMock(
            return_value=[{"id": 101, "name": "TS 4531", "alertable": True, "order": 1}]
        )
        client.async_get_standby_duty_functions = AsyncMock(
            return_value=[
                {
                    "id": 3,
                    "name": "Bevelvoerder",
                    "short_code": "BV",
                    "active": True,
                    "display_order": 1,
                }
            ]
        )
        client.async_get_availability_codes = AsyncMock(
            return_value=[
                {
                    "id": 77,
                    "name": "Kazernewacht",
                    "short_code": "KW",
                    "available_for_crewing": True,
                }
            ]
        )

        ws_instance = mock_ws_cls.return_value
        ws_instance.ws_url = "wss://www.fireservicerota.co.uk/cable"
        ws_instance.group_id = 10
        ws_instance.is_running = True
        ws_instance.is_connected = True
        ws_instance.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await async_get_config_entry_diagnostics(hass, entry)

    serialized = json.dumps(result)

    # Secrets and PII must never leak anywhere in diagnostics output.
    for sensitive in (
        "secret.user@fireservicerota.co.uk",
        "super-secret-password",
        "firefighter@brandweer.nl",
        SAMPLE_INCIDENTS[0]["body"],
        "Kerkstraat 12, 1381 AB Weesp",
        "52.3075",
        "5.0412",
        "52.3026675",
        "5.0448121",
        "https://www.brandweerrooster.nl/tts/9001.mp3",
    ):
        assert sensitive not in serialized, f"Sensitive value leaked: {sensitive}"

    assert result["entry"]["data"][CONF_USERNAME] == REDACTED
    assert result["entry"]["data"][CONF_PASSWORD] == REDACTED
    assert result["entry"]["host"] == HOST_FIRESERVICEROTA
    assert result["entry"]["service_name"] == "FireServiceRota"
    assert result["entry"]["options"][CONF_ALERT_FILTER] == "alerted_only"

    assert result["coordinator"]["last_update_success"] is True
    assert result["coordinator"]["alert_filter"] == "alerted_only"
    assert result["coordinator"]["seen_incident_count"] == 1
    assert result["coordinator"]["has_data"] is True

    assert result["websocket"] == {
        "ws_url": "wss://www.fireservicerota.co.uk/cable",
        "group_id": 10,
        "is_running": True,
        "is_connected": True,
    }

    assert result["data"]["user"]["membership_count"] == 1
    assert result["data"]["station"]["has_coordinates"] is True
    assert result["data"]["tasks"] == [
        {"task_id": 101, "name": "TS 4531", "alertable": True, "order": 1}
    ]
    assert result["data"]["duty_functions"][0]["name"] == "Bevelvoerder"
    assert result["data"]["availability_codes"][0]["name"] == "Kazernewacht"
    assert result["data"]["latest_incident"]["incident_id"] == 9001
    assert result["data"]["latest_incident"]["has_coordinates"] is True
    assert result["data"]["latest_incident"]["has_formatted_address"] is True
    assert result["data"]["latest_incident"]["has_tts_url"] is True
    assert result["data"]["latest_incident"]["has_alert_tone_url"] is True


async def test_diagnostics_handles_missing_data_and_websocket(
    hass: HomeAssistant,
) -> None:
    """Diagnostics returns clean partial snapshot when data or WS is absent."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Weesp",
        unique_id="42_10",
        data={
            CONF_USERNAME: "ff@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Weesp",
        },
    )
    entry.add_to_hass(hass)

    coordinator = MagicMock()
    coordinator.last_update_success = False
    coordinator.update_interval = None
    coordinator.alert_filter = "all_station_alerts"
    coordinator.seen_incident_count = 0
    coordinator.schedule_range_cache_size = 0
    coordinator.data = None

    runtime_data = MagicMock()
    runtime_data.coordinator = coordinator
    runtime_data.websocket = None
    entry.runtime_data = runtime_data

    result = await async_get_config_entry_diagnostics(hass, entry)
    json.dumps(result)
    assert result["entry"]["service_name"] == "Brandweerrooster"
    assert result["entry"]["data"][CONF_PASSWORD] == REDACTED
    assert result["coordinator"]["has_data"] is False
    assert result["coordinator"]["update_interval_seconds"] is None
    assert result["websocket"] is None
    assert result["data"] is None


def test_diagnostics_helpers_return_none_when_station_or_incident_missing() -> None:
    """Station and incident summary helpers return None when absent."""
    from custom_components.brandweerrooster.diagnostics import (  # noqa: PLC0415
        _build_incident_summary,
        _build_station_summary,
    )

    data = MagicMock()
    data.station = None
    assert _build_station_summary(data) is None
    assert _build_incident_summary(None) is None
