# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Custom types for Brandweerrooster."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.loader import Integration

    from .api import BrandweerroosterApiClient
    from .coordinator import BrandweerroosterDataUpdateCoordinator


type BrandweerroosterConfigEntry = ConfigEntry[BrandweerroosterData]


@dataclass(frozen=True, slots=True)
class BrandweerroosterAvailability:
    """Normalized current availability snapshot derived from combined_schedule."""

    state: str | None
    interval: dict[str, Any] | None = None
    start_time: str | None = None
    end_time: str | None = None
    schedule_type: str | None = None
    standby_duty: bool | None = None
    assigned_function_ids: list[int] | None = None
    next_change: str | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterCoordinatorData:
    """Typed data snapshot managed by BrandweerroosterDataUpdateCoordinator."""

    user: dict[str, Any]
    groups: list[dict[str, Any]]
    station: dict[str, Any] | None
    schedule: list[dict[str, Any]]
    incidents: list[dict[str, Any]]
    availability: BrandweerroosterAvailability


@dataclass
class BrandweerroosterData:
    """Data for the Brandweerrooster integration."""

    client: BrandweerroosterApiClient
    coordinator: BrandweerroosterDataUpdateCoordinator
    integration: Integration
