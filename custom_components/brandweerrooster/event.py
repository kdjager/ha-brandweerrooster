# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Event platform for Brandweerrooster incident alerts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.event import EventEntity
from homeassistant.core import Event, callback

from .const import EVENT_INCIDENT
from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry

PARALLEL_UPDATES = 0

EVENT_TYPE_PRIO1 = "prio1"
EVENT_TYPE_PRIO2 = "prio2"
EVENT_TYPE_PRIO3 = "prio3"
EVENT_TYPE_INCIDENT_ALERT = "incident_alert"
INCIDENT_EVENT_TYPES: tuple[str, ...] = (
    EVENT_TYPE_PRIO1,
    EVENT_TYPE_PRIO2,
    EVENT_TYPE_PRIO3,
    EVENT_TYPE_INCIDENT_ALERT,
)
_PRIO_EVENT_TYPES = frozenset({EVENT_TYPE_PRIO1, EVENT_TYPE_PRIO2, EVENT_TYPE_PRIO3})


def _resolve_event_type(raw_prio: Any) -> str:
    """Map an incident priority string to a supported event entity type."""
    if isinstance(raw_prio, str):
        normalized = raw_prio.strip().lower()
        if normalized in _PRIO_EVENT_TYPES:
            return normalized
    return EVENT_TYPE_INCIDENT_ALERT


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the event platform."""
    async_add_entities(
        [BrandweerroosterIncidentEventEntity(entry.runtime_data.coordinator)]
    )


class BrandweerroosterIncidentEventEntity(BrandweerroosterEntity, EventEntity):
    """Native Home Assistant Event entity recording incoming incident alerts."""

    _attr_translation_key = "incident_alert"

    def __init__(self, coordinator: BrandweerroosterDataUpdateCoordinator) -> None:
        """Initialize the incident alert event entity."""
        super().__init__(coordinator=coordinator, entity_key="incident_alert")
        self._attr_event_types = list(INCIDENT_EVENT_TYPES)

    async def async_added_to_hass(self) -> None:
        """Subscribe to deduplicated station incident events when added to HA."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_INCIDENT, self._handle_incident_event)
        )

    @callback
    def _handle_incident_event(self, event: Event) -> None:
        """Record matching incident alerts on this station's event entity."""
        if event.data.get("entry_id") != self.coordinator.config_entry.entry_id:
            return
        event_type = _resolve_event_type(event.data.get("prio"))
        event_attributes = {
            key: value for key, value in event.data.items() if key != "entry_id"
        }
        self._trigger_event(event_type, event_attributes)
        self.async_write_ha_state()
