# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Base entity class for Brandweerrooster."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_STATION_NAME, DOMAIN
from .coordinator import BrandweerroosterDataUpdateCoordinator


class BrandweerroosterEntity(
    CoordinatorEntity[BrandweerroosterDataUpdateCoordinator],
):
    """Base entity for Brandweerrooster."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_key: str,
    ) -> None:
        """Initialize the Brandweerrooster entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        station_name = entry.data.get(CONF_STATION_NAME, entry.title)

        self._attr_unique_id = f"{entry.entry_id}_{entity_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Brandweerrooster ({station_name})",
            manufacturer="Brandweerrooster",
            model="Brandweerrooster API",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.brandweerrooster.nl",
        )
