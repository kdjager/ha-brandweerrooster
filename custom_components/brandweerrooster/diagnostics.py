# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Diagnostics support for Brandweerrooster / FireServiceRota."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME

from .const import normalize_host, resolve_service_name
from .coordinator import _resolve_station_coordinates

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import (
        BrandweerroosterConfigEntry,
        BrandweerroosterCoordinatorData,
        BrandweerroosterIncident,
    )

TO_REDACT: set[str] = {
    CONF_USERNAME,
    CONF_PASSWORD,
    "email",
    "access_token",
    "refresh_token",
    "token",
    "authorization",
    "api_key",
    "first_name",
    "last_name",
    "full_name",
    "phone",
    "phone_number",
    "mobile",
    "mobile_number",
    "pager_number",
    "callsign",
    "address",
    "formatted_address",
    "address_line1",
    "address_line2",
    "street_name",
    "house_number",
    "postcode",
    "latitude",
    "longitude",
    "coordinates",
    "location",
    "maps_url",
    "message_to_speech_url",
    "alert_tone_url",
    "body",
    "comments",
    "notes",
    "available_memberships",
    "available_members",
    "available_users",
}


def _build_station_summary(
    data: BrandweerroosterCoordinatorData,
) -> dict[str, Any] | None:
    """Build a non-sensitive diagnostic summary for the configured station."""
    if data.station is None:
        return None
    return {
        "id": data.station.get("id"),
        "name": data.station.get("name"),
        "short_code": data.station.get("short_code"),
        "type": data.station.get("type"),
        "has_coordinates": _resolve_station_coordinates(data.station) is not None,
        "station_group_ids": sorted(data.station_group_ids),
    }


def _build_incident_summary(
    incident: BrandweerroosterIncident | None,
) -> dict[str, Any] | None:
    """Build a privacy-safe diagnostic summary for the latest incident."""
    if incident is None:
        return None
    return {
        "incident_id": incident.incident_id,
        "incident_type": incident.incident_type,
        "state": incident.state,
        "prio": incident.prio,
        "created_at": incident.created_at,
        "can_respond_until": incident.can_respond_until,
        "groups": list(incident.groups),
        "task_ids": list(incident.task_ids),
        "task_names": list(incident.task_names),
        "my_response_status": incident.my_response_status,
        "user_was_alerted": incident.user_was_alerted,
        "has_coordinates": (
            incident.latitude is not None and incident.longitude is not None
        ),
        "has_formatted_address": incident.formatted_address is not None,
        "has_tts_url": incident.message_to_speech_url is not None,
        "has_alert_tone_url": incident.alert_tone_url is not None,
        "tts_repeat_count": incident.tts_repeat_count,
        "backup_alert": incident.backup_alert,
    }


def _build_data_summary(
    data: BrandweerroosterCoordinatorData | None,
) -> dict[str, Any] | None:
    """Build a JSON-serializable, privacy-safe summary of coordinator data."""
    if data is None:
        return None
    raw_memberships = data.user.get("memberships")
    membership_count = len(raw_memberships) if isinstance(raw_memberships, list) else 0
    availability = data.availability
    return {
        "user": {
            "membership_count": membership_count,
        },
        "station": _build_station_summary(data),
        "availability": {
            "state": availability.state,
            "start_time": availability.start_time,
            "end_time": availability.end_time,
            "schedule_type": availability.schedule_type,
            "standby_duty": availability.standby_duty,
            "assigned_function_ids": availability.assigned_function_ids,
            "next_change": availability.next_change,
        },
        "schedule_interval_count": len(data.schedule),
        "incident_count": len(data.incidents),
        "announcement_count": len(data.announcements),
        "has_latest_announcement": bool(data.announcements),
        "tasks": [
            {
                "task_id": task.task_id,
                "name": task.name,
                "alertable": task.alertable,
                "order": task.order,
            }
            for task in data.tasks.values()
        ],
        "duty_functions": [
            {
                "function_id": fn.function_id,
                "name": fn.name,
                "short_code": fn.short_code,
                "active": fn.active,
                "display_order": fn.display_order,
            }
            for fn in data.duty_functions.values()
        ],
        "availability_codes": [
            {
                "code_id": code.code_id,
                "name": code.name,
                "short_code": code.short_code,
                "available_for_crewing": code.available_for_crewing,
            }
            for code in data.availability_codes.values()
        ],
        "latest_incident": _build_incident_summary(data.latest_incident),
        "availability_requirements": [
            {
                "requirement_id": req.requirement_id,
                "name": req.name,
                "short_code": req.short_code,
                "service_level": req.service_level,
                "warning_level": req.warning_level,
                "available_member_count": len(req.available_members),
                "skills": [
                    {
                        "skill_id": skill.skill_id,
                        "name": skill.name,
                        "short_code": skill.short_code,
                        "level": skill.level,
                        "minimum": skill.minimum,
                        "buffer": skill.buffer,
                        "assigned_count": skill.assigned_count,
                        "available_count": skill.available_count,
                    }
                    for skill in req.skill_statuses
                ],
            }
            for req in data.availability_requirements.values()
        ],
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: BrandweerroosterConfigEntry,
) -> dict[str, Any]:
    """Return redacted diagnostics for a Brandweerrooster / FSR config entry."""
    coordinator = entry.runtime_data.coordinator
    websocket = entry.runtime_data.websocket
    host = normalize_host(entry.data.get(CONF_HOST))
    update_interval = coordinator.update_interval

    payload: dict[str, Any] = {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "version": entry.version,
            "host": host,
            "service_name": resolve_service_name(host),
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_seconds": (
                update_interval.total_seconds() if update_interval is not None else None
            ),
            "alert_filter": coordinator.alert_filter,
            "seen_incident_count": coordinator.seen_incident_count,
            "schedule_range_cache_size": coordinator.schedule_range_cache_size,
            "has_data": coordinator.data is not None,
        },
        "websocket": (
            {
                "ws_url": websocket.ws_url,
                "group_id": websocket.group_id,
                "is_running": websocket.is_running,
                "is_connected": websocket.is_connected,
            }
            if websocket is not None
            else None
        ),
        "data": _build_data_summary(coordinator.data),
    }
    return async_redact_data(payload, TO_REDACT)
