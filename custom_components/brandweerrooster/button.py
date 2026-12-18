# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Button platform for applying Brandweerrooster availability range updates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.exceptions import ServiceValidationError

from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterButtonEntityDescription(ButtonEntityDescription):
    """Describe a Brandweerrooster availability action button."""

    available_value: bool | None


BUTTON_DESCRIPTIONS: tuple[BrandweerroosterButtonEntityDescription, ...] = (
    BrandweerroosterButtonEntityDescription(
        key="mark_available",
        translation_key="mark_available",
        icon="mdi:calendar-check",
        available_value=True,
    ),
    BrandweerroosterButtonEntityDescription(
        key="mark_unavailable",
        translation_key="mark_unavailable",
        icon="mdi:calendar-remove",
        available_value=False,
    ),
    BrandweerroosterButtonEntityDescription(
        key="clear_availability_exception",
        translation_key="clear_availability_exception",
        icon="mdi:calendar-refresh",
        available_value=None,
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
    """Representation of a Brandweerrooster availability action button."""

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

    async def async_press(self) -> None:
        """Apply the configured availability status over the selected date range."""
        start_time = self.coordinator.availability_from
        end_time = self.coordinator.availability_to
        if start_time is None or end_time is None:
            msg = (
                "Set both 'Availability from' and 'Availability to' "
                "before updating availability"
            )
            raise ServiceValidationError(msg)

        await self.coordinator.async_set_availability(
            available=self.entity_description.available_value,
            start_time=start_time,
            end_time=end_time,
        )
