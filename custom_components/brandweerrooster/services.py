# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Home Assistant actions (services) for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.media_player import (
    ATTR_MEDIA_ANNOUNCE,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    SERVICE_PLAY_MEDIA,
)
from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_ANNOUNCE,
    ATTR_AVAILABILITY_CODE_ID,
    ATTR_AVAILABLE,
    ATTR_CHANNEL,
    ATTR_COMMENTS,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DURATION,
    ATTR_END_TIME,
    ATTR_IGNORE_SCHEDULE_WARNINGS,
    ATTR_INCIDENT_ID,
    ATTR_START_TIME,
    ATTR_STATUS,
    DEFAULT_INCIDENT_RESPONSE_CHANNEL,
    DEFAULT_SCHEDULE_CHANNEL,
    DOMAIN,
    INCIDENT_RESPONSE_CHANNELS,
    RESPONSE_STATUS_ACKNOWLEDGED,
    RESPONSE_STATUS_REJECTED,
    SCHEDULE_CHANNELS,
    SERVICE_PLAY_INCIDENT_TTS,
    SERVICE_RESPOND_TO_INCIDENT,
    SERVICE_SET_AVAILABILITY,
)
from .coordinator import infer_audio_mime_type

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


def _parse_response_status(value: Any) -> str:
    """Parse incident response status into acknowledged or rejected."""
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {RESPONSE_STATUS_ACKNOWLEDGED, "confirm", "accepted"}:
            return RESPONSE_STATUS_ACKNOWLEDGED
        if normalized in {RESPONSE_STATUS_REJECTED, "decline", "declined"}:
            return RESPONSE_STATUS_REJECTED
    msg = f"Invalid incident response status: {value!r}"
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

SERVICE_RESPOND_TO_INCIDENT_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_STATUS): _parse_response_status,
        vol.Optional(ATTR_INCIDENT_ID): cv.positive_int,
        vol.Optional(
            ATTR_CHANNEL,
            default=DEFAULT_INCIDENT_RESPONSE_CHANNEL,
        ): vol.In(INCIDENT_RESPONSE_CHANNELS),
    }
)

SERVICE_PLAY_INCIDENT_TTS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_ids,
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_INCIDENT_ID): cv.positive_int,
        vol.Optional(ATTR_ANNOUNCE, default=True): cv.boolean,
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


def _entry_owns_incident(
    entry: BrandweerroosterConfigEntry,
    incident_id: int,
) -> bool:
    """Return True if the config entry coordinator holds the given incident ID."""
    data = entry.runtime_data.coordinator.data
    if data is None:
        return False
    if (
        data.latest_incident is not None
        and data.latest_incident.incident_id == incident_id
    ):
        return True
    return any(item.get("id") == incident_id for item in data.incidents)


def _resolve_incident_target_entry(
    hass: HomeAssistant,
    entry_id: str | None,
    incident_id: int | None,
) -> BrandweerroosterConfigEntry:
    """Resolve target entry by explicit ID, matching incident ID, or single entry."""
    if entry_id is None and incident_id is not None:
        matching = [
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
            and _entry_owns_incident(entry, incident_id)
        ]
        if len(matching) == 1:
            return matching[0]
    return _resolve_target_entry(hass, entry_id)


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Brandweerrooster Home Assistant services."""
    if not hass.services.has_service(DOMAIN, SERVICE_SET_AVAILABILITY):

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

    if not hass.services.has_service(DOMAIN, SERVICE_RESPOND_TO_INCIDENT):

        async def _handle_respond_to_incident(call: ServiceCall) -> None:
            incident_id: int | None = call.data.get(ATTR_INCIDENT_ID)
            entry = _resolve_incident_target_entry(
                hass,
                call.data.get(ATTR_CONFIG_ENTRY_ID),
                incident_id,
            )
            await entry.runtime_data.coordinator.async_respond_to_incident(
                status=call.data[ATTR_STATUS],
                incident_id=incident_id,
                channel=call.data[ATTR_CHANNEL],
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_RESPOND_TO_INCIDENT,
            _handle_respond_to_incident,
            schema=SERVICE_RESPOND_TO_INCIDENT_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_PLAY_INCIDENT_TTS):

        async def _handle_play_incident_tts(call: ServiceCall) -> None:
            incident_id: int | None = call.data.get(ATTR_INCIDENT_ID)
            entry = _resolve_incident_target_entry(
                hass,
                call.data.get(ATTR_CONFIG_ENTRY_ID),
                incident_id,
            )
            tts_url = await entry.runtime_data.coordinator.async_get_incident_tts_url(
                incident_id=incident_id,
            )
            await hass.services.async_call(
                MEDIA_PLAYER_DOMAIN,
                SERVICE_PLAY_MEDIA,
                {
                    ATTR_ENTITY_ID: call.data[ATTR_ENTITY_ID],
                    ATTR_MEDIA_CONTENT_ID: tts_url,
                    ATTR_MEDIA_CONTENT_TYPE: infer_audio_mime_type(tts_url),
                    ATTR_MEDIA_ANNOUNCE: call.data[ATTR_ANNOUNCE],
                },
                blocking=True,
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_PLAY_INCIDENT_TTS,
            _handle_play_incident_tts,
            schema=SERVICE_PLAY_INCIDENT_TTS_SCHEMA,
        )
