# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Sensor platform for Brandweerrooster."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)

from .const import AVAILABILITY_AVAILABLE, AVAILABILITY_UNAVAILABLE
from .coordinator import (
    availability_state_attributes,
    incident_state_attributes,
    station_location_attributes,
)
from .entity import BrandweerroosterEntity
from .markers import (
    MARKER_KIND_INCIDENT,
    MARKER_KIND_STATION,
    build_marker_url,
    resolve_entry_station_name,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from homeassistant.helpers.typing import StateType

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import BrandweerroosterConfigEntry, BrandweerroosterCoordinatorData

MAX_STATE_LENGTH = 255


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterSensorEntityDescription(SensorEntityDescription):
    """Describe a Brandweerrooster sensor entity."""

    value_fn: Callable[[BrandweerroosterCoordinatorData], StateType]
    attributes_fn: (
        Callable[[BrandweerroosterCoordinatorData], dict[str, Any]] | None
    ) = None
    marker_kind: str | None = None


def _latest_incident_value(
    data: BrandweerroosterCoordinatorData,
) -> str | None:
    """Return the truncated state value for the latest incident sensor."""
    incident = data.latest_incident
    if incident is None:
        return None
    text = (
        incident.body or incident.description or f"Incident {incident.incident_id}"
    ).strip()
    if len(text) > MAX_STATE_LENGTH:
        return f"{text[: MAX_STATE_LENGTH - 3]}..."
    return text


def _latest_incident_attributes(
    data: BrandweerroosterCoordinatorData,
) -> dict[str, Any]:
    """Build extra state attributes for the latest incident sensor."""
    if data.latest_incident is None:
        return {}
    return incident_state_attributes(data.latest_incident)


def _station_location_value(
    data: BrandweerroosterCoordinatorData,
) -> str | None:
    """Return the station name state value for the station location sensor."""
    if data.station is None:
        return None
    raw_name = data.station.get("name")
    if raw_name is None:
        return None
    name = str(raw_name).strip()
    return name or None


SENSOR_DESCRIPTIONS: tuple[BrandweerroosterSensorEntityDescription, ...] = (
    BrandweerroosterSensorEntityDescription(
        key="availability",
        translation_key="availability",
        device_class=SensorDeviceClass.ENUM,
        options=[AVAILABILITY_AVAILABLE, AVAILABILITY_UNAVAILABLE],
        icon="mdi:account-clock",
        value_fn=lambda data: data.availability.state,
        attributes_fn=availability_state_attributes,
    ),
    BrandweerroosterSensorEntityDescription(
        key="latest_incident",
        translation_key="latest_incident",
        icon="mdi:fire-truck",
        marker_kind=MARKER_KIND_INCIDENT,
        value_fn=_latest_incident_value,
        attributes_fn=_latest_incident_attributes,
    ),
    BrandweerroosterSensorEntityDescription(
        key="station_location",
        translation_key="station_location",
        icon="mdi:fire-station",
        marker_kind=MARKER_KIND_STATION,
        value_fn=_station_location_value,
        attributes_fn=station_location_attributes,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        BrandweerroosterSensor(
            coordinator=coordinator,
            entity_description=description,
        )
        for description in SENSOR_DESCRIPTIONS
    )


class BrandweerroosterSensor(BrandweerroosterEntity, SensorEntity):
    """Representation of a Brandweerrooster sensor."""

    entity_description: BrandweerroosterSensorEntityDescription

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_description: BrandweerroosterSensorEntityDescription,
    ) -> None:
        """Initialize the Brandweerrooster sensor."""
        super().__init__(
            coordinator=coordinator,
            entity_key=entity_description.key,
        )
        self.entity_description = entity_description

    @property
    def native_value(self) -> StateType:
        """Return the native value of the sensor."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def entity_picture(self) -> str | None:
        """Return a custom SVG map marker URL when location data is available."""
        kind = self.entity_description.marker_kind
        data = self.coordinator.data
        if kind is None or data is None:
            return None

        if kind == MARKER_KIND_INCIDENT:
            incident = data.latest_incident
            if (
                incident is None
                or incident.latitude is None
                or incident.longitude is None
            ):
                return None

        entry = self.coordinator.config_entry
        station_name = resolve_entry_station_name(entry)
        return build_marker_url(kind, entry.entry_id, station_name)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes for the sensor."""
        if (
            self.coordinator.data is None
            or self.entity_description.attributes_fn is None
        ):
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
