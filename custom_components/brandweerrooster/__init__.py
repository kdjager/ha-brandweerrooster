# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""
Custom integration to integrate Brandweerrooster with Home Assistant.

For more details about this integration, please refer to
https://github.com/kdjager/ha-brandweerrooster
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_loaded_integration

from .api import BrandweerroosterApiClient
from .coordinator import BrandweerroosterDataUpdateCoordinator
from .data import BrandweerroosterData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import BrandweerroosterConfigEntry

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
) -> bool:
    """Set up this integration using UI."""
    client = BrandweerroosterApiClient(
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        session=async_get_clientsession(hass),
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

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
) -> bool:
    """Handle removal of an entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
