# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Device triggers for Brandweerrooster."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.device_automation import (
    DEVICE_TRIGGER_BASE_SCHEMA,
    InvalidDeviceAutomationConfig,
)
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import selector

from .const import (
    CONF_TASK_IDS,
    DOMAIN,
    EVENT_INCIDENT,
    TRIGGER_TYPE_INCIDENT_ALERT,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
    from homeassistant.helpers.typing import ConfigType

    from .data import BrandweerroosterConfigEntry, BrandweerroosterTask

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        vol.Required(CONF_TYPE): TRIGGER_TYPE_INCIDENT_ALERT,
        vol.Optional(CONF_TASK_IDS): vol.All(cv.ensure_list, [vol.Coerce(str)]),
    }
)


def _resolve_entry_id_for_device(
    hass: HomeAssistant,
    device_id: str,
) -> str | None:
    """Resolve the Brandweerrooster config entry ID for a device registry ID."""
    device_entry = dr.async_get(hass).async_get(device_id)
    if device_entry is None:
        return None

    for identifier_domain, identifier_value in device_entry.identifiers:
        if identifier_domain == DOMAIN and identifier_value:
            return identifier_value

    for entry_id in device_entry.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None and entry.domain == DOMAIN:
            return entry_id

    return None


def _get_station_tasks(
    hass: HomeAssistant,
    device_id: str,
) -> list[BrandweerroosterTask]:
    """Return available Brandweerrooster tasks for the device's station entry."""
    entry_id = _resolve_entry_id_for_device(hass, device_id)
    if entry_id is None:
        return []

    entry: BrandweerroosterConfigEntry | None = hass.config_entries.async_get_entry(
        entry_id
    )
    if (
        entry is None
        or not hasattr(entry, "runtime_data")
        or entry.runtime_data is None
    ):
        return []

    coordinator = entry.runtime_data.coordinator
    if coordinator.data is None:
        return []

    return list(coordinator.data.tasks.values())


def _parse_task_filters(
    raw_values: list[str] | None,
) -> tuple[frozenset[int], frozenset[str]]:
    """Split configured filter entries into numeric task IDs and custom names."""
    if not raw_values:
        return (frozenset(), frozenset())

    task_ids: set[int] = set()
    task_names: set[str] = set()
    for raw in raw_values:
        text = str(raw).strip()
        if not text:
            continue
        try:
            task_ids.add(int(text))
        except ValueError:
            task_names.add(text.lower())
    return (frozenset(task_ids), frozenset(task_names))


def _event_matches_tasks(
    event_data: Mapping[str, Any],
    target_ids: frozenset[int],
    target_names: frozenset[str],
) -> bool:
    """Return True if an incident event matches any configured task ID or name."""
    if not target_ids and not target_names:
        return True

    if target_ids:
        raw_ids = event_data.get("task_ids")
        if isinstance(raw_ids, list):
            event_ids: set[int] = set()
            for item in raw_ids:
                if isinstance(item, bool):
                    continue
                try:
                    event_ids.add(int(item))
                except TypeError, ValueError:
                    continue
            if target_ids & event_ids:
                return True

    if target_names:
        raw_names = event_data.get("task_names")
        if isinstance(raw_names, list):
            event_names = {
                str(item).strip().lower()
                for item in raw_names
                if isinstance(item, str) and item.strip()
            }
            if target_names & event_names:
                return True

    return False


async def async_get_triggers(
    hass: HomeAssistant,
    device_id: str,
) -> list[dict[str, Any]]:
    """List device triggers for a Brandweerrooster station device."""
    if _resolve_entry_id_for_device(hass, device_id) is None:
        return []

    return [
        {
            CONF_PLATFORM: "device",
            CONF_DOMAIN: DOMAIN,
            CONF_DEVICE_ID: device_id,
            CONF_TYPE: TRIGGER_TYPE_INCIDENT_ALERT,
        }
    ]


async def async_get_trigger_capabilities(
    hass: HomeAssistant,
    config: ConfigType,
) -> dict[str, vol.Schema]:
    """List extra trigger fields (task / vehicle filter) for UI configuration."""
    tasks = _get_station_tasks(hass, config[CONF_DEVICE_ID])
    alertable_tasks = [task for task in tasks if task.alertable is not False]
    selectable_tasks = alertable_tasks or tasks
    options = [
        selector.SelectOptionDict(
            value=str(task.task_id),
            label=task.name,
        )
        for task in selectable_tasks
    ]
    return {
        "extra_fields": vol.Schema(
            {
                vol.Optional(CONF_TASK_IDS): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                        multiple=True,
                        custom_value=True,
                    )
                )
            }
        )
    }


async def async_attach_trigger(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Attach a Brandweerrooster device trigger listener."""
    device_id = config[CONF_DEVICE_ID]
    entry_id = _resolve_entry_id_for_device(hass, device_id)
    if entry_id is None:
        raise InvalidDeviceAutomationConfig(
            translation_domain=DOMAIN,
            translation_key="device_not_found",
            translation_placeholders={"device_id": device_id},
        )

    target_ids, target_names = _parse_task_filters(config.get(CONF_TASK_IDS))
    job = HassJob(action, f"Brandweerrooster device trigger {trigger_info}")
    trigger_data = trigger_info["trigger_data"]

    @callback
    def _handle_incident_event(event: Event) -> None:
        """Fire automation action when a matching incident alert arrives."""
        if event.data.get("entry_id") != entry_id:
            return
        if not _event_matches_tasks(event.data, target_ids, target_names):
            return
        hass.async_run_hass_job(
            job,
            {"trigger": {**trigger_data, **event.data}},
        )

    return hass.bus.async_listen(EVENT_INCIDENT, _handle_incident_event)
