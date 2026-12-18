# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""DataUpdateCoordinator for Brandweerrooster."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientError,
    BrandweerroosterApiClientRateLimitError,
)
from .const import (
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
)
from .data import BrandweerroosterAvailability, BrandweerroosterCoordinatorData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .api import BrandweerroosterApiClient
    from .data import BrandweerroosterConfigEntry

_UNAVAILABLE_TYPES = frozenset({"unavailable", "absent", "leave", "off_duty"})
_AVAILABLE_TYPES = frozenset(
    {"available", "standby_duty", "on_duty", "duty", "recurring"}
)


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
            update_interval=DEFAULT_SCAN_INTERVAL,
            config_entry=config_entry,
        )
        self.client = client

    async def _async_update_data(self) -> BrandweerroosterCoordinatorData:
        """Update data via the Brandweerrooster API client."""
        membership_id = int(self.config_entry.data[CONF_MEMBERSHIP_ID])
        group_id = int(self.config_entry.data[CONF_GROUP_ID])

        try:
            # Fetch current user first so OAuth2 token acquisition/refresh happens once
            # before concurrent endpoint requests run.
            user = await self.client.async_get_current_user()
            groups_raw, schedule_raw, incidents_raw = await asyncio.gather(
                self.client.async_get_groups(),
                self.client.async_get_membership_schedule(membership_id),
                self.client.async_get_incidents(),
            )
        except BrandweerroosterApiClientAuthenticationError as exception:
            raise ConfigEntryAuthFailed(exception) from exception
        except BrandweerroosterApiClientRateLimitError as exception:
            raise UpdateFailed(
                exception,
                retry_after=exception.retry_after,
            ) from exception
        except BrandweerroosterApiClientError as exception:
            raise UpdateFailed(exception) from exception

        groups = _extract_list(groups_raw, "groups")
        schedule = _extract_list(
            schedule_raw,
            "intervals",
            nested_key="combined_schedule",
        )
        incidents = _extract_list(incidents_raw, "incidents")

        return BrandweerroosterCoordinatorData(
            user=user,
            groups=groups,
            station=_find_station(groups, group_id),
            schedule=schedule,
            incidents=incidents,
            availability=resolve_availability(schedule, dt_util.utcnow()),
        )
