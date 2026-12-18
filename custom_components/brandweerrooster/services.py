# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Home Assistant actions (services) for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_AVAILABILITY_CODE_ID,
    ATTR_AVAILABLE,
    ATTR_CHANNEL,
    ATTR_COMMENTS,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DURATION,
    ATTR_END_TIME,
    ATTR_IGNORE_SCHEDULE_WARNINGS,
    ATTR_START_TIME,
    DEFAULT_SCHEDULE_CHANNEL,
    DOMAIN,
    SCHEDULE_CHANNELS,
    SERVICE_SET_AVAILABILITY,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, ServiceCall

    from .data import BrandweerroosterConfigEntry


def _parse_available(value: Any) -> bool | None:
    """Parse availability input from boolean, None, or selector string."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"available", "true"}:
            return True
        if normalized in {"unavailable", "false"}:
            return False
        if normalized == "clear":
            return None
    msg = f"Invalid availability value: {value!r}"
    raise vol.Invalid(msg)


SERVICE_SET_AVAILABILITY_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_AVAILABLE): _parse_available,
        vol.Optional(ATTR_START_TIME): cv.datetime,
        vol.Optional(ATTR_END_TIME): cv.datetime,
        vol.Optional(ATTR_DURATION): cv.positive_time_period,
        vol.Optional(ATTR_COMMENTS): cv.string,
        vol.Optional(ATTR_AVAILABILITY_CODE_ID): cv.positive_int,
        vol.Optional(ATTR_IGNORE_SCHEDULE_WARNINGS, default=True): cv.boolean,
        vol.Optional(ATTR_CHANNEL, default=DEFAULT_SCHEDULE_CHANNEL): vol.In(
            SCHEDULE_CHANNELS
        ),
    }
)


def _resolve_target_entry(
    hass: HomeAssistant,
    entry_id: str | None,
) -> BrandweerroosterConfigEntry:
    """Resolve the target loaded Brandweerrooster config entry for a service call."""
    if entry_id is not None:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            msg = f"Brandweerrooster config entry '{entry_id}' was not found"
            raise ServiceValidationError(msg)
        if entry.state is not ConfigEntryState.LOADED:
            msg = f"Brandweerrooster station '{entry.title}' is not loaded"
            raise ServiceValidationError(msg)
        return entry

    loaded_entries: list[BrandweerroosterConfigEntry] = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if not loaded_entries:
        msg = "No loaded Brandweerrooster station is configured"
        raise ServiceValidationError(msg)
    if len(loaded_entries) > 1:
        msg = (
            "Multiple Brandweerrooster stations are configured; specify config_entry_id"
        )
        raise ServiceValidationError(msg)
    return loaded_entries[0]


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Brandweerrooster Home Assistant services."""
    if hass.services.has_service(DOMAIN, SERVICE_SET_AVAILABILITY):
        return

    async def _handle_set_availability(call: ServiceCall) -> None:
        entry = _resolve_target_entry(
            hass,
            call.data.get(ATTR_CONFIG_ENTRY_ID),
        )
        await entry.runtime_data.coordinator.async_set_availability(
            available=call.data[ATTR_AVAILABLE],
            start_time=call.data.get(ATTR_START_TIME),
            end_time=call.data.get(ATTR_END_TIME),
            duration=call.data.get(ATTR_DURATION),
            comments=call.data.get(ATTR_COMMENTS),
            availability_code_id=call.data.get(ATTR_AVAILABILITY_CODE_ID),
            ignore_schedule_warnings=call.data[ATTR_IGNORE_SCHEDULE_WARNINGS],
            channel=call.data[ATTR_CHANNEL],
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_AVAILABILITY,
        _handle_set_availability,
        schema=SERVICE_SET_AVAILABILITY_SCHEMA,
    )
