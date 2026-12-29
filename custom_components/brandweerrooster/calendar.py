# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Calendar platform for Brandweerrooster."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEntityDescription,
    CalendarEvent,
)
from homeassistant.util import dt as dt_util

from .const import AVAILABILITY_AVAILABLE, CONF_STATION_NAME
from .coordinator import (
    _classify_interval_state,
    _find_station,
    _optional_str,
    _parse_assigned_function_ids,
    _parse_iso_datetime,
    _parse_optional_int,
)
from .entity import BrandweerroosterEntity

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .data import (
        BrandweerroosterConfigEntry,
        BrandweerroosterCoordinatorData,
        BrandweerroosterDutyFunction,
    )

PARALLEL_UPDATES = 0

_DUTY_INTERVAL_TYPES = frozenset({"standby_duty", "on_duty", "duty"})


@dataclass(frozen=True, slots=True)
class _CalendarRawEvent:
    """Intermediate unmerged calendar interval."""

    start: datetime
    end: datetime
    summary: str
    description: str | None
    location: str | None


@dataclass(frozen=True, kw_only=True)
class BrandweerroosterCalendarEntityDescription(CalendarEntityDescription):
    """Describe a Brandweerrooster calendar entity."""

    events_fn: Callable[
        [
            list[dict[str, Any]],
            BrandweerroosterCoordinatorData,
            str | None,
            datetime | None,
            datetime | None,
        ],
        list[CalendarEvent],
    ]


def is_duty_interval(interval: dict[str, Any]) -> bool:
    """Return True if a combined_schedule interval represents an active duty."""
    raw_detailed = interval.get("detailed_availability")
    detailed = raw_detailed if isinstance(raw_detailed, dict) else {}

    if interval.get("standby_duty") is True or detailed.get("standby_duty") is True:
        return True
    if interval.get("standby_duty") is False or interval.get("available") is False:
        return False
    if _parse_assigned_function_ids(interval.get("assigned_function_ids")):
        return True
    if detailed.get("activity_attendance") is True:
        return True
    raw_type = interval.get("type")
    return (
        isinstance(raw_type, str) and raw_type.strip().lower() in _DUTY_INTERVAL_TYPES
    )


def is_availability_calendar_interval(interval: dict[str, Any]) -> bool:
    """Return True if an interval should appear on the Availability calendar."""
    if _classify_interval_state(interval) == AVAILABILITY_AVAILABLE:
        return True
    return (
        _parse_optional_int(interval.get("availability_code_id")) is not None
        or _optional_str(interval.get("comments")) is not None
    )


def _resolve_interval_location(
    interval: dict[str, Any],
    groups: list[dict[str, Any]],
    default_station_name: str | None,
) -> str | None:
    """Resolve the station name for an interval, honoring cross-station IDs."""
    station_id = _parse_optional_int(interval.get("station_id"))
    if station_id is not None:
        station = _find_station(groups, station_id)
        if station is not None:
            override_name = _optional_str(station.get("name"))
            if override_name is not None:
                return override_name
    return default_station_name


def _resolve_duty_function_labels(
    interval: dict[str, Any],
    duty_functions: dict[int, BrandweerroosterDutyFunction],
) -> tuple[list[str], list[str]]:
    """Return (short names, display labels with short codes) for assigned functions."""
    function_ids = _parse_assigned_function_ids(interval.get("assigned_function_ids"))
    if not function_ids:
        return [], []

    resolved: list[tuple[bool, int, int, BrandweerroosterDutyFunction | None, int]] = []
    for idx, fid in enumerate(function_ids):
        fn = duty_functions.get(fid)
        if fn is not None:
            resolved.append(
                (fn.display_order is None, fn.display_order or 0, idx, fn, fid)
            )
        else:
            resolved.append((True, 0, idx, None, fid))

    resolved.sort(key=lambda item: (item[0], item[1], item[2]))

    names: list[str] = []
    detailed_labels: list[str] = []
    for _, _, _, fn, fid in resolved:
        if fn is None:
            label = f"Function {fid}"
            names.append(label)
            detailed_labels.append(label)
        else:
            names.append(fn.name)
            if fn.short_code and fn.short_code != fn.name:
                detailed_labels.append(f"{fn.name} ({fn.short_code})")
            else:
                detailed_labels.append(fn.name)
    return names, detailed_labels


def _merge_and_filter_events(
    raw_events: list[_CalendarRawEvent],
    *,
    uid_prefix: str,
    start_bound: datetime | None,
    end_bound: datetime | None,
) -> list[CalendarEvent]:
    """Sort, merge adjacent identical intervals, filter by bounds, and wrap."""
    if not raw_events:
        return []

    raw_events.sort(key=lambda item: (item.start, item.end))
    merged: list[_CalendarRawEvent] = [raw_events[0]]
    for current in raw_events[1:]:
        previous = merged[-1]
        if (
            previous.end == current.start
            and previous.summary == current.summary
            and previous.description == current.description
            and previous.location == current.location
        ):
            merged[-1] = _CalendarRawEvent(
                start=previous.start,
                end=current.end,
                summary=previous.summary,
                description=previous.description,
                location=previous.location,
            )
        else:
            merged.append(current)

    events: list[CalendarEvent] = []
    for item in merged:
        if start_bound is not None and item.end <= start_bound:
            continue
        if end_bound is not None and item.start >= end_bound:
            continue
        events.append(
            CalendarEvent(
                start=item.start,
                end=item.end,
                summary=item.summary,
                description=item.description,
                location=item.location,
                uid=f"{uid_prefix}_{int(item.start.timestamp())}_{int(item.end.timestamp())}",
            )
        )
    return events


def build_duty_events(
    schedule: list[dict[str, Any]],
    data: BrandweerroosterCoordinatorData,
    default_station_name: str | None = None,
    start_bound: datetime | None = None,
    end_bound: datetime | None = None,
) -> list[CalendarEvent]:
    """Build merged CalendarEvent items for scheduled duties."""
    raw_events: list[_CalendarRawEvent] = []
    for interval in schedule:
        if not isinstance(interval, dict) or not is_duty_interval(interval):
            continue
        start_utc = _parse_iso_datetime(interval.get("start_time"))
        end_utc = _parse_iso_datetime(interval.get("end_time"))
        if start_utc is None or end_utc is None or start_utc >= end_utc:
            continue

        fn_names, fn_details = _resolve_duty_function_labels(
            interval,
            data.duty_functions,
        )
        code_id = _parse_optional_int(interval.get("availability_code_id"))
        code = data.availability_codes.get(code_id) if code_id is not None else None
        raw_detailed = interval.get("detailed_availability")
        detailed = raw_detailed if isinstance(raw_detailed, dict) else {}
        comments = _optional_str(interval.get("comments"))

        if fn_names:
            summary = ", ".join(fn_names)
            if code is not None and code.name not in fn_names:
                summary = f"{summary} ({code.name})"
        elif code is not None:
            summary = code.name
        elif detailed.get("activity_attendance") is True:
            summary = "Activity"
        else:
            summary = "Standby duty"

        desc_lines: list[str] = []
        if fn_details:
            desc_lines.append(f"Functions: {', '.join(fn_details)}")
        if code is not None:
            desc_lines.append(f"Code: {code.name}")
        if comments is not None:
            desc_lines.append(f"Notes: {comments}")

        raw_events.append(
            _CalendarRawEvent(
                start=dt_util.as_local(start_utc),
                end=dt_util.as_local(end_utc),
                summary=summary,
                description="\n".join(desc_lines) if desc_lines else None,
                location=_resolve_interval_location(
                    interval,
                    data.groups,
                    default_station_name,
                ),
            )
        )

    return _merge_and_filter_events(
        raw_events,
        uid_prefix="duty",
        start_bound=start_bound,
        end_bound=end_bound,
    )


def build_availability_events(
    schedule: list[dict[str, Any]],
    data: BrandweerroosterCoordinatorData,
    default_station_name: str | None = None,
    start_bound: datetime | None = None,
    end_bound: datetime | None = None,
) -> list[CalendarEvent]:
    """Build merged CalendarEvent items for availability and labeled exceptions."""
    raw_events: list[_CalendarRawEvent] = []
    for interval in schedule:
        if not isinstance(interval, dict) or not is_availability_calendar_interval(
            interval
        ):
            continue
        start_utc = _parse_iso_datetime(interval.get("start_time"))
        end_utc = _parse_iso_datetime(interval.get("end_time"))
        if start_utc is None or end_utc is None or start_utc >= end_utc:
            continue

        is_available = _classify_interval_state(interval) == AVAILABILITY_AVAILABLE
        code_id = _parse_optional_int(interval.get("availability_code_id"))
        code = data.availability_codes.get(code_id) if code_id is not None else None
        _, fn_details = _resolve_duty_function_labels(interval, data.duty_functions)
        comments = _optional_str(interval.get("comments"))

        if code is not None:
            summary = code.name
        elif is_available:
            summary = "Available"
        else:
            summary = "Unavailable"

        desc_lines: list[str] = [
            "Status: Available" if is_available else "Status: Unavailable"
        ]
        if code is not None and code.description:
            desc_lines.append(f"Details: {code.description}")
        if fn_details:
            desc_lines.append(f"Functions: {', '.join(fn_details)}")
        if comments is not None:
            desc_lines.append(f"Notes: {comments}")

        raw_events.append(
            _CalendarRawEvent(
                start=dt_util.as_local(start_utc),
                end=dt_util.as_local(end_utc),
                summary=summary,
                description="\n".join(desc_lines),
                location=_resolve_interval_location(
                    interval,
                    data.groups,
                    default_station_name,
                ),
            )
        )

    return _merge_and_filter_events(
        raw_events,
        uid_prefix="availability",
        start_bound=start_bound,
        end_bound=end_bound,
    )


CALENDAR_DESCRIPTIONS: tuple[BrandweerroosterCalendarEntityDescription, ...] = (
    BrandweerroosterCalendarEntityDescription(
        key="duties",
        translation_key="duties",
        initial_color="#e53935",
        events_fn=build_duty_events,
    ),
    BrandweerroosterCalendarEntityDescription(
        key="availability_calendar",
        translation_key="availability_calendar",
        initial_color="#43a047",
        events_fn=build_availability_events,
    ),
)


class BrandweerroosterCalendar(BrandweerroosterEntity, CalendarEntity):
    """Representation of a Brandweerrooster calendar entity."""

    entity_description: BrandweerroosterCalendarEntityDescription

    def __init__(
        self,
        coordinator: BrandweerroosterDataUpdateCoordinator,
        entity_description: BrandweerroosterCalendarEntityDescription,
    ) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator, entity_description.key)
        self.entity_description = entity_description

    def _default_station_name(self) -> str | None:
        """Return the station name for fallback event locations."""
        data = self.coordinator.data
        if data is not None and data.station is not None:
            station_name = _optional_str(data.station.get("name"))
            if station_name is not None:
                return station_name
        return _optional_str(self.coordinator.config_entry.data.get(CONF_STATION_NAME))

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next upcoming calendar event."""
        data = self.coordinator.data
        if data is None:
            return None
        now = dt_util.now()
        events = self.entity_description.events_fn(
            data.schedule,
            data,
            self._default_station_name(),
            now,
            None,
        )
        return events[0] if events else None

    async def async_get_events(
        self,
        hass: HomeAssistant,  # noqa: ARG002
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within the requested datetime range."""
        data = self.coordinator.data
        if data is None:
            return []
        schedule = await self.coordinator.async_get_schedule_for_range(
            start_date,
            end_date,
        )
        return self.entity_description.events_fn(
            schedule,
            data,
            self._default_station_name(),
            dt_util.as_local(start_date),
            dt_util.as_local(end_date),
        )


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Brandweerrooster calendar platform."""
    async_add_entities(
        BrandweerroosterCalendar(entry.runtime_data.coordinator, description)
        for description in CALENDAR_DESCRIPTIONS
    )
