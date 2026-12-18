# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""DateTime platform for Brandweerrooster availability range selection."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.components.datetime import DateTimeEntity, DateTimeEntityDescription
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterDateTimeEntityDescription(DateTimeEntityDescription):
    """Describe a Brandweerrooster datetime input entity."""

    value_fn: Callable[[BrandweerroosterDataUpdateCoordinator], datetime | None]
    set_value_fn: Callable[[BrandweerroosterDataUpdateCoordinator, datetime], None]
    default_value_fn: Callable[[], datetime]


def _default_from() -> datetime:
    """Return the default start timestamp (current local minute)."""
    return dt_util.now().replace(second=0, microsecond=0)


def _default_to() -> datetime:
    """Return the default end timestamp (one hour from current local minute)."""
    return _default_from() + timedelta(hours=1)


DATETIME_DESCRIPTIONS: tuple[BrandweerroosterDateTimeEntityDescription, ...] = (
    BrandweerroosterDateTimeEntityDescription(
        key="availability_from",
        translation_key="availability_from",
        icon="mdi:calendar-start",
        value_fn=lambda coordinator: coordinator.availability_from,
        set_value_fn=lambda coordinator, value: coordinator.set_availability_from(
            value
        ),
        default_value_fn=_default_from,
    ),
    BrandweerroosterDateTimeEntityDescription(
        key="availability_to",
        translation_key="availability_to",
        icon="mdi:calendar-end",
        value_fn=lambda coordinator: coordinator.availability_to,
        set_value_fn=lambda coordinator, value: coordinator.set_availability_to(value),
        default_value_fn=_default_to,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the datetime platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        BrandweerroosterDateTime(
            coordinator=coordinator,
            entity_description=description,
        )
        for description in DATETIME_DESCRIPTIONS
    )


class BrandweerroosterDateTime(BrandweerroosterEntity, DateTimeEntity, RestoreEntity):
    """Representation of a Brandweerrooster availability range datetime."""

    entity_description: BrandweerroosterDateTimeEntityDescription

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_description: BrandweerroosterDateTimeEntityDescription,
    ) -> None:
        """Initialize the Brandweerrooster datetime entity."""
        super().__init__(
            coordinator=coordinator,
            entity_key=entity_description.key,
        )
        self.entity_description = entity_description

    async def async_added_to_hass(self) -> None:
        """Restore last saved value or initialize default when added."""
        await super().async_added_to_hass()
        if self.entity_description.value_fn(self.coordinator) is None:
            last_state = await self.async_get_last_state()
            if last_state is not None and last_state.state not in (
                STATE_UNKNOWN,
                STATE_UNAVAILABLE,
            ):
                parsed = dt_util.parse_datetime(last_state.state)
                if parsed is not None:
                    self.entity_description.set_value_fn(self.coordinator, parsed)
                    return

            self.entity_description.set_value_fn(
                self.coordinator,
                self.entity_description.default_value_fn(),
            )

    @property
    def native_value(self) -> datetime | None:
        """Return the selected date/time value."""
        return self.entity_description.value_fn(self.coordinator)

    async def async_set_value(self, value: datetime) -> None:
        """Update the selected date/time value."""
        self.entity_description.set_value_fn(self.coordinator, value)
        self.async_write_ha_state()
