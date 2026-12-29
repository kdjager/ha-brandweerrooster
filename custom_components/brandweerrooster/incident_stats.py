# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Date range and aggregation helpers for incidents-per-task statistics."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_INCIDENT_STATS_PRESET,
    DOMAIN,
    INCIDENT_STATS_PRESET_365_DAYS,
    INCIDENT_STATS_PRESET_MONTH,
    INCIDENT_STATS_PRESET_WEEK,
    INCIDENT_STATS_PRESET_YEAR,
    INCIDENT_TYPE_ALERT,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from .data import BrandweerroosterTask


def _ensure_local(value: datetime) -> datetime:
    """Attach HA local timezone if naive, otherwise convert to local timezone."""
    if value.tzinfo is None:
        return value.replace(tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_local(value)


def _parse_optional_int(raw: Any) -> int | None:
    """Parse an optional integer value, rejecting booleans."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except TypeError, ValueError:
        return None


def _parse_int_list(raw: Any) -> list[int]:
    """Safely convert a list of values to integers."""
    if not isinstance(raw, list):
        return []
    result: list[int] = []
    for item in raw:
        parsed = _parse_optional_int(item)
        if parsed is not None:
            result.append(parsed)
    return result


def _parse_iso_datetime(raw: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp into a UTC-aware datetime."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _extract_incident_timestamp(raw: dict[str, Any]) -> datetime | None:
    """Return the incident timestamp (created_at, falling back to start_time)."""
    return _parse_iso_datetime(raw.get("created_at")) or _parse_iso_datetime(
        raw.get("start_time")
    )


def resolve_stats_date_range(
    now: datetime,
    *,
    preset: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> tuple[datetime, datetime, str]:
    """Resolve a local (start, end, preset_label) tuple for incident stats."""
    now_local = _ensure_local(now)
    if start_time is not None or end_time is not None:
        resolved_start = (
            _ensure_local(start_time)
            if start_time is not None
            else now_local - timedelta(days=30)
        )
        resolved_end = _ensure_local(end_time) if end_time is not None else now_local
        if resolved_end <= resolved_start:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="end_time_before_start_time",
            )
        return (resolved_start, resolved_end, "custom")

    resolved_preset = preset or DEFAULT_INCIDENT_STATS_PRESET
    if resolved_preset == INCIDENT_STATS_PRESET_WEEK:
        return (now_local - timedelta(days=7), now_local, resolved_preset)
    if resolved_preset == INCIDENT_STATS_PRESET_MONTH:
        return (now_local - timedelta(days=30), now_local, resolved_preset)
    if resolved_preset == INCIDENT_STATS_PRESET_YEAR:
        start_of_year = now_local.replace(
            month=1,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )
        return (start_of_year, now_local, resolved_preset)
    if resolved_preset == INCIDENT_STATS_PRESET_365_DAYS:
        return (now_local - timedelta(days=365), now_local, resolved_preset)

    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="unsupported_incident_stats_preset",
        translation_placeholders={"preset": str(resolved_preset)},
    )


def page_is_older_than(
    page_items: list[dict[str, Any]],
    start_utc: datetime,
) -> bool:
    """Return True if all timestamped items on a page are strictly before start_utc."""
    saw_timestamp = False
    for item in page_items:
        if not isinstance(item, dict):
            continue
        ts = _extract_incident_timestamp(item)
        if ts is None:
            continue
        saw_timestamp = True
        if ts >= start_utc:
            return False
    return saw_timestamp


def aggregate_incidents_by_task(  # noqa: PLR0913
    raw_incidents: Iterable[dict[str, Any]],
    *,
    start_time: datetime,
    end_time: datetime,
    station_group_ids: Collection[int],
    tasks: Mapping[int, BrandweerroosterTask],
    truncated: bool = False,
) -> dict[str, Any]:
    """Count matching incident alerts per task within [start_time, end_time]."""
    start_utc = _ensure_local(start_time).astimezone(UTC)
    end_utc = _ensure_local(end_time).astimezone(UTC)
    group_filter = set(station_group_ids)

    seen_ids: set[int] = set()
    counts_by_task_id: dict[int, int] = dict.fromkeys(tasks, 0)
    total_incidents = 0
    unassigned_incidents = 0

    for raw in raw_incidents:
        if not isinstance(raw, dict):
            continue
        incident_id = _parse_optional_int(raw.get("id"))
        if incident_id is None or incident_id in seen_ids:
            continue

        raw_type = raw.get("type")
        incident_type = (
            str(raw_type).strip().lower()
            if raw_type is not None and str(raw_type).strip()
            else INCIDENT_TYPE_ALERT
        )
        if incident_type != INCIDENT_TYPE_ALERT:
            continue

        groups = _parse_int_list(raw.get("groups"))
        if groups and group_filter and not (set(groups) & group_filter):
            continue

        ts = _extract_incident_timestamp(raw)
        if ts is None or ts < start_utc or ts > end_utc:
            continue

        seen_ids.add(incident_id)
        total_incidents += 1

        unique_task_ids = list(dict.fromkeys(_parse_int_list(raw.get("task_ids"))))
        if not unique_task_ids:
            unassigned_incidents += 1
            continue
        for task_id in unique_task_ids:
            counts_by_task_id[task_id] = counts_by_task_id.get(task_id, 0) + 1

    sorted_task_counts = sorted(
        counts_by_task_id.items(),
        key=lambda item: (
            -item[1],
            (tasks[item[0]].order if item[0] in tasks else None) is None,
            tasks[item[0]].order
            if item[0] in tasks and tasks[item[0]].order is not None
            else 0,
            (tasks[item[0]].name if item[0] in tasks else f"Task {item[0]}").lower(),
            item[0],
        ),
    )
    tasks_list = [
        {
            "task_id": task_id,
            "name": tasks[task_id].name if task_id in tasks else f"Task {task_id}",
            "order": tasks[task_id].order if task_id in tasks else None,
            "count": count,
            "percentage": (
                round((count / total_incidents) * 100, 1)
                if total_incidents > 0
                else 0.0
            ),
        }
        for task_id, count in sorted_task_counts
    ]

    return {
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "total_incidents": total_incidents,
        "unassigned_incidents": unassigned_incidents,
        "truncated": truncated,
        "tasks": tasks_list,
    }
