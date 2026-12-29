# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""DataUpdateCoordinator for Brandweerrooster."""

from __future__ import annotations

import asyncio
import math
import re
import time
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, NoReturn, cast
from urllib.parse import urlparse

from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .announcements import parse_announcements
from .api import (
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientError,
    BrandweerroosterApiClientRateLimitError,
    BrandweerroosterApiClientValidationError,
)
from .const import (
    ACTIVE_ALERT_FALLBACK_WINDOW,
    ALERT_FILTER_ALERTED_ONLY,
    ALERT_FILTER_OPTIONS,
    ALERTED_RESPONSE_STATUSES,
    API_REPAIR_FAILURE_THRESHOLD,
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
    CALENDAR_RANGE_CACHE_TTL_SECONDS,
    CONF_ALERT_FILTER,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DEFAULT_ALERT_FILTER,
    DEFAULT_HOST,
    DEFAULT_INCIDENT_RESPONSE_CHANNEL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DEFAULT_SCHEDULE_CHANNEL,
    DOMAIN,
    EVENT_INCIDENT,
    INACTIVE_INCIDENT_STATES,
    INCIDENT_STATS_CACHE_TTL_SECONDS,
    INCIDENT_STATS_MAX_PAGES,
    INCIDENT_STATS_PER_PAGE,
    INCIDENT_STATS_REQUEST_TIMEOUT,
    INCIDENT_TYPE_ALERT,
    LOGGER,
    MAX_SCAN_INTERVAL_MINUTES,
    MAX_SEEN_INCIDENT_IDS,
    MIN_SCAN_INTERVAL_MINUTES,
    build_base_url,
    normalize_host,
)
from .data import (
    BrandweerroosterAvailability,
    BrandweerroosterAvailabilityCode,
    BrandweerroosterAvailabilityRequirement,
    BrandweerroosterCoordinatorData,
    BrandweerroosterDutyFunction,
    BrandweerroosterIncident,
    BrandweerroosterSkill,
    BrandweerroosterTask,
)
from .incident_stats import (
    aggregate_incidents_by_task,
    page_is_older_than,
    resolve_stats_date_range,
)
from .repairs import (
    ISSUE_API_COMMUNICATION_ERROR,
    ISSUE_API_RATE_LIMITED,
    ISSUE_STATION_MISSING_COORDINATES,
    async_create_repair_issue,
    async_delete_repair_issue,
    sanitize_error_placeholder,
)
from .station_availability import (
    build_membership_name_lookup,
    collect_unresolved_user_ids,
    filter_station_availability_requirements,
    needs_membership_lookup,
    parse_availability_requirement_schedule,
    parse_skills,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection, Mapping

    from homeassistant.core import HomeAssistant

    from .api import BrandweerroosterApiClient
    from .data import BrandweerroosterConfigEntry

_UNAVAILABLE_TYPES = frozenset({"unavailable", "absent", "leave", "off_duty"})
_AVAILABLE_TYPES = frozenset(
    {"available", "standby_duty", "on_duty", "duty", "recurring"}
)
_COORDINATES_PAIR_RE = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*$"
)
_EARTH_RADIUS_KM = 6371.0
_MAX_LATITUDE = 90.0
_MAX_LONGITUDE = 180.0
_COORDINATE_PAIR_LEN = 2
_LOOKUP_PER_PAGE = 100
_MAX_LOOKUP_PAGES = 10


def _parse_iso_datetime(raw: Any) -> datetime | None:
    """Parse an ISO-8601 string into a UTC-aware datetime."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _extract_list(
    raw: Any,
    key: str,
    *,
    nested_key: str | None = None,
) -> list[dict[str, Any]]:
    """Extract a list of dicts from either a list or wrapped dict payload."""
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        items = raw.get(key)
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
        if nested_key is not None:
            nested = raw.get(nested_key)
            if isinstance(nested, dict) and isinstance(nested.get(key), list):
                return [item for item in nested[key] if isinstance(item, dict)]
    return []


def _find_station(
    groups: list[dict[str, Any]],
    group_id: int,
) -> dict[str, Any] | None:
    """Find the configured station group in the fetched groups list."""
    for group in groups:
        try:
            if int(group["id"]) == group_id:
                return group
        except KeyError, TypeError, ValueError:
            continue
    return None


def _parse_optional_int(raw: Any) -> int | None:
    """Parse an optional integer value, rejecting booleans and invalid types."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except TypeError, ValueError:
        return None


def resolve_station_group_ids(
    groups: list[dict[str, Any]],
    station_group_id: int,
) -> frozenset[int]:
    """Return the station ID plus all descendant/child crew group IDs."""
    matched: set[int] = {station_group_id}
    parsed_groups: list[tuple[int, int | None, list[int], list[int]]] = []

    for group in groups:
        gid = _parse_optional_int(group.get("id"))
        if gid is None:
            continue
        parent_id = _parse_optional_int(group.get("parent_group_id"))
        descendant_ids = _parse_int_list(group.get("descendant_ids"))
        ancestor_ids = _parse_int_list(group.get("ancestor_ids"))
        parsed_groups.append((gid, parent_id, descendant_ids, ancestor_ids))

        if gid == station_group_id or station_group_id in ancestor_ids:
            matched.add(gid)
            matched.update(descendant_ids)

    changed = True
    while changed:
        changed = False
        for gid, parent_id, descendant_ids, _ in parsed_groups:
            if parent_id in matched:
                before = len(matched)
                matched.add(gid)
                matched.update(descendant_ids)
                if len(matched) > before:
                    changed = True

    return frozenset(matched)


def _parse_assigned_function_ids(raw: Any) -> list[int] | None:
    """Parse assigned_function_ids into a list of integers when present."""
    if not isinstance(raw, list):
        return None
    result: list[int] = []
    for item in raw:
        try:
            result.append(int(item))
        except TypeError, ValueError:
            continue
    return result


def _optional_str(value: Any) -> str | None:
    """Return a non-empty string representation, or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


_MEDIA_MIME_BY_EXTENSION = {
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
}


def normalize_media_url(
    raw: Any,
    *,
    host: str = DEFAULT_HOST,
) -> str | None:
    """Normalize an API media URL into an absolute HTTP(S) URL or None."""
    text = _optional_str(raw)
    if text is None:
        return None
    if text.startswith(("https://", "http://")):
        return text
    if text.startswith("//"):
        return f"https:{text}"
    if text.startswith("/"):
        return f"{build_base_url(host)}{text}"
    return None


def infer_audio_mime_type(url: str) -> str:
    """Infer audio MIME type from a media URL path."""
    path = urlparse(url).path.lower()
    for ext, mime in _MEDIA_MIME_BY_EXTENSION.items():
        if path.endswith(ext):
            return mime
    return "audio/mpeg"


def _optional_float(value: Any) -> float | None:
    """Convert a numeric value to float, or return None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except TypeError, ValueError:
        return None


def _parse_int_list(raw: Any) -> list[int]:
    """Safely convert a list of values to integers."""
    if not isinstance(raw, list):
        return []
    result: list[int] = []
    for item in raw:
        if isinstance(item, bool):
            continue
        try:
            result.append(int(item))
        except TypeError, ValueError:
            continue
    return result


def _parse_str_list(raw: Any) -> list[str]:
    """Safely convert a list of values to non-empty strings."""
    if not isinstance(raw, list):
        return []
    result: list[str] = []
    for item in raw:
        text = _optional_str(item)
        if text is not None:
            result.append(text)
    return result


def _is_alerted_response(item: dict[str, Any]) -> bool:
    """Return True if an incident response entry indicates the user was alerted."""
    if _optional_str(item.get("alerted_at")) is not None:
        return True
    status = _optional_str(item.get("status"))
    return status is not None and status.lower() in ALERTED_RESPONSE_STATUSES


def _extract_my_response_details(
    raw_responses: Any,
    membership_id: int | None,
    user_id: int | None,
) -> tuple[str | None, str | None, bool]:
    """Extract current user's response status, alerted_at, and alerted flag."""
    if not isinstance(raw_responses, list) or (
        membership_id is None and user_id is None
    ):
        return (None, None, False)

    best_priority: tuple[bool, bool] | None = None
    best_status: str | None = None
    best_alerted_at: str | None = None
    any_alerted = False

    for item in raw_responses:
        if not isinstance(item, dict):
            continue
        resp_membership = _parse_optional_int(item.get("membership_id"))
        resp_user = _parse_optional_int(item.get("user_id"))
        is_membership_match = (
            membership_id is not None and resp_membership == membership_id
        )
        is_user_match = user_id is not None and resp_user == user_id
        if not is_membership_match and not is_user_match:
            continue

        item_alerted = _is_alerted_response(item)
        any_alerted = any_alerted or item_alerted
        priority = (item_alerted, is_membership_match)
        if best_priority is None or priority > best_priority:
            best_priority = priority
            raw_status = _optional_str(item.get("status"))
            best_status = raw_status.lower() if raw_status is not None else None
            best_alerted_at = _optional_str(item.get("alerted_at"))

    return (best_status, best_alerted_at, any_alerted)


def _has_incident_responses(raw: dict[str, Any]) -> bool:
    """Return True if raw payload includes a non-empty incident_responses list."""
    responses = raw.get("incident_responses")
    return isinstance(responses, list) and len(responses) > 0


def _should_include_incident(
    incident: BrandweerroosterIncident,
    alert_filter: str,
) -> bool:
    """Return True if the incident satisfies the configured alert filter."""
    if alert_filter == ALERT_FILTER_ALERTED_ONLY:
        return incident.user_was_alerted
    return True


def _validate_coordinates(
    latitude: float | None,
    longitude: float | None,
) -> tuple[float, float] | None:
    """Validate and return finite WGS84 coordinates, or None."""
    if latitude is None or longitude is None:
        return None
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return None
    if not (-_MAX_LATITUDE <= latitude <= _MAX_LATITUDE):
        return None
    if not (-_MAX_LONGITUDE <= longitude <= _MAX_LONGITUDE):
        return None
    return (latitude, longitude)


def _extract_coords_from_mapping(mapping: Any) -> tuple[float, float] | None:
    """Extract validated (latitude, longitude) from a dict-like mapping."""
    if not isinstance(mapping, dict):
        return None
    raw_lat = mapping.get("latitude", mapping.get("lat"))
    raw_lon = mapping.get(
        "longitude",
        mapping.get("lng", mapping.get("lon")),
    )
    return _validate_coordinates(
        _optional_float(raw_lat),
        _optional_float(raw_lon),
    )


def _extract_coords_from_location(raw_location: Any) -> tuple[float, float] | None:
    """Extract coordinates from a location dict, sequence, or coordinate string."""
    if isinstance(raw_location, dict):
        return _extract_coords_from_mapping(raw_location)
    if isinstance(raw_location, list | tuple) and (
        len(raw_location) == _COORDINATE_PAIR_LEN
    ):
        return _validate_coordinates(
            _optional_float(raw_location[0]),
            _optional_float(raw_location[1]),
        )
    if isinstance(raw_location, str):
        match = _COORDINATES_PAIR_RE.match(raw_location)
        if match is not None:
            return _validate_coordinates(
                _optional_float(match.group(1)),
                _optional_float(match.group(2)),
            )
    return None


def _extract_incident_coordinates(
    raw: dict[str, Any],
) -> tuple[float | None, float | None]:
    """Extract (latitude, longitude) from incident address, coordinates, or location."""
    for candidate in (
        _extract_coords_from_mapping(raw.get("address")),
        _extract_coords_from_mapping(raw.get("coordinates")),
        _extract_coords_from_mapping(raw),
        _extract_coords_from_location(raw.get("location")),
    ):
        if candidate is not None:
            return candidate
    return (None, None)


def _build_formatted_address(
    addr: dict[str, Any],
    raw_location: Any,
) -> str | None:
    """Build a human-readable address string from address fields or location."""
    explicit = _optional_str(addr.get("formatted_address"))
    if explicit is not None:
        return explicit

    street = _optional_str(addr.get("street_name"))
    house_number = _optional_str(addr.get("house_number"))
    line1 = _optional_str(addr.get("address_line1"))
    line2 = _optional_str(addr.get("address_line2"))
    postcode = _optional_str(addr.get("postcode"))
    city = _optional_str(addr.get("city"))

    parts: list[str] = []
    if street is not None:
        parts.append(f"{street} {house_number}" if house_number else street)
    elif line1 is not None:
        parts.append(line1)
    if line2 is not None and line2 not in parts:
        parts.append(line2)

    city_part = " ".join(part for part in (postcode, city) if part is not None)
    if city_part:
        parts.append(city_part)

    if parts:
        return ", ".join(parts)

    location_str = _optional_str(raw_location)
    if location_str is not None and _COORDINATES_PAIR_RE.match(location_str) is None:
        return location_str
    return None


def _build_maps_url(
    latitude: float | None,
    longitude: float | None,
) -> str | None:
    """Build a Google Maps link for valid GPS coordinates."""
    if latitude is None or longitude is None:
        return None
    return f"https://www.google.com/maps/search/?api=1&query={latitude},{longitude}"


def _haversine_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    sin_phi = math.sin(d_phi / 2)
    sin_lambda = math.sin(d_lambda / 2)
    a = sin_phi * sin_phi + math.cos(phi1) * math.cos(phi2) * sin_lambda * sin_lambda
    distance = 2 * _EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(distance, 2)


def _resolve_station_coordinates(
    station: dict[str, Any] | None,
) -> tuple[float, float] | None:
    """Extract WGS84 coordinates from the configured station group object."""
    if not isinstance(station, dict):
        return None
    return _extract_coords_from_mapping(
        station.get("coordinates")
    ) or _extract_coords_from_mapping(station)


def _extract_group_tasks(
    groups: list[dict[str, Any]] | None,
    station_group_ids: Collection[int] | None,
) -> list[dict[str, Any]]:
    """Collect embedded tasks from station/crew group dicts."""
    if not groups:
        return []
    result: list[dict[str, Any]] = []
    for group in groups:
        gid = _parse_optional_int(group.get("id"))
        if (
            station_group_ids is not None
            and gid is not None
            and gid not in station_group_ids
        ):
            continue
        raw_embedded = group.get("tasks")
        if isinstance(raw_embedded, list):
            result.extend(item for item in raw_embedded if isinstance(item, dict))
    return result


def parse_tasks(
    raw_tasks: list[dict[str, Any]],
    *,
    groups: list[dict[str, Any]] | None = None,
    station_group_ids: Collection[int] | None = None,
) -> dict[int, BrandweerroosterTask]:
    """Parse and sort tasks (vehicles/roles) from /tasks and embedded groups."""
    parsed_by_id: dict[int, BrandweerroosterTask] = {}
    candidates = [
        *raw_tasks,
        *_extract_group_tasks(groups, station_group_ids),
    ]
    for item in candidates:
        if not isinstance(item, dict):
            continue
        task_id = _parse_optional_int(item.get("id"))
        if task_id is None or task_id in parsed_by_id:
            continue

        task_groups = {
            *_parse_int_list(item.get("station_ids")),
            *_parse_int_list(item.get("group_ids")),
        }
        if (
            station_group_ids is not None
            and task_groups
            and not (task_groups & set(station_group_ids))
        ):
            continue

        raw_alertable = item.get("alertable")
        parsed_by_id[task_id] = BrandweerroosterTask(
            task_id=task_id,
            name=_optional_str(item.get("name")) or f"Task {task_id}",
            description=_optional_str(item.get("description")),
            alertable=raw_alertable if isinstance(raw_alertable, bool) else None,
            order=_parse_optional_int(item.get("order")),
        )

    sorted_tasks = sorted(
        parsed_by_id.values(),
        key=lambda task: (
            task.order is None,
            task.order or 0,
            task.name.lower(),
            task.task_id,
        ),
    )
    return {task.task_id: task for task in sorted_tasks}


def parse_duty_functions(
    raw_functions: list[dict[str, Any]],
) -> dict[int, BrandweerroosterDutyFunction]:
    """Parse and sort standby duty functions from /standby_duty_functions."""
    parsed_by_id: dict[int, BrandweerroosterDutyFunction] = {}
    for item in raw_functions:
        if not isinstance(item, dict):
            continue
        function_id = _parse_optional_int(item.get("id"))
        if function_id is None or function_id in parsed_by_id:
            continue
        raw_active = item.get("active")
        parsed_by_id[function_id] = BrandweerroosterDutyFunction(
            function_id=function_id,
            name=_optional_str(item.get("name")) or f"Function {function_id}",
            short_code=_optional_str(item.get("short_code")),
            active=raw_active if isinstance(raw_active, bool) else None,
            display_order=_parse_optional_int(item.get("display_order")),
        )

    sorted_functions = sorted(
        parsed_by_id.values(),
        key=lambda fn: (
            fn.display_order is None,
            fn.display_order or 0,
            fn.name.lower(),
            fn.function_id,
        ),
    )
    return {fn.function_id: fn for fn in sorted_functions}


def parse_availability_codes(
    raw_codes: list[dict[str, Any]],
) -> dict[int, BrandweerroosterAvailabilityCode]:
    """Parse availability codes from /availability_codes."""
    parsed_by_id: dict[int, BrandweerroosterAvailabilityCode] = {}
    for item in raw_codes:
        if not isinstance(item, dict):
            continue
        code_id = _parse_optional_int(item.get("id"))
        if code_id is None or code_id in parsed_by_id:
            continue
        raw_crewing = item.get("available_for_crewing")
        parsed_by_id[code_id] = BrandweerroosterAvailabilityCode(
            code_id=code_id,
            name=_optional_str(item.get("name")) or f"Code {code_id}",
            short_code=_optional_str(item.get("short_code")),
            description=_optional_str(item.get("description")),
            html_color=_optional_str(item.get("html_color")),
            available_for_crewing=(
                raw_crewing if isinstance(raw_crewing, bool) else None
            ),
        )
    return parsed_by_id


def parse_incident(  # noqa: PLR0913
    raw: dict[str, Any],
    *,
    membership_id: int | None = None,
    user_id: int | None = None,
    station: dict[str, Any] | None = None,
    tasks: Mapping[int, BrandweerroosterTask] | None = None,
    host: str = DEFAULT_HOST,
) -> BrandweerroosterIncident | None:
    """Parse a raw API/WebSocket incident payload into a normalized dataclass."""
    raw_id = raw.get("id")
    if raw_id is None or isinstance(raw_id, bool):
        return None
    try:
        incident_id = int(raw_id)
    except TypeError, ValueError:
        return None

    raw_type = _optional_str(raw.get("type"))
    incident_type = raw_type.lower() if raw_type is not None else INCIDENT_TYPE_ALERT

    address = raw.get("address")
    addr = address if isinstance(address, dict) else {}
    raw_location = raw.get("location")
    raw_backup = raw.get("backup_alert")

    latitude, longitude = _extract_incident_coordinates(raw)
    loc_coords = _extract_coords_from_location(raw_location)
    if isinstance(raw_location, dict | list | tuple) and loc_coords is not None:
        location_str: str | None = f"{loc_coords[0]}, {loc_coords[1]}"
    else:
        location_str = _optional_str(raw_location)

    station_coords = _resolve_station_coordinates(station)
    my_response_status, alerted_at, user_was_alerted = _extract_my_response_details(
        raw.get("incident_responses"),
        membership_id=membership_id,
        user_id=user_id,
    )
    task_ids = _parse_int_list(raw.get("task_ids"))
    task_names = [
        tasks[tid].name for tid in task_ids if tasks is not None and tid in tasks
    ]
    distance_km = (
        _haversine_km(
            station_coords[0],
            station_coords[1],
            latitude,
            longitude,
        )
        if station_coords is not None and latitude is not None and longitude is not None
        else None
    )

    return BrandweerroosterIncident(
        incident_id=incident_id,
        incident_type=incident_type,
        body=_optional_str(raw.get("body")),
        description=_optional_str(raw.get("description")),
        state=_optional_str(raw.get("state")),
        prio=_optional_str(raw.get("prio")),
        created_at=_optional_str(raw.get("created_at")),
        start_time=_optional_str(raw.get("start_time")),
        location=location_str,
        formatted_address=_build_formatted_address(addr, raw_location),
        address_line1=_optional_str(addr.get("address_line1")),
        address_line2=_optional_str(addr.get("address_line2")),
        street_name=_optional_str(addr.get("street_name")),
        house_number=_optional_str(addr.get("house_number")),
        postcode=_optional_str(addr.get("postcode")),
        city=_optional_str(addr.get("city")),
        address_state=_optional_str(addr.get("state")),
        country=_optional_str(addr.get("country")),
        latitude=latitude,
        longitude=longitude,
        maps_url=_build_maps_url(latitude, longitude),
        distance_from_station_km=distance_km,
        groups=_parse_int_list(raw.get("groups")),
        task_ids=task_ids,
        task_names=task_names,
        radio_channels=_parse_str_list(raw.get("radio_channels")),
        message_to_speech_url=normalize_media_url(
            raw.get("message_to_speech_url"),
            host=host,
        ),
        alert_tone_url=normalize_media_url(
            raw.get("alert_tone_url"),
            host=host,
        ),
        tts_repeat_count=_parse_optional_int(raw.get("tts_repeat_count")),
        can_respond_until=_optional_str(raw.get("can_respond_until")),
        external_id=_optional_str(raw.get("external_id")),
        backup_alert=raw_backup if isinstance(raw_backup, bool) else None,
        my_response_status=my_response_status,
        user_was_alerted=user_was_alerted,
        alerted_at=alerted_at,
    )


def _incident_sort_key(
    incident: BrandweerroosterIncident,
) -> tuple[datetime, int]:
    """Return a chronological sort key for incident ordering."""
    created_dt = _parse_iso_datetime(incident.created_at)
    return (
        created_dt if created_dt is not None else datetime.min.replace(tzinfo=UTC),
        incident.incident_id,
    )


def resolve_latest_incident(  # noqa: PLR0913
    incidents: list[dict[str, Any]],
    station_group_ids: Collection[int],
    *,
    membership_id: int | None = None,
    user_id: int | None = None,
    station: dict[str, Any] | None = None,
    tasks: Mapping[int, BrandweerroosterTask] | None = None,
    alert_filter: str = DEFAULT_ALERT_FILTER,
    host: str = DEFAULT_HOST,
) -> BrandweerroosterIncident | None:
    """Resolve the newest incident_alert matching station, crews, and filter."""
    alerts: list[BrandweerroosterIncident] = []
    for raw in incidents:
        incident = parse_incident(
            raw,
            membership_id=membership_id,
            user_id=user_id,
            station=station,
            tasks=tasks,
            host=host,
        )
        if incident is None or incident.incident_type != INCIDENT_TYPE_ALERT:
            continue
        if incident.groups and not any(
            gid in station_group_ids for gid in incident.groups
        ):
            continue
        if not _should_include_incident(incident, alert_filter):
            continue
        alerts.append(incident)

    if not alerts:
        return None
    return max(alerts, key=_incident_sort_key)


def get_incident_active_until(incident: BrandweerroosterIncident) -> datetime | None:
    """Return the UTC timestamp until which an incident alert is considered active."""
    if (
        incident.state is not None
        and incident.state.strip().lower() in INACTIVE_INCIDENT_STATES
    ):
        return None

    can_respond_until = _parse_iso_datetime(incident.can_respond_until)
    if can_respond_until is not None:
        return can_respond_until

    for fallback_field in (incident.created_at, incident.start_time):
        fallback_dt = _parse_iso_datetime(fallback_field)
        if fallback_dt is not None:
            return fallback_dt + ACTIVE_ALERT_FALLBACK_WINDOW

    return None


def is_incident_active(
    incident: BrandweerroosterIncident | None,
    now: datetime,
) -> bool:
    """Return True if the incident is currently within its active alert window."""
    if incident is None:
        return False
    active_until = get_incident_active_until(incident)
    if active_until is None:
        return False
    now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
    return now_utc < active_until


def incident_state_attributes(
    incident: BrandweerroosterIncident,
) -> dict[str, Any]:
    """Build Home Assistant entity state attributes for an incident."""
    payload = asdict(incident)
    payload["type"] = payload.pop("incident_type")
    return payload


def availability_state_attributes(
    data: BrandweerroosterCoordinatorData,
) -> dict[str, Any]:
    """Build Home Assistant entity state attributes for current availability."""
    availability = data.availability
    attributes: dict[str, Any] = {
        "start_time": availability.start_time,
        "end_time": availability.end_time,
        "schedule_type": availability.schedule_type,
        "standby_duty": availability.standby_duty,
        "next_change": availability.next_change,
    }
    if availability.assigned_function_ids is not None:
        attributes["assigned_function_ids"] = availability.assigned_function_ids
    if data.station is not None and data.station.get("name") is not None:
        attributes["station_name"] = data.station["name"]
    return attributes


def station_location_attributes(
    data: BrandweerroosterCoordinatorData,
) -> dict[str, Any]:
    """Build Home Assistant entity state attributes for the station location."""
    attributes: dict[str, Any] = {}
    if data.station is not None:
        station_name = _optional_str(data.station.get("name"))
        if station_name is not None:
            attributes["station_name"] = station_name
        group_id = _parse_optional_int(data.station.get("id"))
        if group_id is not None:
            attributes["group_id"] = group_id

    coords = _resolve_station_coordinates(data.station)
    if coords is not None:
        attributes["latitude"] = coords[0]
        attributes["longitude"] = coords[1]
    return attributes


def ensure_local_datetime(value: datetime) -> datetime:
    """Attach HA local timezone if naive, otherwise convert to HA local timezone."""
    if value.tzinfo is None:
        return value.replace(tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_local(value)


def resolve_default_availability_end_time(
    availability: BrandweerroosterAvailability | None,
    now: datetime,
) -> datetime:
    """Return next scheduled change if in the future, else end of current local day."""
    now_local = ensure_local_datetime(now)
    now_utc = dt_util.as_utc(now_local)
    if availability is not None and availability.next_change is not None:
        parsed_next = _parse_iso_datetime(availability.next_change)
        if parsed_next is not None and parsed_next > now_utc:
            return dt_util.as_local(parsed_next)
    return (now_local + timedelta(days=1)).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )


def _classify_interval_state(interval: dict[str, Any]) -> str | None:
    """Determine normalized availability state from a schedule interval."""
    available = interval.get("available")
    if isinstance(available, bool):
        return AVAILABILITY_AVAILABLE if available else AVAILABILITY_UNAVAILABLE

    for field in ("status", "type"):
        raw_value = interval.get(field)
        if isinstance(raw_value, str):
            normalized = raw_value.strip().lower()
            if normalized in _UNAVAILABLE_TYPES:
                return AVAILABILITY_UNAVAILABLE
            if normalized in _AVAILABLE_TYPES:
                return AVAILABILITY_AVAILABLE

    return None


def resolve_availability(
    schedule: list[dict[str, Any]],
    now: datetime,
) -> BrandweerroosterAvailability:
    """Resolve current availability and next change from schedule intervals."""
    now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)

    parsed_intervals: list[tuple[datetime, datetime, dict[str, Any]]] = []
    for interval in schedule:
        start_dt = _parse_iso_datetime(interval.get("start_time"))
        end_dt = _parse_iso_datetime(interval.get("end_time"))
        if start_dt is not None and end_dt is not None and start_dt < end_dt:
            parsed_intervals.append((start_dt, end_dt, interval))

    parsed_intervals.sort(key=lambda item: item[0])

    for start_dt, end_dt, interval in parsed_intervals:
        if start_dt <= now_utc < end_dt:
            raw_type = interval.get("type")
            raw_standby = interval.get("standby_duty")
            return BrandweerroosterAvailability(
                state=_classify_interval_state(interval),
                interval=interval,
                start_time=str(interval["start_time"]),
                end_time=str(interval["end_time"]),
                schedule_type=str(raw_type) if raw_type is not None else None,
                standby_duty=raw_standby if isinstance(raw_standby, bool) else None,
                assigned_function_ids=_parse_assigned_function_ids(
                    interval.get("assigned_function_ids")
                ),
                next_change=str(interval["end_time"]),
            )

    future_interval = next(
        (item for item in parsed_intervals if item[0] > now_utc),
        None,
    )
    next_change = (
        str(future_interval[2]["start_time"]) if future_interval is not None else None
    )
    return BrandweerroosterAvailability(
        state=AVAILABILITY_UNAVAILABLE,
        next_change=next_change,
    )


def resolve_scan_interval(options: Mapping[str, Any]) -> timedelta:
    """Resolve the configured polling interval from config entry options."""
    raw_value = options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES)
    if raw_value is None or isinstance(raw_value, bool):
        return DEFAULT_SCAN_INTERVAL
    try:
        minutes = int(raw_value)
    except TypeError, ValueError:
        return DEFAULT_SCAN_INTERVAL
    clamped = max(MIN_SCAN_INTERVAL_MINUTES, min(MAX_SCAN_INTERVAL_MINUTES, minutes))
    return timedelta(minutes=clamped)


class BrandweerroosterDataUpdateCoordinator(
    DataUpdateCoordinator[BrandweerroosterCoordinatorData],
):
    """Class to manage fetching data from the Brandweerrooster API."""

    config_entry: BrandweerroosterConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: BrandweerroosterConfigEntry,
        client: BrandweerroosterApiClient,
    ) -> None:
        """Initialize the Brandweerrooster data update coordinator."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=f"{DOMAIN} ({config_entry.title})",
            update_interval=resolve_scan_interval(config_entry.options),
            config_entry=config_entry,
        )
        self.client = client
        self._seen_incident_ids: dict[int, None] = {}
        self.availability_from: datetime | None = None
        self.availability_to: datetime | None = None
        self._schedule_range_cache: dict[
            tuple[str, str], tuple[float, list[dict[str, Any]]]
        ] = {}
        self._schedule_range_inflight: dict[
            tuple[str, str], asyncio.Task[list[dict[str, Any]]]
        ] = {}
        self._incident_stats_cache: dict[
            tuple[str, str], tuple[float, dict[str, Any]]
        ] = {}
        self._incident_stats_inflight: dict[
            tuple[str, str], asyncio.Task[dict[str, Any]]
        ] = {}
        self._consecutive_comm_errors = 0

    def _clear_connection_issues(self) -> None:
        """Reset communication failure counter and clear connection repair issues."""
        self._consecutive_comm_errors = 0
        async_delete_repair_issue(
            self.hass, ISSUE_API_RATE_LIMITED, self.config_entry.entry_id
        )
        async_delete_repair_issue(
            self.hass, ISSUE_API_COMMUNICATION_ERROR, self.config_entry.entry_id
        )

    def _report_rate_limit_issue(self) -> None:
        """Raise the rate-limit repair issue and clear generic communication errors."""
        async_delete_repair_issue(
            self.hass, ISSUE_API_COMMUNICATION_ERROR, self.config_entry.entry_id
        )
        scan_minutes = max(
            MIN_SCAN_INTERVAL_MINUTES,
            round(
                resolve_scan_interval(self.config_entry.options).total_seconds() / 60
            ),
        )
        async_create_repair_issue(
            self.hass,
            self.config_entry,
            ISSUE_API_RATE_LIMITED,
            severity=ir.IssueSeverity.WARNING,
            is_fixable=False,
            extra_placeholders={"scan_interval": str(scan_minutes)},
        )

    def _report_communication_error_issue(
        self,
        exception: BrandweerroosterApiClientError,
    ) -> None:
        """Raise a communication repair issue after consecutive API failures."""
        self._consecutive_comm_errors += 1
        if self._consecutive_comm_errors >= API_REPAIR_FAILURE_THRESHOLD:
            async_create_repair_issue(
                self.hass,
                self.config_entry,
                ISSUE_API_COMMUNICATION_ERROR,
                severity=ir.IssueSeverity.ERROR,
                is_fixable=True,
                extra_placeholders={"error": sanitize_error_placeholder(exception)},
            )

    def _sync_station_coordinates_issue(
        self,
        station: dict[str, Any] | None,
    ) -> None:
        """Create or clear the missing station GPS coordinates repair issue."""
        if _resolve_station_coordinates(station) is None:
            async_create_repair_issue(
                self.hass,
                self.config_entry,
                ISSUE_STATION_MISSING_COORDINATES,
                severity=ir.IssueSeverity.WARNING,
                is_fixable=False,
            )
        else:
            async_delete_repair_issue(
                self.hass,
                ISSUE_STATION_MISSING_COORDINATES,
                self.config_entry.entry_id,
            )

    def set_availability_from(self, value: datetime) -> None:
        """Store the selected start date/time for availability updates."""
        self.availability_from = ensure_local_datetime(value)

    def set_availability_to(self, value: datetime) -> None:
        """Store the selected end date/time for availability updates."""
        self.availability_to = ensure_local_datetime(value)

    @property
    def host(self) -> str:
        """Return the normalized API hostname for this config entry."""
        return normalize_host(self.config_entry.data.get(CONF_HOST))

    @property
    def seen_incident_count(self) -> int:
        """Return the number of deduplicated incident IDs cached in memory."""
        return len(self._seen_incident_ids)

    @property
    def schedule_range_cache_size(self) -> int:
        """Return the number of cached calendar schedule date ranges."""
        return len(self._schedule_range_cache)

    @property
    def alert_filter(self) -> str:
        """Return the configured alert filter option for this station."""
        value = self.config_entry.options.get(CONF_ALERT_FILTER, DEFAULT_ALERT_FILTER)
        if value in ALERT_FILTER_OPTIONS:
            return str(value)
        return DEFAULT_ALERT_FILTER

    def _mark_incident_seen(self, incident_id: int) -> bool:
        """Record an incident ID if unseen; return False when already seen."""
        if incident_id in self._seen_incident_ids:
            return False
        self._seen_incident_ids[incident_id] = None
        while len(self._seen_incident_ids) > MAX_SEEN_INCIDENT_IDS:
            oldest_id = next(iter(self._seen_incident_ids))
            del self._seen_incident_ids[oldest_id]
        return True

    def _build_incident_event_data(
        self,
        incident: BrandweerroosterIncident,
    ) -> dict[str, Any]:
        """Build the Home Assistant bus event payload for a new incident."""
        station_name = str(
            self.config_entry.data.get(CONF_STATION_NAME, self.config_entry.title)
        )
        return {
            "entry_id": self.config_entry.entry_id,
            "group_id": int(self.config_entry.data[CONF_GROUP_ID]),
            "station_name": station_name,
            **asdict(incident),
        }

    def _parse_incident_for_entry(
        self,
        raw_incident: dict[str, Any],
    ) -> BrandweerroosterIncident | None:
        """Parse an incident payload using this coordinator's configured context."""
        return parse_incident(
            raw_incident,
            membership_id=_parse_optional_int(
                self.config_entry.data.get(CONF_MEMBERSHIP_ID)
            ),
            user_id=_parse_optional_int(self.config_entry.data.get(CONF_USER_ID)),
            station=self.data.station if self.data is not None else None,
            tasks=self.data.tasks if self.data is not None else None,
            host=self.host,
        )

    async def _async_enrich_ws_incident(
        self,
        raw_incident: dict[str, Any],
        incident: BrandweerroosterIncident,
        *,
        require_responses: bool = False,
    ) -> tuple[dict[str, Any], BrandweerroosterIncident, bool]:
        """Fetch full incident details via REST when WS lacks location or responses."""
        needs_location = (
            incident.latitude is None
            or incident.longitude is None
            or incident.formatted_address is None
        )
        needs_tts = incident.message_to_speech_url is None
        needs_responses = require_responses and not _has_incident_responses(
            raw_incident
        )
        if not needs_location and not needs_tts and not needs_responses:
            return raw_incident, incident, False

        try:
            enriched_raw = await self.client.async_get_incident(incident.incident_id)
        except BrandweerroosterApiClientError as exception:
            LOGGER.debug(
                "Could not enrich WebSocket incident %s via REST: %s",
                incident.incident_id,
                exception,
            )
            return raw_incident, incident, True

        if not isinstance(enriched_raw, dict):
            return raw_incident, incident, True

        merged_raw = {**raw_incident, **enriched_raw}
        enriched = self._parse_incident_for_entry(merged_raw)
        if enriched is None:
            return raw_incident, incident, True
        return merged_raw, enriched, True

    async def async_handle_ws_incident(self, raw_incident: dict[str, Any]) -> bool:
        """Process a real-time incident from WebSocket only on first appearance."""
        incident = self._parse_incident_for_entry(raw_incident)
        if incident is None:
            return False

        if incident.incident_type != INCIDENT_TYPE_ALERT:
            LOGGER.debug(
                "Ignoring non-alert WebSocket incident %s (type=%s)",
                incident.incident_id,
                incident.incident_type,
            )
            return False

        group_id = int(self.config_entry.data[CONF_GROUP_ID])
        station_group_ids = (
            self.data.station_group_ids
            if (self.data is not None and self.data.station_group_ids)
            else frozenset({group_id})
        )
        if incident.groups and not any(
            gid in station_group_ids for gid in incident.groups
        ):
            LOGGER.debug(
                "Ignoring WebSocket incident %s for non-matching groups %s "
                "(station groups: %s)",
                incident.incident_id,
                incident.groups,
                sorted(station_group_ids),
            )
            return False

        if incident.incident_id in self._seen_incident_ids:
            LOGGER.debug(
                "Ignoring duplicate update for already-seen incident %s",
                incident.incident_id,
            )
            return False

        enriched_via_rest = False
        alert_filter = self.alert_filter
        if alert_filter == ALERT_FILTER_ALERTED_ONLY and not _should_include_incident(
            incident, alert_filter
        ):
            if not _has_incident_responses(raw_incident):
                (
                    raw_incident,
                    incident,
                    enriched_via_rest,
                ) = await self._async_enrich_ws_incident(
                    raw_incident,
                    incident,
                    require_responses=True,
                )
            if not _should_include_incident(incident, alert_filter):
                LOGGER.debug(
                    "Ignoring WebSocket incident %s because user was not alerted",
                    incident.incident_id,
                )
                return False

        self._mark_incident_seen(incident.incident_id)
        self._incident_stats_cache.clear()

        if not enriched_via_rest:
            raw_incident, incident, _ = await self._async_enrich_ws_incident(
                raw_incident,
                incident,
            )

        if self.data is not None:
            updated_incidents = [
                raw_incident,
                *[
                    item
                    for item in self.data.incidents
                    if item.get("id") != incident.incident_id
                ],
            ]
            self.async_set_updated_data(
                replace(
                    self.data,
                    incidents=updated_incidents,
                    latest_incident=incident,
                )
            )

        self.hass.bus.async_fire(
            EVENT_INCIDENT,
            self._build_incident_event_data(incident),
        )
        return True

    def _raise_action_error(
        self,
        exception: BrandweerroosterApiClientError,
        translation_key: str,
    ) -> NoReturn:
        """Translate API client errors from user actions into HomeAssistantError."""
        if isinstance(exception, BrandweerroosterApiClientAuthenticationError):
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="authentication_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception
        if isinstance(exception, BrandweerroosterApiClientValidationError):
            details = exception.schedule_warnings or exception.validation_errors
            if details is not None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="api_validation_error_with_details",
                    translation_placeholders={
                        "error": str(exception),
                        "details": str(details),
                    },
                ) from exception
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="api_validation_error",
                translation_placeholders={"error": str(exception)},
            ) from exception
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders={"error": str(exception)},
        ) from exception

    async def async_set_availability(  # noqa: PLR0913
        self,
        *,
        available: bool | None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        duration: timedelta | None = None,
        comments: str | None = None,
        availability_code_id: int | None = None,
        ignore_schedule_warnings: bool = True,
        channel: str = DEFAULT_SCHEDULE_CHANNEL,
    ) -> dict[str, Any]:
        """Update membership availability in Brandweerrooster and refresh data."""
        if end_time is not None and duration is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="end_time_and_duration_exclusive",
            )

        resolved_start = (
            ensure_local_datetime(start_time)
            if start_time is not None
            else dt_util.now().replace(microsecond=0)
        )
        if end_time is not None:
            resolved_end = ensure_local_datetime(end_time)
        elif duration is not None:
            resolved_end = resolved_start + duration
        else:
            current_availability = (
                self.data.availability if self.data is not None else None
            )
            resolved_end = resolve_default_availability_end_time(
                current_availability,
                resolved_start,
            )

        if resolved_end <= resolved_start:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="end_time_before_start_time",
            )

        membership_id = int(self.config_entry.data[CONF_MEMBERSHIP_ID])
        try:
            result = await self.client.async_create_schedule_exception(
                membership_id=membership_id,
                start_time=resolved_start,
                end_time=resolved_end,
                available=available,
                comments=comments,
                availability_code_id=availability_code_id,
                ignore_schedule_warnings=ignore_schedule_warnings,
                channel=channel,
            )
        except BrandweerroosterApiClientError as exception:
            self._raise_action_error(exception, "availability_update_failed")

        self._schedule_range_cache.clear()
        await self.async_request_refresh()
        return result

    async def async_get_schedule_for_range(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, Any]]:
        """Fetch membership schedule intervals for a date range with caching."""
        start_local = ensure_local_datetime(start_date)
        aligned_start = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
        end_local = ensure_local_datetime(end_date)
        aligned_end = end_local.replace(hour=0, minute=0, second=0, microsecond=0)
        if aligned_end < end_local:
            aligned_end += timedelta(days=1)
        if aligned_end <= aligned_start:
            aligned_end = aligned_start + timedelta(days=1)

        cache_key = (aligned_start.isoformat(), aligned_end.isoformat())
        cached = self._schedule_range_cache.get(cache_key)
        if cached is not None:
            cached_at, intervals = cached
            if (time.monotonic() - cached_at) < CALENDAR_RANGE_CACHE_TTL_SECONDS:
                return intervals

        existing_task = self._schedule_range_inflight.get(cache_key)
        if existing_task is not None:
            return await asyncio.shield(existing_task)

        membership_id = int(self.config_entry.data[CONF_MEMBERSHIP_ID])

        async def _fetch_range() -> list[dict[str, Any]]:
            try:
                raw_schedule = await self.client.async_get_membership_schedule(
                    membership_id,
                    start_time=aligned_start,
                    end_time=aligned_end,
                )
            except BrandweerroosterApiClientError as exception:
                self._raise_action_error(exception, "schedule_fetch_failed")

            intervals = _extract_list(
                raw_schedule,
                "intervals",
                nested_key="combined_schedule",
            )
            self._schedule_range_cache[cache_key] = (time.monotonic(), intervals)
            return intervals

        task = asyncio.create_task(_fetch_range())
        self._schedule_range_inflight[cache_key] = task
        try:
            return await task
        finally:
            self._schedule_range_inflight.pop(cache_key, None)

    async def async_respond_to_incident(
        self,
        *,
        status: str,
        incident_id: int | None = None,
        channel: str = DEFAULT_INCIDENT_RESPONSE_CHANNEL,
    ) -> dict[str, Any]:
        """Confirm or decline attendance for the active or specified incident."""
        latest = self.data.latest_incident if self.data is not None else None
        if incident_id is None:
            if latest is None or not is_incident_active(latest, dt_util.utcnow()):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="no_active_incident",
                )
            target_incident_id = latest.incident_id
        else:
            target_incident_id = incident_id

        membership_id = int(self.config_entry.data[CONF_MEMBERSHIP_ID])
        try:
            result = await self.client.async_respond_to_incident(
                incident_id=target_incident_id,
                status=status,
                membership_id=membership_id,
                channel=channel,
            )
        except BrandweerroosterApiClientError as exception:
            self._raise_action_error(exception, "incident_response_failed")

        resolved_status = (
            _optional_str(result.get("status")) if isinstance(result, dict) else None
        ) or status
        if (
            self.data is not None
            and latest is not None
            and latest.incident_id == target_incident_id
        ):
            self.async_set_updated_data(
                replace(
                    self.data,
                    latest_incident=replace(
                        latest,
                        my_response_status=resolved_status.lower(),
                    ),
                )
            )

        return result

    async def async_get_incident_tts_url(
        self,
        incident_id: int | None = None,
    ) -> str:
        """Resolve the TTS audio URL for the latest or specified incident."""
        latest = self.data.latest_incident if self.data is not None else None
        if incident_id is None:
            if latest is None or latest.message_to_speech_url is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="no_tts_url_latest_incident",
                )
            return latest.message_to_speech_url

        if (
            latest is not None
            and latest.incident_id == incident_id
            and latest.message_to_speech_url is not None
        ):
            return latest.message_to_speech_url

        try:
            raw_incident = await self.client.async_get_incident(incident_id)
        except BrandweerroosterApiClientError as exception:
            self._raise_action_error(exception, "incident_tts_fetch_failed")

        parsed = (
            self._parse_incident_for_entry(raw_incident)
            if isinstance(raw_incident, dict)
            else None
        )
        if parsed is None or parsed.message_to_speech_url is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_tts_url_for_incident",
                translation_placeholders={"incident_id": str(incident_id)},
            )
        return parsed.message_to_speech_url

    async def _async_fetch_station_details(
        self,
        group_id: int,
        station: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        """Fetch /groups/{id} when station coordinates are missing from /groups."""
        if _resolve_station_coordinates(station) is not None:
            return station
        try:
            detail = await self.client.async_get_group(group_id)
        except BrandweerroosterApiClientError as exception:
            LOGGER.debug(
                "Could not fetch station details for group %s: %s",
                group_id,
                exception,
            )
            return station
        if not isinstance(detail, dict):
            return station
        return {**(station or {}), **detail}

    async def _async_fetch_soft_list(
        self,
        fetcher: Callable[[], Awaitable[Any]],
        key: str,
        label: str,
        group_id: int,
    ) -> list[dict[str, Any]]:
        """Fetch an auxiliary list endpoint, failing softly if unavailable."""
        try:
            raw = await fetcher()
        except BrandweerroosterApiClientError as exception:
            LOGGER.debug(
                "Could not fetch %s for station %s: %s",
                label,
                group_id,
                exception,
            )
            return []
        return _extract_list(raw, key)

    async def _async_fetch_tasks(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch tasks (vehicles) for the station, failing softly if unavailable."""
        return await self._async_fetch_soft_list(
            lambda: self.client.async_get_tasks(group_id=group_id),
            "tasks",
            "tasks",
            group_id,
        )

    async def _async_fetch_duty_functions(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch standby duty functions for the station, failing softly on errors."""
        return await self._async_fetch_soft_list(
            lambda: self.client.async_get_standby_duty_functions(group_id=group_id),
            "standby_duty_functions",
            "standby duty functions",
            group_id,
        )

    async def _async_fetch_availability_codes(
        self, group_id: int
    ) -> list[dict[str, Any]]:
        """Fetch availability codes for the station, failing softly if unavailable."""
        return await self._async_fetch_soft_list(
            lambda: self.client.async_get_availability_codes(group_id=group_id),
            "availability_codes",
            "availability codes",
            group_id,
        )

    async def _async_fetch_skills(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch skills/competencies for the station, failing softly if unavailable."""
        return await self._async_fetch_soft_list(
            lambda: self.client.async_get_skills(group_id=group_id),
            "skills",
            "skills",
            group_id,
        )

    async def _async_fetch_announcements(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch station announcements, failing softly if unavailable."""
        return await self._async_fetch_soft_list(
            lambda: self.client.async_get_announcements(group_id=group_id),
            "announcements",
            "announcements",
            group_id,
        )

    async def _async_fetch_availability_requirements(
        self, group_id: int
    ) -> list[dict[str, Any]] | None:
        """Fetch station availability requirements; return None on API failure."""
        try:
            raw = await self.client.async_get_availability_requirements()
        except BrandweerroosterApiClientError as exception:
            LOGGER.debug(
                "Could not fetch availability requirements for station %s: %s",
                group_id,
                exception,
            )
            return None
        return _extract_list(raw, "availability_requirements")

    async def _async_fetch_paginated_list(
        self,
        fetcher: Callable[[int, int], Awaitable[Any]],
        key: str,
        label: str,
        group_id: int | None,
    ) -> list[dict[str, Any]]:
        """Fetch a paginated auxiliary list endpoint, failing softly on errors."""
        items: list[dict[str, Any]] = []
        for page in range(1, _MAX_LOOKUP_PAGES + 1):
            try:
                raw = await fetcher(page, _LOOKUP_PER_PAGE)
            except BrandweerroosterApiClientError as exception:
                LOGGER.debug(
                    "Could not fetch %s (page %s) for station %s: %s",
                    label,
                    page,
                    group_id,
                    exception,
                )
                break
            page_items = _extract_list(raw, key)
            if not page_items:
                break
            items.extend(page_items)
            if len(page_items) < _LOOKUP_PER_PAGE:
                break
        return items

    async def _async_fetch_memberships(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch station memberships for name resolution, failing softly on errors."""
        return await self._async_fetch_paginated_list(
            lambda page, per_page: self.client.async_get_memberships(
                group_id=group_id,
                page=page,
                per_page=per_page,
            ),
            "memberships",
            "memberships",
            group_id,
        )

    async def _async_fetch_users(
        self,
        group_id: int | None,
        *,
        ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch users for name resolution, failing softly on errors."""
        return await self._async_fetch_paginated_list(
            lambda page, per_page: self.client.async_get_users(
                group_id=group_id,
                ids=ids,
                page=page,
                per_page=per_page,
            ),
            "users",
            "users",
            group_id,
        )

    async def _async_resolve_member_name_lookups(
        self,
        group_id: int,
        current_user: dict[str, Any] | None,
    ) -> tuple[dict[int, str], dict[int, str]]:
        """Fetch station memberships/users and build ID -> display name lookups."""
        raw_memberships, raw_users = await asyncio.gather(
            self._async_fetch_memberships(group_id),
            self._async_fetch_users(group_id),
        )
        all_users: list[dict[str, Any]] = []
        if isinstance(current_user, dict):
            all_users.append(current_user)
        all_users.extend(raw_users)

        by_membership_id, by_user_id = build_membership_name_lookup(
            raw_memberships,
            all_users,
        )
        missing_user_ids = collect_unresolved_user_ids(
            raw_memberships,
            by_user_id.keys(),
        )
        if missing_user_ids:
            extra_users = await self._async_fetch_users(
                None,
                ids=missing_user_ids[:_LOOKUP_PER_PAGE],
            )
            if extra_users:
                all_users.extend(extra_users)
                by_membership_id, by_user_id = build_membership_name_lookup(
                    raw_memberships,
                    all_users,
                )

        if not by_membership_id and raw_memberships:
            LOGGER.debug(
                "Could not resolve user names for station %s "
                "(memberships=%s, users=%s, sample_membership_keys=%s, "
                "sample_user_keys=%s)",
                group_id,
                len(raw_memberships),
                len(all_users),
                sorted(raw_memberships[0].keys()) if raw_memberships else [],
                sorted(all_users[0].keys()) if all_users else [],
            )
        return by_membership_id, by_user_id

    async def _async_fetch_requirement_schedule(
        self, requirement_id: int
    ) -> dict[str, Any] | None:
        """Fetch schedule intervals for one availability requirement, softly."""
        try:
            raw = await self.client.async_get_availability_requirement_schedule(
                requirement_id
            )
        except BrandweerroosterApiClientError as exception:
            LOGGER.debug(
                "Could not fetch schedule for availability requirement %s: %s",
                requirement_id,
                exception,
            )
            return None
        return raw if isinstance(raw, dict) else None

    async def _async_build_availability_requirements(  # noqa: PLR0913
        self,
        *,
        group_id: int,
        raw_requirements: list[dict[str, Any]],
        skills: dict[int, BrandweerroosterSkill],
        station_group_ids: frozenset[int],
        tasks: dict[int, BrandweerroosterTask],
        now: datetime,
        current_user: dict[str, Any] | None = None,
    ) -> tuple[dict[int, BrandweerroosterAvailabilityRequirement], frozenset[int]]:
        """Fetch schedules and parse current staffing per availability requirement."""
        filtered = filter_station_availability_requirements(
            raw_requirements,
            station_group_ids=station_group_ids,
            station_task_ids=tasks.keys(),
        )
        if not filtered:
            return ({}, frozenset())

        req_ids = [int(item["id"]) for item in filtered]
        schedules = await asyncio.gather(
            *(self._async_fetch_requirement_schedule(req_id) for req_id in req_ids)
        )
        synced_schedule_ids = frozenset(
            req_id
            for req_id, raw_schedule in zip(req_ids, schedules, strict=True)
            if isinstance(raw_schedule, dict)
        )

        by_membership_id: dict[int, str] = {}
        by_user_id: dict[int, str] = {}
        if needs_membership_lookup(schedules, now):
            (
                by_membership_id,
                by_user_id,
            ) = await self._async_resolve_member_name_lookups(group_id, current_user)

        parsed_by_id: dict[int, BrandweerroosterAvailabilityRequirement] = {}
        for raw_req, raw_schedule in zip(filtered, schedules, strict=True):
            parsed = parse_availability_requirement_schedule(
                raw_req,
                raw_schedule,
                now,
                skills=skills,
                membership_names_by_id=by_membership_id,
                user_names_by_id=by_user_id,
                host=self.host,
            )
            if parsed is not None:
                parsed_by_id[parsed.requirement_id] = parsed
        return (parsed_by_id, synced_schedule_ids)

    async def _async_fetch_incidents_page(self, page: int) -> Any:
        """Fetch one incidents page with a single retry on transient comm errors."""
        try:
            return await self.client.async_get_incidents(
                page=page,
                per_page=INCIDENT_STATS_PER_PAGE,
                request_timeout=INCIDENT_STATS_REQUEST_TIMEOUT,
            )
        except BrandweerroosterApiClientCommunicationError as exception:
            LOGGER.debug(
                "Retrying incidents stats page %s after transient error: %s",
                page,
                exception,
            )
            await asyncio.sleep(0.5)
            return await self.client.async_get_incidents(
                page=page,
                per_page=INCIDENT_STATS_PER_PAGE,
                request_timeout=INCIDENT_STATS_REQUEST_TIMEOUT,
            )

    async def _async_collect_incidents_since(
        self,
        start_utc: datetime,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Paginate /incidents until start_utc, EOF, or INCIDENT_STATS_MAX_PAGES."""
        collected: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        effective_page_size = INCIDENT_STATS_PER_PAGE

        for page in range(1, INCIDENT_STATS_MAX_PAGES + 1):
            try:
                raw_page = await self._async_fetch_incidents_page(page)
            except BrandweerroosterApiClientCommunicationError as exception:
                if collected:
                    LOGGER.warning(
                        "Stopping incident stats pagination at page %s after error "
                        "(returning %s collected incidents): %s",
                        page,
                        len(collected),
                        exception,
                    )
                    return collected, True
                self._raise_action_error(exception, "incident_stats_fetch_failed")
            except BrandweerroosterApiClientError as exception:
                self._raise_action_error(exception, "incident_stats_fetch_failed")

            page_items = _extract_list(raw_page, "incidents")
            if not page_items:
                return collected, False
            if page == 1 and len(page_items) in {20, 25, 50, 100}:
                effective_page_size = len(page_items)

            new_items = 0
            for item in page_items:
                item_id = _parse_optional_int(item.get("id"))
                if item_id is not None and item_id in seen_ids:
                    continue
                if item_id is not None:
                    seen_ids.add(item_id)
                collected.append(item)
                new_items += 1

            if new_items == 0 or page_is_older_than(page_items, start_utc):
                return collected, False
            if len(page_items) < effective_page_size:
                return collected, False

        return collected, True

    async def async_get_incident_stats(
        self,
        *,
        preset: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Fetch paginated incidents and aggregate counts per task for a range."""
        start_local, end_local, resolved_preset = resolve_stats_date_range(
            dt_util.now(),
            preset=preset,
            start_time=start_time,
            end_time=end_time,
        )
        cache_key = (
            start_local.replace(second=0, microsecond=0).isoformat(),
            end_local.replace(second=0, microsecond=0).isoformat(),
        )
        cached = self._incident_stats_cache.get(cache_key)
        if cached is not None:
            cached_at, payload = cached
            if (time.monotonic() - cached_at) < INCIDENT_STATS_CACHE_TTL_SECONDS:
                return {**payload, "preset": resolved_preset}

        existing_task = self._incident_stats_inflight.get(cache_key)
        if existing_task is not None:
            payload = await asyncio.shield(existing_task)
            return {**payload, "preset": resolved_preset}

        start_utc = start_local.astimezone(UTC)
        group_id = int(self.config_entry.data[CONF_GROUP_ID])
        station_group_ids = (
            self.data.station_group_ids
            if (self.data is not None and self.data.station_group_ids)
            else frozenset({group_id})
        )
        tasks = self.data.tasks if self.data is not None else {}
        station_name = str(
            self.config_entry.data.get(CONF_STATION_NAME, self.config_entry.title)
        )

        async def _fetch_stats() -> dict[str, Any]:
            collected, truncated = await self._async_collect_incidents_since(start_utc)
            result = aggregate_incidents_by_task(
                collected,
                start_time=start_local,
                end_time=end_local,
                station_group_ids=station_group_ids,
                tasks=tasks,
                truncated=truncated,
            )
            result["entry_id"] = self.config_entry.entry_id
            result["station_name"] = station_name
            result["preset"] = resolved_preset
            self._incident_stats_cache[cache_key] = (time.monotonic(), result)
            return result

        task = asyncio.create_task(_fetch_stats())
        self._incident_stats_inflight[cache_key] = task
        try:
            return await task
        finally:
            self._incident_stats_inflight.pop(cache_key, None)

    async def _async_update_data(self) -> BrandweerroosterCoordinatorData:
        """Update data via the Brandweerrooster API client."""
        self._schedule_range_cache.clear()
        self._incident_stats_cache.clear()
        membership_id = int(self.config_entry.data[CONF_MEMBERSHIP_ID])
        user_id = _parse_optional_int(self.config_entry.data.get(CONF_USER_ID))
        group_id = int(self.config_entry.data[CONF_GROUP_ID])

        try:
            # Fetch current user first so OAuth2 token acquisition/refresh happens once
            # before concurrent endpoint requests run.
            user = await self.client.async_get_current_user()
            (
                groups_raw,
                schedule_raw,
                incidents_raw,
                raw_tasks,
                raw_duty_functions,
                raw_availability_codes,
                raw_skills,
                raw_requirements,
                raw_announcements,
            ) = await asyncio.gather(
                self.client.async_get_groups(),
                self.client.async_get_membership_schedule(membership_id),
                self.client.async_get_incidents(),
                self._async_fetch_tasks(group_id),
                self._async_fetch_duty_functions(group_id),
                self._async_fetch_availability_codes(group_id),
                self._async_fetch_skills(group_id),
                self._async_fetch_availability_requirements(group_id),
                self._async_fetch_announcements(group_id),
            )
        except BrandweerroosterApiClientAuthenticationError as exception:
            self._clear_connection_issues()
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="authentication_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception
        except BrandweerroosterApiClientRateLimitError as exception:
            self._report_rate_limit_issue()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="api_rate_limited",
                translation_placeholders={"retry_after": str(exception.retry_after)},
                retry_after=exception.retry_after,
            ) from exception
        except BrandweerroosterApiClientError as exception:
            self._report_communication_error_issue(exception)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="api_update_failed",
                translation_placeholders={"error": str(exception)},
            ) from exception

        groups = _extract_list(groups_raw, "groups")
        schedule = _extract_list(
            schedule_raw,
            "intervals",
            nested_key="combined_schedule",
        )
        incidents = _extract_list(incidents_raw, "incidents")
        now = dt_util.utcnow()
        alert_filter = self.alert_filter
        station = _find_station(groups, group_id)
        station = await self._async_fetch_station_details(group_id, station)
        self._clear_connection_issues()
        self._sync_station_coordinates_issue(station)
        station_group_ids = resolve_station_group_ids(groups, group_id)
        tasks = parse_tasks(
            cast("list[dict[str, Any]]", raw_tasks),
            groups=groups,
            station_group_ids=station_group_ids,
        )
        skills = parse_skills(
            cast("list[dict[str, Any]]", raw_skills),
            station_group_ids=station_group_ids,
            host=self.host,
        )
        typed_requirements = cast("list[dict[str, Any]] | None", raw_requirements)
        if typed_requirements is None:
            availability_requirements = (
                self.data.availability_requirements if self.data is not None else {}
            )
            availability_requirements_synced = False
            synced_requirement_schedule_ids: frozenset[int] = frozenset()
        else:
            (
                availability_requirements,
                synced_requirement_schedule_ids,
            ) = await self._async_build_availability_requirements(
                group_id=group_id,
                raw_requirements=typed_requirements,
                skills=skills,
                station_group_ids=station_group_ids,
                tasks=tasks,
                now=now,
                current_user=user,
            )
            availability_requirements_synced = True

        for raw_incident in incidents:
            parsed = parse_incident(
                raw_incident,
                membership_id=membership_id,
                user_id=user_id,
                station=station,
                tasks=tasks,
                host=self.host,
            )
            if parsed is not None and (
                alert_filter != ALERT_FILTER_ALERTED_ONLY
                or _should_include_incident(parsed, alert_filter)
                or not is_incident_active(parsed, now)
            ):
                self._mark_incident_seen(parsed.incident_id)

        latest_incident = resolve_latest_incident(
            incidents,
            station_group_ids,
            membership_id=membership_id,
            user_id=user_id,
            station=station,
            tasks=tasks,
            alert_filter=alert_filter,
            host=self.host,
        )
        existing_latest = self.data.latest_incident if self.data is not None else None
        if (
            existing_latest is not None
            and _should_include_incident(existing_latest, alert_filter)
            and (
                latest_incident is None
                or _incident_sort_key(existing_latest)
                > _incident_sort_key(latest_incident)
            )
        ):
            latest_incident = existing_latest
        elif (
            existing_latest is not None
            and latest_incident is not None
            and existing_latest.incident_id == latest_incident.incident_id
            and latest_incident.my_response_status is None
            and existing_latest.my_response_status is not None
        ):
            latest_incident = replace(
                latest_incident,
                my_response_status=existing_latest.my_response_status,
            )

        return BrandweerroosterCoordinatorData(
            user=user,
            groups=groups,
            station=station,
            schedule=schedule,
            incidents=incidents,
            availability=resolve_availability(schedule, now),
            latest_incident=latest_incident,
            station_group_ids=station_group_ids,
            tasks=tasks,
            duty_functions=parse_duty_functions(
                cast("list[dict[str, Any]]", raw_duty_functions)
            ),
            availability_codes=parse_availability_codes(
                cast("list[dict[str, Any]]", raw_availability_codes)
            ),
            skills=skills,
            availability_requirements=availability_requirements,
            availability_requirements_synced=availability_requirements_synced,
            synced_requirement_schedule_ids=synced_requirement_schedule_ids,
            announcements=parse_announcements(
                cast("list[dict[str, Any]]", raw_announcements),
                now,
                host=self.host,
            ),
        )
