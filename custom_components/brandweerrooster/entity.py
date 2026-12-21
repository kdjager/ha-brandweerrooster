# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Base entity class for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ATTRIBUTION,
    CONF_STATION_NAME,
    DOMAIN,
    build_base_url,
    normalize_host,
    resolve_service_name,
)
from .coordinator import BrandweerroosterDataUpdateCoordinator

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import CALLBACK_TYPE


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
        host = normalize_host(entry.data.get(CONF_HOST))
        service_name = resolve_service_name(host)

        self._unsub_expiry: CALLBACK_TYPE | None = None
        self._attr_attribution = f"Data provided by {service_name}"
        self._attr_unique_id = f"{entry.entry_id}_{entity_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"{service_name} ({station_name})",
            manufacturer=service_name,
            model=f"{service_name} API",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=build_base_url(host),
        )

    def _get_refresh_expiry(self) -> datetime | None:
        """Return optional UTC timestamp at which entity state should refresh."""
        return None

    async def async_added_to_hass(self) -> None:
        """Schedule optional expiry timer when added to Home Assistant."""
        await super().async_added_to_hass()
        self._schedule_expiry_timer()

    async def async_will_remove_from_hass(self) -> None:
        """Cancel scheduled expiry timer when removed from Home Assistant."""
        self._cancel_expiry_timer()
        await super().async_will_remove_from_hass()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Reschedule expiry timer and write state on coordinator updates."""
        self._schedule_expiry_timer()
        super()._handle_coordinator_update()

    @callback
    def _schedule_expiry_timer(self) -> None:
        """Schedule a state refresh at the entity's next expiry timestamp."""
        self._cancel_expiry_timer()
        if self.hass is None or self.coordinator.data is None:
            return

        expiry = self._get_refresh_expiry()
        if expiry is not None and expiry > dt_util.utcnow():
            self._unsub_expiry = async_track_point_in_time(
                self.hass,
                self._handle_expiry,
                expiry,
            )

    @callback
    def _handle_expiry(self, _now: datetime) -> None:
        """Refresh entity state when the scheduled expiry timestamp is reached."""
        self._unsub_expiry = None
        self.async_write_ha_state()

    @callback
    def _cancel_expiry_timer(self) -> None:
        """Cancel any pending expiry timer."""
        if self._unsub_expiry is not None:
            self._unsub_expiry()
            self._unsub_expiry = None
