# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Button platform for Brandweerrooster availability and incident responses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import RESPONSE_STATUS_ACKNOWLEDGED, RESPONSE_STATUS_REJECTED
from .coordinator import get_incident_active_until, is_incident_active
from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry, BrandweerroosterCoordinatorData


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterButtonEntityDescription(ButtonEntityDescription):
    """Describe a Brandweerrooster action button."""

    press_fn: Callable[
        [BrandweerroosterDataUpdateCoordinator],
        Coroutine[Any, Any, Any],
    ]
    available_fn: Callable[[BrandweerroosterCoordinatorData], bool] | None = None
    expiry_fn: Callable[[BrandweerroosterCoordinatorData], datetime | None] | None = (
        None
    )


async def _press_availability_range(
    coordinator: BrandweerroosterDataUpdateCoordinator,
    *,
    available: bool | None,
) -> None:
    """Apply an availability update over the selected from/to range."""
    start_time = coordinator.availability_from
    end_time = coordinator.availability_to
    if start_time is None or end_time is None:
        msg = (
            "Set both 'Availability from' and 'Availability to' "
            "before updating availability"
        )
        raise ServiceValidationError(msg)

    await coordinator.async_set_availability(
        available=available,
        start_time=start_time,
        end_time=end_time,
    )


def _incident_is_active(data: BrandweerroosterCoordinatorData) -> bool:
    """Return True when the station currently has an active incident alert."""
    return is_incident_active(data.latest_incident, dt_util.utcnow())


def _incident_active_until(data: BrandweerroosterCoordinatorData) -> datetime | None:
    """Return the active alert expiry timestamp, if any."""
    if data.latest_incident is None:
        return None
    return get_incident_active_until(data.latest_incident)


BUTTON_DESCRIPTIONS: tuple[BrandweerroosterButtonEntityDescription, ...] = (
    BrandweerroosterButtonEntityDescription(
        key="mark_available",
        translation_key="mark_available",
        icon="mdi:calendar-check",
        press_fn=lambda coordinator: _press_availability_range(
            coordinator,
            available=True,
        ),
    ),
    BrandweerroosterButtonEntityDescription(
        key="mark_unavailable",
        translation_key="mark_unavailable",
        icon="mdi:calendar-remove",
        press_fn=lambda coordinator: _press_availability_range(
            coordinator,
            available=False,
        ),
    ),
    BrandweerroosterButtonEntityDescription(
        key="clear_availability_exception",
        translation_key="clear_availability_exception",
        icon="mdi:calendar-refresh",
        press_fn=lambda coordinator: _press_availability_range(
            coordinator,
            available=None,
        ),
    ),
    BrandweerroosterButtonEntityDescription(
        key="confirm_incident_response",
        translation_key="confirm_incident_response",
        icon="mdi:check-circle",
        press_fn=lambda coordinator: coordinator.async_respond_to_incident(
            status=RESPONSE_STATUS_ACKNOWLEDGED,
        ),
        available_fn=_incident_is_active,
        expiry_fn=_incident_active_until,
    ),
    BrandweerroosterButtonEntityDescription(
        key="decline_incident_response",
        translation_key="decline_incident_response",
        icon="mdi:close-circle",
        press_fn=lambda coordinator: coordinator.async_respond_to_incident(
            status=RESPONSE_STATUS_REJECTED,
        ),
        available_fn=_incident_is_active,
        expiry_fn=_incident_active_until,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the button platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        BrandweerroosterButton(
            coordinator=coordinator,
            entity_description=description,
        )
        for description in BUTTON_DESCRIPTIONS
    )


class BrandweerroosterButton(BrandweerroosterEntity, ButtonEntity):
    """Representation of a Brandweerrooster action button."""

    entity_description: BrandweerroosterButtonEntityDescription

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_description: BrandweerroosterButtonEntityDescription,
    ) -> None:
        """Initialize the Brandweerrooster button entity."""
        super().__init__(
            coordinator=coordinator,
            entity_key=entity_description.key,
        )
        self.entity_description = entity_description

    def _get_refresh_expiry(self) -> datetime | None:
        """Return expiry timestamp when button availability depends on a timer."""
        if self.coordinator.data is None or self.entity_description.expiry_fn is None:
            return None
        return self.entity_description.expiry_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        """Return True if the button is currently available to press."""
        if not super().available:
            return False
        if (
            self.coordinator.data is not None
            and self.entity_description.available_fn is not None
        ):
            return self.entity_description.available_fn(self.coordinator.data)
        return True

    async def async_press(self) -> None:
        """Execute the button's configured action."""
        await self.entity_description.press_fn(self.coordinator)
