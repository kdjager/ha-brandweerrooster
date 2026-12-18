# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Binary sensor platform for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .data import BrandweerroosterConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary_sensor platform."""
