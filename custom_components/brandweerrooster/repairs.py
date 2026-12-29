# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Repair issues and fix flows for Brandweerrooster / FireServiceRota."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.helpers import issue_registry as ir

from .const import CONF_STATION_NAME, DOMAIN, resolve_service_name

if TYPE_CHECKING:
    from homeassistant.components.repairs.models import RepairsFlowResult
    from homeassistant.core import HomeAssistant

    from .data import BrandweerroosterConfigEntry

ISSUE_WEBSOCKET_DISCONNECTED = "websocket_disconnected"
ISSUE_API_RATE_LIMITED = "api_rate_limited"
ISSUE_API_COMMUNICATION_ERROR = "api_communication_error"
ISSUE_STATION_MISSING_COORDINATES = "station_missing_coordinates"

ENTRY_ISSUE_KEYS = (
    ISSUE_WEBSOCKET_DISCONNECTED,
    ISSUE_API_RATE_LIMITED,
    ISSUE_API_COMMUNICATION_ERROR,
    ISSUE_STATION_MISSING_COORDINATES,
)

FIXABLE_ISSUE_KEYS = frozenset(
    {
        ISSUE_WEBSOCKET_DISCONNECTED,
        ISSUE_API_COMMUNICATION_ERROR,
    }
)

MAX_ERROR_PLACEHOLDER_LEN = 200


def issue_id_for_entry(issue_key: str, entry_id: str) -> str:
    """Return the issue registry ID scoped to a specific config entry."""
    return f"{issue_key}_{entry_id}"


def resolve_entry_placeholders(entry: BrandweerroosterConfigEntry) -> dict[str, str]:
    """Return common translation placeholders for a config entry."""
    return {
        "station_name": str(entry.data.get(CONF_STATION_NAME, entry.title)),
        "service_name": resolve_service_name(entry.data.get(CONF_HOST)),
    }


def sanitize_error_placeholder(err: Exception) -> str:
    """Format an exception message safely for repair issue placeholders."""
    text = str(err).strip()
    if not text:
        return type(err).__name__
    if len(text) > MAX_ERROR_PLACEHOLDER_LEN:
        return f"{text[: MAX_ERROR_PLACEHOLDER_LEN - 3]}..."
    return text


def async_create_repair_issue(  # noqa: PLR0913
    hass: HomeAssistant,
    entry: BrandweerroosterConfigEntry,
    issue_key: str,
    *,
    severity: ir.IssueSeverity,
    is_fixable: bool,
    extra_placeholders: dict[str, str] | None = None,
) -> None:
    """Create or update a repair issue scoped to a config entry."""
    placeholders = resolve_entry_placeholders(entry)
    if extra_placeholders:
        placeholders.update(extra_placeholders)
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id_for_entry(issue_key, entry.entry_id),
        is_fixable=is_fixable,
        is_persistent=False,
        severity=severity,
        translation_key=issue_key,
        translation_placeholders=placeholders,
        data={
            "entry_id": entry.entry_id,
            "issue_type": issue_key,
        },
    )


def async_delete_repair_issue(
    hass: HomeAssistant,
    issue_key: str,
    entry_id: str,
) -> None:
    """Delete a repair issue scoped to a config entry if it exists."""
    ir.async_delete_issue(hass, DOMAIN, issue_id_for_entry(issue_key, entry_id))


def async_clear_entry_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Delete all repair issues associated with a config entry."""
    for issue_key in ENTRY_ISSUE_KEYS:
        async_delete_repair_issue(hass, issue_key, entry_id)


class BrandweerroosterRepairFlow(RepairsFlow):
    """Handle interactive repair flows for Brandweerrooster / FireServiceRota."""

    def __init__(
        self,
        data: dict[str, str | int | float | None] | None = None,
    ) -> None:
        """Initialize the repair flow."""
        super().__init__()
        self.data = data

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> RepairsFlowResult:
        """Handle the first step of a fix flow."""
        return await self.async_step_confirm(user_input)

    async def async_step_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> RepairsFlowResult:
        """Confirm and execute reconnect/refresh for a fixable issue."""
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, self.issue_id)
        description_placeholders = (
            issue.translation_placeholders if issue is not None else None
        )

        if user_input is None:
            return self.async_show_form(
                step_id="confirm",
                data_schema=vol.Schema({}),  # type: ignore[arg-type]
                description_placeholders=description_placeholders,
            )

        entry_id = self.data.get("entry_id") if isinstance(self.data, dict) else None
        issue_type = (
            self.data.get("issue_type") if isinstance(self.data, dict) else None
        )
        entry = (
            self.hass.config_entries.async_get_entry(entry_id)
            if isinstance(entry_id, str)
            else None
        )
        if entry is None:
            ir.async_delete_issue(self.hass, DOMAIN, self.issue_id)
            return self.async_abort(reason="entry_not_loaded")

        runtime_data = getattr(entry, "runtime_data", None)
        if entry.state is not ConfigEntryState.LOADED or runtime_data is None:
            return self.async_abort(reason="entry_not_loaded")

        if issue_type == ISSUE_WEBSOCKET_DISCONNECTED:
            if runtime_data.websocket is not None:
                await runtime_data.websocket.async_stop()
                runtime_data.websocket.start(self.hass, entry)
            await runtime_data.coordinator.async_request_refresh()
        else:
            await runtime_data.coordinator.async_request_refresh()

        return self.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant,  # noqa: ARG001
    issue_id: str,  # noqa: ARG001
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create a flow to fix a fixable Brandweerrooster / FireServiceRota issue."""
    if isinstance(data, dict) and data.get("issue_type") in FIXABLE_ISSUE_KEYS:
        return BrandweerroosterRepairFlow(data)
    return ConfirmRepairFlow()
