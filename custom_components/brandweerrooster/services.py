# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Home Assistant actions (services) for Brandweerrooster."""

from __future__ import annotations

from datetime import date, datetime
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
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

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
    ATTR_PRESET,
    ATTR_START_TIME,
    ATTR_STATUS,
    DEFAULT_INCIDENT_RESPONSE_CHANNEL,
    DEFAULT_SCHEDULE_CHANNEL,
    DOMAIN,
    INCIDENT_RESPONSE_CHANNELS,
    INCIDENT_STATS_PRESETS,
    RESPONSE_STATUS_ACKNOWLEDGED,
    RESPONSE_STATUS_REJECTED,
    SCHEDULE_CHANNELS,
    SERVICE_GET_INCIDENT_STATS,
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


def _parse_stats_datetime(value: Any, *, end_of_day: bool = False) -> datetime:
    """Parse a datetime or YYYY-MM-DD date string for incident stats filtering."""
    local_tz = dt_util.get_default_time_zone()
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=local_tz)
    if isinstance(value, date):
        hour, minute, second = (23, 59, 59) if end_of_day else (0, 0, 0)
        return datetime(
            value.year,
            value.month,
            value.day,
            hour,
            minute,
            second,
            tzinfo=local_tz,
        )
    if isinstance(value, str):
        text = value.strip()
        if len(text) == 10 and text[4] == "-" and text[7] == "-":  # noqa: PLR2004
            try:
                parsed_date = date.fromisoformat(text)
            except ValueError as err:
                msg = f"Invalid date value: {value!r}"
                raise vol.Invalid(msg) from err
            hour, minute, second = (23, 59, 59) if end_of_day else (0, 0, 0)
            return datetime(
                parsed_date.year,
                parsed_date.month,
                parsed_date.day,
                hour,
                minute,
                second,
                tzinfo=local_tz,
            )
        parsed_dt = dt_util.parse_datetime(text)
        if parsed_dt is not None:
            return (
                parsed_dt
                if parsed_dt.tzinfo is not None
                else parsed_dt.replace(tzinfo=local_tz)
            )
    msg = f"Invalid datetime value: {value!r}"
    raise vol.Invalid(msg)


SERVICE_PLAY_INCIDENT_TTS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_ids,
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_INCIDENT_ID): cv.positive_int,
        vol.Optional(ATTR_ANNOUNCE, default=True): cv.boolean,
    }
)

SERVICE_GET_INCIDENT_STATS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_PRESET): vol.In(INCIDENT_STATS_PRESETS),
        vol.Optional(ATTR_START_TIME): lambda val: _parse_stats_datetime(
            val, end_of_day=False
        ),
        vol.Optional(ATTR_END_TIME): lambda val: _parse_stats_datetime(
            val, end_of_day=True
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
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="config_entry_not_found",
                translation_placeholders={"entry_id": entry_id},
            )
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="config_entry_not_loaded",
                translation_placeholders={"station_name": entry.title},
            )
        return entry

    loaded_entries: list[BrandweerroosterConfigEntry] = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if not loaded_entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_loaded_entries",
        )
    if len(loaded_entries) > 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="multiple_entries_specify_id",
        )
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
            schema=SERVICE_SET_AVAILABILITY_SCHEMA,  # type: ignore[arg-type]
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
            schema=SERVICE_RESPOND_TO_INCIDENT_SCHEMA,  # type: ignore[arg-type]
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
            schema=SERVICE_PLAY_INCIDENT_TTS_SCHEMA,  # type: ignore[arg-type]
        )

    if not hass.services.has_service(DOMAIN, SERVICE_GET_INCIDENT_STATS):

        async def _handle_get_incident_stats(call: ServiceCall) -> dict[str, Any]:
            entry = _resolve_target_entry(
                hass,
                call.data.get(ATTR_CONFIG_ENTRY_ID),
            )
            return await entry.runtime_data.coordinator.async_get_incident_stats(
                preset=call.data.get(ATTR_PRESET),
                start_time=call.data.get(ATTR_START_TIME),
                end_time=call.data.get(ATTR_END_TIME),
            )

        hass.services.async_register(
            DOMAIN,
            SERVICE_GET_INCIDENT_STATS,
            _handle_get_incident_stats,
            schema=SERVICE_GET_INCIDENT_STATS_SCHEMA,  # type: ignore[arg-type]
            supports_response=SupportsResponse.ONLY,
        )
