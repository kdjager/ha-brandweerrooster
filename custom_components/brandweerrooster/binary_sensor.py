# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Binary sensor platform for Brandweerrooster."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from .coordinator import (
    get_incident_active_until,
    incident_state_attributes,
    is_incident_active,
)
from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from homeassistant.core import CALLBACK_TYPE, HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry, BrandweerroosterCoordinatorData


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe a Brandweerrooster binary sensor entity."""

    is_on_fn: Callable[[BrandweerroosterCoordinatorData], bool]
    attributes_fn: (
        Callable[[BrandweerroosterCoordinatorData], dict[str, Any]] | None
    ) = None
    active_until_fn: (
        Callable[[BrandweerroosterCoordinatorData], datetime | None] | None
    ) = None
    icon_on: str | None = None
    icon_off: str | None = None


def _active_alert_attributes(
    data: BrandweerroosterCoordinatorData,
) -> dict[str, Any]:
    """Build extra state attributes when an alert is active."""
    if data.latest_incident is None or not is_incident_active(
        data.latest_incident, dt_util.utcnow()
    ):
        return {}
    return incident_state_attributes(data.latest_incident)


BINARY_SENSOR_DESCRIPTIONS: tuple[
    BrandweerroosterBinarySensorEntityDescription, ...
] = (
    BrandweerroosterBinarySensorEntityDescription(
        key="active_alert",
        translation_key="active_alert",
        icon_on="mdi:alarm-light",
        icon_off="mdi:alarm-light-outline",
        is_on_fn=lambda data: is_incident_active(
            data.latest_incident, dt_util.utcnow()
        ),
        active_until_fn=lambda data: (
            get_incident_active_until(data.latest_incident)
            if data.latest_incident is not None
            else None
        ),
        attributes_fn=_active_alert_attributes,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary_sensor platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        BrandweerroosterBinarySensor(
            coordinator=coordinator,
            entity_description=description,
        )
        for description in BINARY_SENSOR_DESCRIPTIONS
    )


class BrandweerroosterBinarySensor(BrandweerroosterEntity, BinarySensorEntity):
    """Representation of a Brandweerrooster binary sensor."""

    entity_description: BrandweerroosterBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_description: BrandweerroosterBinarySensorEntityDescription,
    ) -> None:
        """Initialize the Brandweerrooster binary sensor."""
        super().__init__(
            coordinator=coordinator,
            entity_key=entity_description.key,
        )
        self.entity_description = entity_description
        self._unsub_expiry: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        """Schedule automatic expiry timer when added to Home Assistant."""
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
        """Schedule a state refresh when the active alert window expires."""
        self._cancel_expiry_timer()
        if (
            self.hass is None
            or self.coordinator.data is None
            or self.entity_description.active_until_fn is None
        ):
            return

        expiry = self.entity_description.active_until_fn(self.coordinator.data)
        if expiry is not None and expiry > dt_util.utcnow():
            self._unsub_expiry = async_track_point_in_time(
                self.hass,
                self._handle_expiry,
                expiry,
            )

    @callback
    def _handle_expiry(self, _now: datetime) -> None:
        """Update entity state once the active alert window expires."""
        self._unsub_expiry = None
        self.async_write_ha_state()

    @callback
    def _cancel_expiry_timer(self) -> None:
        """Cancel any pending expiry timer."""
        if self._unsub_expiry is not None:
            self._unsub_expiry()
            self._unsub_expiry = None

    @property
    def is_on(self) -> bool | None:
        """Return True if the binary sensor is on."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.is_on_fn(self.coordinator.data)

    @property
    def icon(self) -> str | None:
        """Return the icon reflecting current on/off state."""
        state = self.is_on
        if state is True and self.entity_description.icon_on is not None:
            return self.entity_description.icon_on
        if state is False and self.entity_description.icon_off is not None:
            return self.entity_description.icon_off
        return self.entity_description.icon

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes for the binary sensor."""
        if (
            self.coordinator.data is None
            or self.entity_description.attributes_fn is None
        ):
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
