# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster ActionCable WebSocket client."""

from __future__ import annotations

import asyncio
import json
from http import HTTPStatus
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
from aiohttp import WSMessage, WSMsgType

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    HOST_FIRESERVICEROTA,
    WS_BASE_URL,
    WS_CHANNEL_INCIDENTS,
)
from custom_components.brandweerrooster.websocket import (
    BrandweerroosterIncidentWebsocket,
)


class _FakeWebSocket:
    """Minimal async iterator/context-manager simulating aiohttp WebSocket."""

    def __init__(self, messages: list[WSMessage]) -> None:
        self._messages = iter(messages)
        self.sent_json: list[dict[str, Any]] = []
        self.closed = False

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        self.closed = True

    async def send_json(self, payload: dict[str, Any]) -> None:
        self.sent_json.append(payload)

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


async def test_api_client_async_get_access_token() -> None:
    """async_get_access_token returns existing valid token or refreshes when forced."""
    mock_session = MagicMock()
    tokens = BrandweerroosterTokens(access_token="tok-1", refresh_token="ref-1")
    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=mock_session,
        tokens=tokens,
    )

    assert await client.async_get_access_token() == "tok-1"

    client.async_refresh_token = AsyncMock(  # type: ignore[method-assign]
        side_effect=lambda: (
            setattr(tokens, "access_token", "tok-2") or {"access_token": "tok-2"}
        )
    )
    assert await client.async_get_access_token(force_refresh=True) == "tok-2"


async def test_websocket_subscribes_and_dispatches_incidents() -> None:
    """WebSocket subscribes to IncidentNotificationsChannel and ignores pings."""
    fake_ws = _FakeWebSocket(
        [
            _text_msg({"type": "welcome"}),
            _text_msg({"type": "ping", "message": 123456}),
            _text_msg({"type": "confirm_subscription"}),
            _text_msg({"message": {"id": 9001, "type": "incident_alert"}}),
            _text_msg(
                {
                    "message": json.dumps(
                        {"incident": {"id": 9002, "type": "incident_alert"}}
                    )
                }
            ),
        ]
    )

    received: list[dict[str, Any]] = []
    ws_client_holder: list[BrandweerroosterIncidentWebsocket] = []

    async def _on_incident(incident: dict[str, Any]) -> None:
        received.append(incident)
        if len(received) == 2:
            ws_client_holder[0]._stopped = True
            ws_client_holder[0]._stop_event.set()

    session = MagicMock()
    session.ws_connect = MagicMock(return_value=fake_ws)

    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="valid-token")

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=_on_incident,
        reconnect_initial_delay=0.01,
    )
    ws_client_holder.append(ws_client)

    await ws_client.async_listen()

    assert session.ws_connect.call_count == 1
    connected_url = session.ws_connect.call_args.args[0]
    assert "access_token=valid-token" in connected_url

    assert fake_ws.sent_json == [
        {
            "command": "subscribe",
            "identifier": json.dumps(
                {"channel": WS_CHANNEL_INCIDENTS, "group_id": "10"},
                separators=(",", ":"),
            ),
        }
    ]
    assert received == [
        {"id": 9001, "type": "incident_alert"},
        {"id": 9002, "type": "incident_alert"},
    ]


async def test_websocket_refreshes_token_on_unauthorized_disconnect() -> None:
    """Unauthorized ActionCable disconnect forces token refresh on reconnect."""
    ws_first = _FakeWebSocket(
        [_text_msg({"type": "disconnect", "reason": "unauthorized"})]
    )
    ws_second = _FakeWebSocket([_text_msg({"type": "confirm_subscription"})])

    session = MagicMock()
    session.ws_connect = MagicMock(side_effect=[ws_first, ws_second])

    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(
        side_effect=["stale-token", "fresh-token"]
    )

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        reconnect_initial_delay=0.01,
    )

    def _stop_after_second(*_args: Any, **_kwargs: Any) -> Any:
        if session.ws_connect.call_count == 2:
            ws_client._stopped = True
            ws_client._stop_event.set()
            return ws_second
        return ws_first

    session.ws_connect.side_effect = _stop_after_second
    await ws_client.async_listen()

    assert api_client.async_get_access_token.await_args_list[0].kwargs == {
        "force_refresh": False
    }
    assert api_client.async_get_access_token.await_args_list[1].kwargs == {
        "force_refresh": True
    }


async def test_websocket_stops_and_notifies_on_repeated_401_handshake() -> None:
    """Repeated HTTP 401 handshake invokes on_auth_error and exits loop."""
    request_info = MagicMock()
    handshake_err = aiohttp.WSServerHandshakeError(
        request_info=request_info,
        history=(),
        status=HTTPStatus.UNAUTHORIZED,
        message="Unauthorized",
    )

    session = MagicMock()
    session.ws_connect = MagicMock(side_effect=handshake_err)

    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="bad-token")

    auth_errors: list[bool] = []
    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        on_auth_error=lambda: auth_errors.append(True),
        reconnect_initial_delay=0.01,
    )

    await ws_client.async_listen()

    assert len(auth_errors) == 1
    assert api_client.async_get_access_token.await_count == 2


async def test_websocket_stops_when_token_auth_fails() -> None:
    """Authentication error fetching token triggers on_auth_error and stops."""
    session = MagicMock()
    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(
        side_effect=BrandweerroosterApiClientAuthenticationError("revoked")
    )
    auth_errors: list[bool] = []

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        on_auth_error=lambda: auth_errors.append(True),
    )

    await ws_client.async_listen()

    assert len(auth_errors) == 1
    session.ws_connect.assert_not_called()


@pytest.mark.asyncio
async def test_websocket_async_stop_cancels_backoff() -> None:
    """async_stop wakes up and stops an active backoff wait cleanly."""
    session = MagicMock()
    session.ws_connect = MagicMock(side_effect=TimeoutError("connect timeout"))

    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="tok")

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        reconnect_initial_delay=60.0,
    )

    ws_client._task = asyncio.create_task(ws_client.async_listen())
    await asyncio.sleep(0.05)
    await ws_client.async_stop()
    assert ws_client._task is None


def test_websocket_properties_and_host_resolution() -> None:
    """Properties expose URL/group/state and fall back to default host."""
    client_with_host = MagicMock()
    client_with_host.host = HOST_FIRESERVICEROTA
    ws_fsr = BrandweerroosterIncidentWebsocket(
        session=MagicMock(),
        client=client_with_host,
        group_id=55,
        on_incident=AsyncMock(),
    )
    assert HOST_FIRESERVICEROTA in ws_fsr.ws_url
    assert ws_fsr.group_id == 55
    assert ws_fsr.is_connected is False
    assert ws_fsr.is_running is False

    client_without_host = MagicMock()
    client_without_host.host = None
    ws_default = BrandweerroosterIncidentWebsocket(
        session=MagicMock(),
        client=client_without_host,
        group_id=10,
        on_incident=AsyncMock(),
    )
    assert ws_default.ws_url == WS_BASE_URL


async def test_websocket_start_idempotent_and_stop_closes_open_ws() -> None:
    """start() avoids duplicate tasks and async_stop() closes an open WebSocket."""
    entry = MagicMock()
    fake_task = MagicMock()
    fake_task.done.return_value = False
    created_coros: list[Any] = []

    def _create_bg(_hass: Any, coro: Any, *, name: str) -> Any:
        assert name.endswith("_ws")
        created_coros.append(coro)
        return fake_task

    entry.async_create_background_task = MagicMock(side_effect=_create_bg)

    ws_client = BrandweerroosterIncidentWebsocket(
        session=MagicMock(),
        client=MagicMock(),
        group_id=10,
        on_incident=AsyncMock(),
    )
    ws_client.start(MagicMock(), entry)
    ws_client.start(MagicMock(), entry)
    assert entry.async_create_background_task.call_count == 1
    assert ws_client.is_running is True
    for coro in created_coros:
        coro.close()

    # Open fake WS + real cancellable task for async_stop
    open_ws = _FakeWebSocket([])
    ws_client._ws = open_ws  # type: ignore[assignment]
    assert ws_client.is_connected is True

    async def _hang() -> None:
        await asyncio.sleep(10)

    ws_client._task = asyncio.create_task(_hang())
    await ws_client.async_stop()
    assert open_ws.closed is True
    assert ws_client._task is None


async def test_websocket_transient_token_error_retries_and_notifies() -> None:
    """Transient token errors notify connection failure and retry after backoff."""
    ws_ok = _FakeWebSocket([_text_msg({"type": "confirm_subscription"})])
    session = MagicMock()
    session.ws_connect = MagicMock(return_value=ws_ok)
    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(
        side_effect=[
            BrandweerroosterApiClientCommunicationError("temporary outage"),
            "valid-tok",
        ]
    )
    failures: list[int] = []
    connected: list[bool] = []
    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        on_connected=lambda: (
            connected.append(True),
            setattr(ws_client, "_stopped", True),
            ws_client._stop_event.set(),
        ),
        on_connection_failed=failures.append,
        reconnect_initial_delay=0.01,
    )
    await ws_client.async_listen()
    assert failures == [1]
    assert connected == [True]


async def test_websocket_handles_malformed_frames_control_and_callback_errors() -> None:
    """Malformed frames, reject_subscription, and callback exceptions are handled."""
    fake_ws = _FakeWebSocket(
        [
            WSMessage(type=WSMsgType.TEXT, data="{not-json", extra=None),
            WSMessage(type=WSMsgType.TEXT, data="[1, 2, 3]", extra=None),
            _text_msg({"message": "{bad-incident-json"}),
            _text_msg({"message": 12345}),
            _text_msg({"message": {"id": 9100, "type": "incident_alert"}}),
            _text_msg({"type": "reject_subscription"}),
        ]
    )
    session = MagicMock()
    session.ws_connect = MagicMock(return_value=fake_ws)
    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="tok")
    on_incident = AsyncMock(side_effect=RuntimeError("handler bug"))
    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=on_incident,
        reconnect_initial_delay=0.01,
    )
    # Stop right after first connection finishes
    orig_run = ws_client._async_run_connection

    async def _run_once(token: str) -> Any:
        outcome = await orig_run(token)
        ws_client._stopped = True
        ws_client._stop_event.set()
        return outcome

    ws_client._async_run_connection = _run_once  # type: ignore[method-assign]
    await ws_client.async_listen()
    on_incident.assert_awaited_once()


async def test_websocket_closed_frame_500_handshake_and_cancel_close() -> None:
    """CLOSED frames, HTTP 500 handshakes, and cancellation close cleanly."""
    ws_closed = _FakeWebSocket([WSMessage(type=WSMsgType.CLOSED, data="", extra=None)])
    err_500 = aiohttp.WSServerHandshakeError(
        request_info=MagicMock(),
        history=(),
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        message="Server Error",
    )
    session = MagicMock()
    session.ws_connect = MagicMock(side_effect=[ws_closed, err_500])
    api_client = MagicMock()
    api_client.async_get_access_token = AsyncMock(return_value="tok")
    failures: list[int] = []

    ws_client = BrandweerroosterIncidentWebsocket(
        session=session,
        client=api_client,
        group_id=10,
        on_incident=AsyncMock(),
        on_connection_failed=lambda count: (
            failures.append(count),
            setattr(ws_client, "_stopped", count >= 2),
            ws_client._stop_event.set() if count >= 2 else None,
        ),
        reconnect_initial_delay=0.01,
    )
    await ws_client.async_listen()
    assert failures == [1, 2]

    # _async_close_ws closes open websocket and clears reference
    open_ws = _FakeWebSocket([])
    ws_client._ws = open_ws  # type: ignore[assignment]
    await ws_client._async_close_ws()
    assert open_ws.closed is True
    assert ws_client._ws is None
