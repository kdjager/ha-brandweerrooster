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
from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er

from .announcements import announcement_state_attributes
from .const import (
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
    WARNING_LEVEL_OPTIONS,
)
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
from .station_availability import (
    availability_requirement_attributes,
    skill_status_attributes,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from homeassistant.helpers.typing import StateType

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import (
        BrandweerroosterAvailabilityRequirement,
        BrandweerroosterConfigEntry,
        BrandweerroosterCoordinatorData,
        BrandweerroosterSkillStatus,
    )

PARALLEL_UPDATES = 0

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


def _latest_announcement_value(
    data: BrandweerroosterCoordinatorData,
) -> str | None:
    """Return the latest announcement subject (or first line), truncated."""
    if not data.announcements:
        return None
    latest = data.announcements[0]
    text = latest.subject
    if not text and latest.content:
        text = latest.content.splitlines()[0].strip()
    if not text:
        return None
    if len(text) > MAX_STATE_LENGTH:
        return f"{text[: MAX_STATE_LENGTH - 1].rstrip()}…"
    return text


SENSOR_DESCRIPTIONS: tuple[BrandweerroosterSensorEntityDescription, ...] = (
    BrandweerroosterSensorEntityDescription(
        key="availability",
        translation_key="availability",
        device_class=SensorDeviceClass.ENUM,
        options=[AVAILABILITY_AVAILABLE, AVAILABILITY_UNAVAILABLE],
        value_fn=lambda data: data.availability.state,
        attributes_fn=availability_state_attributes,
    ),
    BrandweerroosterSensorEntityDescription(
        key="latest_incident",
        translation_key="latest_incident",
        marker_kind=MARKER_KIND_INCIDENT,
        value_fn=_latest_incident_value,
        attributes_fn=_latest_incident_attributes,
    ),
    BrandweerroosterSensorEntityDescription(
        key="station_location",
        translation_key="station_location",
        entity_category=EntityCategory.DIAGNOSTIC,
        marker_kind=MARKER_KIND_STATION,
        value_fn=_station_location_value,
        attributes_fn=station_location_attributes,
    ),
    BrandweerroosterSensorEntityDescription(
        key="latest_announcement",
        translation_key="latest_announcement",
        value_fn=_latest_announcement_value,
        attributes_fn=lambda data: announcement_state_attributes(data.announcements),
    ),
)


def _parse_dynamic_sensor_unique_id(
    unique_id: str,
    prefix: str,
) -> tuple[int, int | None] | None:
    """Parse a dynamic requirement or skill sensor unique ID."""
    if not unique_id.startswith(prefix):
        return None
    suffix = unique_id.removeprefix(prefix)
    if "_skill_" in suffix:
        req_part, skill_part = suffix.split("_skill_", maxsplit=1)
        try:
            return (int(req_part), int(skill_part))
        except ValueError:
            return None
    try:
        return (int(suffix), None)
    except ValueError:
        return None


def _async_remove_stale_dynamic_entities(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
    *,
    data: BrandweerroosterCoordinatorData,
    known_requirements: set[int],
    known_requirement_skills: set[tuple[int, int]],
) -> None:
    """Remove entity registry entries for deleted requirements or skills."""
    if not data.availability_requirements_synced:
        return

    entity_registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_availability_requirement_"
    current_requirements = data.availability_requirements
    current_skill_pairs = {
        (req_id, skill.skill_id)
        for req_id, req in current_requirements.items()
        for skill in req.skill_statuses
    }
    synced_schedule_ids = data.synced_requirement_schedule_ids

    for reg_entry in list(
        er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    ):
        if reg_entry.domain != "sensor":
            continue
        parsed = _parse_dynamic_sensor_unique_id(reg_entry.unique_id, prefix)
        if parsed is None:
            continue
        req_id, skill_id = parsed
        if skill_id is None:
            is_stale = req_id not in current_requirements
        else:
            is_stale = req_id not in current_requirements or (
                req_id in synced_schedule_ids
                and (req_id, skill_id) not in current_skill_pairs
            )
        if is_stale:
            entity_registry.async_remove(reg_entry.entity_id)
            if skill_id is None:
                known_requirements.discard(req_id)
            else:
                known_requirement_skills.discard((req_id, skill_id))


async def async_setup_entry(
    hass: HomeAssistant,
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

    known_requirements: set[int] = set()
    known_requirement_skills: set[tuple[int, int]] = set()

    def _async_sync_dynamic_entities() -> None:
        if coordinator.data is None:
            return
        new_entities: list[SensorEntity] = []
        for req_id, req in coordinator.data.availability_requirements.items():
            if req_id not in known_requirements:
                known_requirements.add(req_id)
                new_entities.append(
                    BrandweerroosterRequirementSensor(
                        coordinator=coordinator,
                        requirement_id=req_id,
                        requirement_name=req.name,
                    )
                )
            for skill in req.skill_statuses:
                pair = (req_id, skill.skill_id)
                if pair not in known_requirement_skills:
                    known_requirement_skills.add(pair)
                    new_entities.append(
                        BrandweerroosterRequirementSkillSensor(
                            coordinator=coordinator,
                            requirement_id=req_id,
                            requirement_name=req.name,
                            skill_id=skill.skill_id,
                            skill_name=skill.name,
                        )
                    )
        if new_entities:
            async_add_entities(new_entities)
        _async_remove_stale_dynamic_entities(
            hass,
            entry,
            data=coordinator.data,
            known_requirements=known_requirements,
            known_requirement_skills=known_requirement_skills,
        )

    _async_sync_dynamic_entities()
    entry.async_on_unload(coordinator.async_add_listener(_async_sync_dynamic_entities))


class BrandweerroosterRequirementSensor(BrandweerroosterEntity, SensorEntity):
    """Sensor representing one station availability requirement status."""

    _attr_translation_key = "availability_requirement"
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        requirement_id: int,
        requirement_name: str,
    ) -> None:
        """Initialize the availability requirement sensor."""
        super().__init__(
            coordinator=coordinator,
            entity_key=f"availability_requirement_{requirement_id}",
        )
        self._requirement_id = requirement_id
        self._attr_options = list(WARNING_LEVEL_OPTIONS)
        self._attr_translation_placeholders = {"requirement_name": requirement_name}

    @property
    def _requirement(self) -> BrandweerroosterAvailabilityRequirement | None:
        """Return the latest requirement snapshot from the coordinator."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.availability_requirements.get(self._requirement_id)

    @property
    def available(self) -> bool:
        """Return True if the coordinator is healthy and the requirement exists."""
        return super().available and self._requirement is not None

    @property
    def native_value(self) -> StateType:
        """Return the current warning_level for the availability requirement."""
        req = self._requirement
        if req is None or req.warning_level not in WARNING_LEVEL_OPTIONS:
            return None
        return req.warning_level

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return full requirement metadata, skill breakdown, and available users."""
        req = self._requirement
        if req is None:
            return None
        return availability_requirement_attributes(req)


class BrandweerroosterRequirementSkillSensor(BrandweerroosterEntity, SensorEntity):
    """Sensor representing one skill's status inside an availability requirement."""

    _attr_translation_key = "availability_requirement_skill"
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        requirement_id: int,
        requirement_name: str,
        skill_id: int,
        skill_name: str,
    ) -> None:
        """Initialize the requirement skill sensor."""
        super().__init__(
            coordinator=coordinator,
            entity_key=f"availability_requirement_{requirement_id}_skill_{skill_id}",
        )
        self._requirement_id = requirement_id
        self._skill_id = skill_id
        self._attr_options = list(WARNING_LEVEL_OPTIONS)
        self._attr_translation_placeholders = {
            "requirement_name": requirement_name,
            "skill_name": skill_name,
        }

    @property
    def _requirement_and_skill(
        self,
    ) -> tuple[
        BrandweerroosterAvailabilityRequirement | None,
        BrandweerroosterSkillStatus | None,
    ]:
        """Return the current requirement and matching skill status snapshot."""
        if self.coordinator.data is None:
            return (None, None)
        req = self.coordinator.data.availability_requirements.get(self._requirement_id)
        if req is None:
            return (None, None)
        skill = next(
            (item for item in req.skill_statuses if item.skill_id == self._skill_id),
            None,
        )
        return (req, skill)

    @property
    def available(self) -> bool:
        """Return True if the coordinator is healthy and the skill status exists."""
        _, skill = self._requirement_and_skill
        return super().available and skill is not None

    @property
    def native_value(self) -> StateType:
        """Return the current warning level for this skill."""
        _, skill = self._requirement_and_skill
        if skill is None or skill.level not in WARNING_LEVEL_OPTIONS:
            return None
        return skill.level

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return skill staffing counts and available user names."""
        req, skill = self._requirement_and_skill
        if req is None or skill is None:
            return None
        return skill_status_attributes(req, skill)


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
