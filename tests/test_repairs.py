# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for Brandweerrooster / FireServiceRota repair issues and fix flows."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from aiohttp import WSMessage, WSMsgType
from homeassistant.components.repairs import ConfirmRepairFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster import async_remove_entry, async_unload_entry
from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientRateLimitError,
)
from custom_components.brandweerrooster.const import (
    API_REPAIR_FAILURE_THRESHOLD,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    HOST_FIRESERVICEROTA,
    WS_REPAIR_FAILURE_THRESHOLD,
)
from custom_components.brandweerrooster.coordinator import (
    BrandweerroosterDataUpdateCoordinator,
)
from custom_components.brandweerrooster.repairs import (
    ENTRY_ISSUE_KEYS,
    ISSUE_API_COMMUNICATION_ERROR,
    ISSUE_API_RATE_LIMITED,
    ISSUE_STATION_MISSING_COORDINATES,
    ISSUE_WEBSOCKET_DISCONNECTED,
    MAX_ERROR_PLACEHOLDER_LEN,
    async_create_fix_flow,
    async_create_repair_issue,
    issue_id_for_entry,
    sanitize_error_placeholder,
)
from custom_components.brandweerrooster.websocket import (
    BrandweerroosterIncidentWebsocket,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "brandweerrooster"
)
PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_]+)\}")


def _create_mock_entry(
    *,
    entry_id: str | None = None,
    host: str | None = None,
    station_name: str = "Kazerne Centrum",
    group_id: int = 10,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """Create a mock Brandweerrooster/FSR config entry."""
    data: dict[str, Any] = {
        CONF_USERNAME: "firefighter@brandweer.nl",
        CONF_PASSWORD: "secret",
        CONF_USER_ID: 42,
        CONF_MEMBERSHIP_ID: 1001,
        CONF_GROUP_ID: group_id,
        CONF_STATION_NAME: station_name,
    }
    if host is not None:
        data[CONF_HOST] = host
    kwargs: dict[str, Any] = {
        "domain": DOMAIN,
        "title": station_name,
        "unique_id": f"{host or 'nl'}_42_{group_id}",
        "data": data,
        "options": options or {},
    }
    if entry_id is not None:
        kwargs["entry_id"] = entry_id
    return MockConfigEntry(**kwargs)


def _create_mock_client(*, with_coords: bool = True) -> MagicMock:
    """Create a mocked API client returning valid payloads."""
    station_detail = (
        {
            **SAMPLE_GROUPS[0],
            "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
        }
        if with_coords
        else {**SAMPLE_GROUPS[0]}
    )
    client = MagicMock()
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_group = AsyncMock(return_value=station_detail)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    client.async_get_skills = AsyncMock(return_value=[])
    client.async_get_announcements = AsyncMock(return_value=[])
    client.async_get_availability_requirements = AsyncMock(return_value=[])
    client.async_get_memberships = AsyncMock(return_value=[])
    client.async_get_users = AsyncMock(return_value=[])
    return client


class _FakeWebSocket:
    """Minimal async iterator/context-manager simulating aiohttp WebSocket."""

    def __init__(self, messages: list[WSMessage]) -> None:
        self._messages = iter(messages)
        self.closed = False

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        self.closed = True

    async def send_json(self, payload: dict[str, Any]) -> None:
        """Accept outbound subscribe payloads."""

    async def close(self) -> None:
        self.closed = True

    def __aiter__(self) -> _FakeWebSocket:
        return self

    async def __anext__(self) -> WSMessage:
        try:
            return next(self._messages)
        except StopIteration as err:
            raise StopAsyncIteration from err


def _text_msg(payload: dict[str, Any]) -> WSMessage:
    """Create an aiohttp TEXT WSMessage from a JSON dict."""
    return WSMessage(type=WSMsgType.TEXT, data=json.dumps(payload), extra=None)


# ---------------------------------------------------------------------------
# Coordinator repair issue tests
# ---------------------------------------------------------------------------


async def test_rate_limit_issue_created_and_cleared(hass: HomeAssistant) -> None:
    """Rate limiting raises a non-fixable warning issue and clears on recovery."""
    entry = _create_mock_entry(
        host=HOST_FIRESERVICEROTA,
        station_name="Station UK",
        options={CONF_SCAN_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    client = _create_mock_client(with_coords=True)
    client.async_get_current_user.side_effect = BrandweerroosterApiClientRateLimitError(
        "429 Too Many Requests",
        retry_after=60,
    )
    coordinator = BrandweerroosterDataUpdateCoordinator(hass, entry, client)

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    issue_reg = ir.async_get(hass)
    issue = issue_reg.async_get_issue(
        DOMAIN, issue_id_for_entry(ISSUE_API_RATE_LIMITED, entry.entry_id)
    )
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.translation_key == ISSUE_API_RATE_LIMITED
    assert issue.translation_placeholders == {
        "station_name": "Station UK",
        "service_name": "FireServiceRota",
        "scan_interval": "10",
    }

    client.async_get_current_user.side_effect = None
    await coordinator._async_update_data()

    assert (
        issue_reg.async_get_issue(
            DOMAIN, issue_id_for_entry(ISSUE_API_RATE_LIMITED, entry.entry_id)
        )
        is None
    )


async def test_comm_error_threshold_auto_clear_and_auth_clear(
    hass: HomeAssistant,
) -> None:
    """Communication issue appears after threshold and clears on recovery/auth."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client(with_coords=True)
    coordinator = BrandweerroosterDataUpdateCoordinator(hass, entry, client)
    issue_reg = ir.async_get(hass)
    comm_issue_id = issue_id_for_entry(ISSUE_API_COMMUNICATION_ERROR, entry.entry_id)

    client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientCommunicationError("Connection timed out")
    )

    for _ in range(API_REPAIR_FAILURE_THRESHOLD - 1):
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()
        assert issue_reg.async_get_issue(DOMAIN, comm_issue_id) is None

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()

    issue = issue_reg.async_get_issue(DOMAIN, comm_issue_id)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.ERROR
    assert issue.is_fixable is True
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["error"] == "Connection timed out"

    # Recovery clears the issue and resets the counter.
    client.async_get_current_user.side_effect = None
    await coordinator._async_update_data()
    assert issue_reg.async_get_issue(DOMAIN, comm_issue_id) is None

    # Raise it again, then verify auth failure clears stale connection issues.
    client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientCommunicationError("Gateway down")
    )
    for _ in range(API_REPAIR_FAILURE_THRESHOLD):
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()
    assert issue_reg.async_get_issue(DOMAIN, comm_issue_id) is not None

    client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientAuthenticationError("Invalid token")
    )
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
    assert issue_reg.async_get_issue(DOMAIN, comm_issue_id) is None


async def test_missing_station_coordinates_issue_lifecycle(
    hass: HomeAssistant,
) -> None:
    """Missing station coordinates raises warning and clears when coords appear."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)
    client = _create_mock_client(with_coords=False)
    coordinator = BrandweerroosterDataUpdateCoordinator(hass, entry, client)
    issue_reg = ir.async_get(hass)
    coords_issue_id = issue_id_for_entry(
        ISSUE_STATION_MISSING_COORDINATES, entry.entry_id
    )

    await coordinator._async_update_data()
    issue = issue_reg.async_get_issue(DOMAIN, coords_issue_id)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.translation_placeholders == {
        "station_name": "Kazerne Centrum",
        "service_name": "Brandweerrooster",
    }

    client.async_get_group.return_value = {
        **SAMPLE_GROUPS[0],
        "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
    }
    await coordinator._async_update_data()
    assert issue_reg.async_get_issue(DOMAIN, coords_issue_id) is None


def test_sanitize_error_placeholder_handles_empty_and_long() -> None:
    """Sanitizer falls back to class name and truncates overly long messages."""
    assert sanitize_error_placeholder(ValueError("")) == "ValueError"
    long_msg = "x" * (MAX_ERROR_PLACEHOLDER_LEN + 50)
    sanitized = sanitize_error_placeholder(RuntimeError(long_msg))
    assert len(sanitized) == MAX_ERROR_PLACEHOLDER_LEN
    assert sanitized.endswith("...")


# ---------------------------------------------------------------------------
# WebSocket repair callback tests
# ---------------------------------------------------------------------------


async def test_websocket_callbacks_on_failures_and_confirm() -> None:
    """WebSocket invokes on_connection_failed with count and on_connected on confirm."""
    failure_counts: list[int] = []
    connected_calls = 0

    ws_holder: list[BrandweerroosterIncidentWebsocket] = []

    def _on_connected() -> None:
        nonlocal connected_calls
        connected_calls += 1
        ws_holder[0]._stopped = True
        ws_holder[0]._stop_event.set()

    confirm_ws = _FakeWebSocket([_text_msg({"type": "confirm_subscription"})])
    session = MagicMock()
    session.ws_connect = MagicMock(
        side_effect=[
            aiohttp.ClientConnectionError("boom 1"),
            aiohttp.ClientConnectionError("boom 2"),
            aiohttp.ClientConnectionError("boom 3"),
            confirm_ws,
        ]
    )

    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="valid-token")

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=MagicMock(),
        on_connected=_on_connected,
        on_connection_failed=failure_counts.append,
        reconnect_initial_delay=0.0,
        reconnect_max_delay=0.0,
    )
    ws_holder.append(ws_client)

    await ws_client.async_listen()

    assert failure_counts == [1, 2, 3]
    assert connected_calls == 1


async def test_setup_entry_wires_ws_repair_callbacks_and_cleanup(
    hass: HomeAssistant,
) -> None:
    """Integration setup wires WS repair issue callbacks and cleans up per entry."""
    entry_a = _create_mock_entry(
        entry_id="entry_a", station_name="Station A", group_id=10
    )
    entry_b = _create_mock_entry(
        entry_id="entry_b", station_name="Station B", group_id=20
    )
    entry_a.add_to_hass(hass)
    entry_b.add_to_hass(hass)

    # Seed an issue on entry_b to verify multi-station isolation.
    async_create_repair_issue(
        hass,
        entry_b,
        ISSUE_WEBSOCKET_DISCONNECTED,
        severity=ir.IssueSeverity.WARNING,
        is_fixable=True,
    )

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            return_value=_create_mock_client(with_coords=True),
        ),
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
    ):
        mock_ws = mock_ws_cls.return_value
        mock_ws.start = MagicMock()
        mock_ws.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry_a.entry_id)
        await hass.async_block_till_done()

        ws_kwargs = next(
            call.kwargs
            for call in mock_ws_cls.call_args_list
            if call.kwargs["group_id"] == 10
        )
        on_failed = ws_kwargs["on_connection_failed"]
        on_connected = ws_kwargs["on_connected"]
        on_auth_error = ws_kwargs["on_auth_error"]

        issue_reg = ir.async_get(hass)
        ws_issue_a = issue_id_for_entry(ISSUE_WEBSOCKET_DISCONNECTED, entry_a.entry_id)
        ws_issue_b = issue_id_for_entry(ISSUE_WEBSOCKET_DISCONNECTED, entry_b.entry_id)

        on_failed(WS_REPAIR_FAILURE_THRESHOLD - 1)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is None

        on_failed(WS_REPAIR_FAILURE_THRESHOLD)
        issue = issue_reg.async_get_issue(DOMAIN, ws_issue_a)
        assert issue is not None
        assert issue.is_fixable is True

        on_connected()
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is None

        # Auth error clears WS disconnect issue and triggers reauth.
        on_failed(WS_REPAIR_FAILURE_THRESHOLD)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is not None
        with patch.object(entry_a, "async_start_reauth") as mock_reauth:
            on_auth_error()
            mock_reauth.assert_called_once_with(hass)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is None

        # Re-raise and verify unload clears entry_a without touching entry_b.
        on_failed(WS_REPAIR_FAILURE_THRESHOLD)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is not None
        assert await async_unload_entry(hass, entry_a)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_a) is None
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_b) is not None

        # Removing entry_b cleans up its remaining issue.
        await async_remove_entry(hass, entry_b)
        assert issue_reg.async_get_issue(DOMAIN, ws_issue_b) is None


# ---------------------------------------------------------------------------
# Fix flow tests
# ---------------------------------------------------------------------------


async def test_fix_flow_websocket_and_comm_error(hass: HomeAssistant) -> None:
    """Fix flows restart WS / refresh coordinator and abort cleanly when unloaded."""
    entry = _create_mock_entry(entry_id="fix_entry")
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            return_value=_create_mock_client(with_coords=True),
        ),
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
    ):
        mock_ws = mock_ws_cls.return_value
        mock_ws.start = MagicMock()
        mock_ws.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED

        mock_ws.start.reset_mock()
        mock_ws.async_stop.reset_mock()

        # WebSocket disconnect fix flow.
        async_create_repair_issue(
            hass,
            entry,
            ISSUE_WEBSOCKET_DISCONNECTED,
            severity=ir.IssueSeverity.WARNING,
            is_fixable=True,
        )
        ws_issue_id = issue_id_for_entry(ISSUE_WEBSOCKET_DISCONNECTED, entry.entry_id)
        ws_issue = ir.async_get(hass).async_get_issue(DOMAIN, ws_issue_id)
        assert ws_issue is not None

        with patch.object(
            entry.runtime_data.coordinator,
            "async_request_refresh",
            new=AsyncMock(),
        ) as mock_refresh:
            flow = await async_create_fix_flow(hass, ws_issue_id, ws_issue.data)
            flow.hass = hass
            flow.handler = DOMAIN
            flow.context = {"issue_id": ws_issue_id}

            form = await flow.async_step_init()
            assert form["type"] is FlowResultType.FORM
            assert form["step_id"] == "confirm"
            assert form["description_placeholders"] == ws_issue.translation_placeholders

            result = await flow.async_step_confirm({})
            assert result["type"] is FlowResultType.CREATE_ENTRY
            mock_ws.async_stop.assert_awaited_once()
            mock_ws.start.assert_called_once_with(hass, entry)
            mock_refresh.assert_awaited_once()

        # API communication error fix flow.
        async_create_repair_issue(
            hass,
            entry,
            ISSUE_API_COMMUNICATION_ERROR,
            severity=ir.IssueSeverity.ERROR,
            is_fixable=True,
            extra_placeholders={"error": "Timeout"},
        )
        comm_issue_id = issue_id_for_entry(
            ISSUE_API_COMMUNICATION_ERROR, entry.entry_id
        )
        comm_issue = ir.async_get(hass).async_get_issue(DOMAIN, comm_issue_id)
        assert comm_issue is not None

        with patch.object(
            entry.runtime_data.coordinator,
            "async_request_refresh",
            new=AsyncMock(),
        ) as mock_refresh:
            flow = await async_create_fix_flow(hass, comm_issue_id, comm_issue.data)
            flow.hass = hass
            flow.handler = DOMAIN
            flow.context = {"issue_id": comm_issue_id}
            result = await flow.async_step_confirm({})
            assert result["type"] is FlowResultType.CREATE_ENTRY
            mock_refresh.assert_awaited_once()

        # Unknown issue type falls back to ConfirmRepairFlow.
        fallback = await async_create_fix_flow(hass, "other", {"issue_type": "other"})
        assert isinstance(fallback, ConfirmRepairFlow)


async def test_fix_flow_aborts_when_unloaded_or_missing(hass: HomeAssistant) -> None:
    """Fix flows abort when an entry is unloaded and drop orphan missing issues."""
    entry = _create_mock_entry(entry_id="unloaded_entry")
    entry.add_to_hass(hass)
    ws_issue_id = issue_id_for_entry(ISSUE_WEBSOCKET_DISCONNECTED, entry.entry_id)

    flow = await async_create_fix_flow(
        hass,
        ws_issue_id,
        {"entry_id": entry.entry_id, "issue_type": ISSUE_WEBSOCKET_DISCONNECTED},
    )
    flow.hass = hass
    flow.handler = DOMAIN
    flow.context = {"issue_id": ws_issue_id}
    result = await flow.async_step_confirm({})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_loaded"

    # Missing entry deletes orphan issue and aborts.
    missing_id = issue_id_for_entry(ISSUE_WEBSOCKET_DISCONNECTED, "nonexistent")
    ir.async_create_issue(
        hass,
        DOMAIN,
        missing_id,
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_WEBSOCKET_DISCONNECTED,
        data={
            "entry_id": "nonexistent",
            "issue_type": ISSUE_WEBSOCKET_DISCONNECTED,
        },
    )
    flow = await async_create_fix_flow(
        hass,
        missing_id,
        {"entry_id": "nonexistent", "issue_type": ISSUE_WEBSOCKET_DISCONNECTED},
    )
    flow.hass = hass
    flow.handler = DOMAIN
    flow.context = {"issue_id": missing_id}
    result = await flow.async_step_confirm({})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_loaded"
    assert ir.async_get(hass).async_get_issue(DOMAIN, missing_id) is None


# ---------------------------------------------------------------------------
# Translation placeholder parity tests
# ---------------------------------------------------------------------------


def _collect_placeholders(obj: Any) -> set[str]:
    """Recursively collect {placeholder} names inside translation strings."""
    found: set[str] = set()
    if isinstance(obj, str):
        found.update(PLACEHOLDER_RE.findall(obj))
    elif isinstance(obj, dict):
        for val in obj.values():
            found.update(_collect_placeholders(val))
    return found


def test_issue_translations_and_placeholders_match() -> None:
    """All 4 repair issues exist in en/nl/strings with identical placeholders."""
    strings = json.loads((INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (INTEGRATION_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    nl = json.loads(
        (INTEGRATION_DIR / "translations" / "nl.json").read_text(encoding="utf-8")
    )

    assert set(strings["issues"].keys()) == set(ENTRY_ISSUE_KEYS)
    assert strings["issues"] == en["issues"]
    assert set(nl["issues"].keys()) == set(ENTRY_ISSUE_KEYS)

    for key in ENTRY_ISSUE_KEYS:
        assert _collect_placeholders(strings["issues"][key]) == _collect_placeholders(
            nl["issues"][key]
        )
