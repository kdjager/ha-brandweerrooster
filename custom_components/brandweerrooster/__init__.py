# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""
Custom integration to integrate Brandweerrooster with Home Assistant.

For more details about this integration, please refer to
https://github.com/kdjager/ha-brandweerrooster
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_USERNAME,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_loaded_integration

from .api import BrandweerroosterApiClient
from .blueprints import async_install_blueprints
from .const import (
    CONF_GROUP_ID,
    DOMAIN,
    WS_REPAIR_FAILURE_THRESHOLD,
    normalize_host,
)
from .coordinator import BrandweerroosterDataUpdateCoordinator
from .data import BrandweerroosterData
from .frontend import async_register_frontend
from .markers import async_register_markers
from .repairs import (
    ISSUE_WEBSOCKET_DISCONNECTED,
    async_clear_entry_issues,
    async_create_repair_issue,
    async_delete_repair_issue,
)
from .services import async_setup_services
from .websocket import BrandweerroosterIncidentWebsocket

if TYPE_CHECKING:
    from homeassistant.core import Event, HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .data import BrandweerroosterConfigEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.DATETIME,
    Platform.EVENT,
    Platform.SENSOR,
]


async def async_setup(
    hass: HomeAssistant,
    config: ConfigType,  # noqa: ARG001
) -> bool:
    """Set up the Brandweerrooster integration."""
    await async_setup_services(hass)
    await async_register_frontend(hass)
    await async_register_markers(hass)
    await async_install_blueprints(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
) -> bool:
    """Set up this integration using UI."""
    session = async_get_clientsession(hass)
    host = normalize_host(entry.data.get(CONF_HOST))
    client = BrandweerroosterApiClient(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        session=session,
        host=host,
    )
    coordinator = BrandweerroosterDataUpdateCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
    )
    entry.runtime_data = BrandweerroosterData(
        client=client,
        integration=async_get_loaded_integration(hass, entry.domain),
        coordinator=coordinator,
    )

    await coordinator.async_config_entry_first_refresh()

    def _on_ws_auth_error() -> None:
        async_delete_repair_issue(hass, ISSUE_WEBSOCKET_DISCONNECTED, entry.entry_id)
        entry.async_start_reauth(hass)

    def _on_ws_connected() -> None:
        async_delete_repair_issue(hass, ISSUE_WEBSOCKET_DISCONNECTED, entry.entry_id)

    def _on_ws_connection_failed(consecutive_failures: int) -> None:
        if consecutive_failures >= WS_REPAIR_FAILURE_THRESHOLD:
            async_create_repair_issue(
                hass,
                entry,
                ISSUE_WEBSOCKET_DISCONNECTED,
                severity=ir.IssueSeverity.WARNING,
                is_fixable=True,
            )

    websocket = BrandweerroosterIncidentWebsocket(
        session=session,
        client=client,
        group_id=int(entry.data[CONF_GROUP_ID]),
        on_incident=coordinator.async_handle_ws_incident,
        host=host,
        on_auth_error=_on_ws_auth_error,
        on_connected=_on_ws_connected,
        on_connection_failed=_on_ws_connection_failed,
    )
    entry.runtime_data.websocket = websocket
    websocket.start(hass, entry)

    async def _async_stop_websocket(_event: Event) -> None:
        await websocket.async_stop()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _async_stop_websocket)
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
) -> bool:
    """Handle removal of an entry."""
    if entry.runtime_data.websocket is not None:
        await entry.runtime_data.websocket.async_stop()
    async_clear_entry_issues(hass, entry.entry_id)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
) -> None:
    """Clean up repair issues when a config entry is removed."""
    async_clear_entry_issues(hass, entry.entry_id)
