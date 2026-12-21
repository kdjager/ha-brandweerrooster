# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""ActionCable WebSocket client for real-time Brandweerrooster incidents."""

from __future__ import annotations

import asyncio
import inspect
import json
from contextlib import suppress
from enum import StrEnum
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

import aiohttp

from .api import (
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientError,
)
from .const import (
    DOMAIN,
    LOGGER,
    WS_BASE_URL,
    WS_CHANNEL_INCIDENTS,
    WS_HEARTBEAT_INTERVAL,
    WS_RECEIVE_TIMEOUT,
    WS_RECONNECT_INITIAL_DELAY,
    WS_RECONNECT_MAX_DELAY,
    build_ws_url,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from .api import BrandweerroosterApiClient
    from .data import BrandweerroosterConfigEntry


class BrandweerroosterIncidentWebsocket:
    """Manage the ActionCable WebSocket connection for IncidentNotificationsChannel."""

    def __init__(  # noqa: PLR0913
        self,
        session: aiohttp.ClientSession,
        client: BrandweerroosterApiClient,
        group_id: int,
        on_incident: Callable[[dict[str, Any]], Any],
        *,
        host: str | None = None,
        on_auth_error: Callable[[], None] | None = None,
        on_connected: Callable[[], None] | None = None,
        on_connection_failed: Callable[[int], None] | None = None,
        reconnect_initial_delay: float = WS_RECONNECT_INITIAL_DELAY,
        reconnect_max_delay: float = WS_RECONNECT_MAX_DELAY,
        heartbeat: float = WS_HEARTBEAT_INTERVAL,
        receive_timeout: float = WS_RECEIVE_TIMEOUT,
    ) -> None:
        """Initialize the WebSocket manager."""
        self._session = session
        self._client = client
        self._group_id = group_id
        self._on_incident = on_incident
        client_host = getattr(client, "host", None)
        if host is not None:
            self._ws_url = build_ws_url(host)
        elif isinstance(client_host, str) and client_host.strip():
            self._ws_url = build_ws_url(client_host)
        else:
            self._ws_url = WS_BASE_URL
        self._on_auth_error = on_auth_error
        self._on_connected = on_connected
        self._on_connection_failed = on_connection_failed
        self._reconnect_initial_delay = reconnect_initial_delay
        self._reconnect_max_delay = reconnect_max_delay
        self._heartbeat = heartbeat
        self._receive_timeout = receive_timeout

        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._stopped = False

    @property
    def ws_url(self) -> str:
        """Return the WebSocket endpoint URL without authentication tokens."""
        return self._ws_url

    @property
    def group_id(self) -> int:
        """Return the monitored station group ID."""
        return self._group_id

    @property
    def is_connected(self) -> bool:
        """Return True if the WebSocket connection is currently open."""
        return self._ws is not None and not self._ws.closed

    @property
    def is_running(self) -> bool:
        """Return True if the background listener task is active."""
        return self._task is not None and not self._task.done() and not self._stopped

    def start(self, hass: HomeAssistant, entry: BrandweerroosterConfigEntry) -> None:
        """Start the background WebSocket listener task."""
        if self._task is not None and not self._task.done():
            return
        self._stopped = False
        self._stop_event.clear()
        self._task = entry.async_create_background_task(
            hass,
            self.async_listen(),
            name=f"{DOMAIN}_{entry.entry_id}_ws",
        )

    async def async_stop(self) -> None:
        """Stop the WebSocket connection and background listener task."""
        self._stopped = True
        self._stop_event.set()
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def async_listen(self) -> None:
        """Connect, subscribe, and reconnect on transient failures until stopped."""
        delay = self._reconnect_initial_delay
        force_refresh = False
        auth_failures = 0
        consecutive_failures = 0

        try:
            while not self._stopped:
                token = await self._async_acquire_token(force_refresh=force_refresh)
                if token is None:
                    break
                if isinstance(token, _RetryLater):
                    consecutive_failures += 1
                    self._notify_connection_failed(consecutive_failures)
                    await self._async_wait_backoff(delay)
                    delay = min(delay * 2, self._reconnect_max_delay)
                    continue

                force_refresh = False
                result = await self._async_run_connection(token)
                if result == _ConnectionOutcome.AUTH_RETRY:
                    auth_failures += 1
                    if auth_failures > 1:
                        LOGGER.error(
                            "WebSocket authentication failed repeatedly for group %s",
                            self._group_id,
                        )
                        self._notify_auth_error()
                        break
                    force_refresh = True
                    continue

                if result == _ConnectionOutcome.SUBSCRIBED_THEN_CLOSED:
                    delay = self._reconnect_initial_delay
                    auth_failures = 0
                    consecutive_failures = 0
                elif result == _ConnectionOutcome.TRANSIENT_ERROR and not self._stopped:
                    consecutive_failures += 1
                    self._notify_connection_failed(consecutive_failures)

                if not self._stopped:
                    await self._async_wait_backoff(delay)
                    delay = min(delay * 2, self._reconnect_max_delay)
        except asyncio.CancelledError:
            await self._async_close_ws()
            raise

    async def _async_acquire_token(
        self,
        *,
        force_refresh: bool,
    ) -> str | _RetryLater | None:
        """Obtain an access token, distinguishing fatal auth vs transient failures."""
        try:
            return await self._client.async_get_access_token(
                force_refresh=force_refresh,
            )
        except BrandweerroosterApiClientAuthenticationError as err:
            LOGGER.error(
                "Authentication error acquiring WebSocket token for group %s: %s",
                self._group_id,
                err,
            )
            self._notify_auth_error()
            return None
        except BrandweerroosterApiClientError as err:
            LOGGER.warning(
                "Transient error acquiring WebSocket token for group %s: %s",
                self._group_id,
                err,
            )
            return _RetryLater()

    async def _async_run_connection(self, token: str) -> _ConnectionOutcome:
        """Open a WebSocket session, subscribe, and process incoming frames."""
        url = f"{self._ws_url}?{urlencode({'access_token': token})}"
        subscribed = False

        try:
            async with self._session.ws_connect(
                url,
                heartbeat=self._heartbeat,
                receive_timeout=self._receive_timeout,
            ) as ws:
                self._ws = ws
                await ws.send_json(self._build_subscribe_payload())

                async for msg in ws:
                    if self._stopped:
                        break
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        frame_action = await self._handle_text_message(msg.data)
                        if frame_action == _FrameAction.CONFIRMED:
                            subscribed = True
                            self._notify_connected()
                        elif frame_action == _FrameAction.REAUTH:
                            return _ConnectionOutcome.AUTH_RETRY
                        elif frame_action == _FrameAction.DISCONNECT:
                            break
                    elif msg.type in (
                        aiohttp.WSMsgType.CLOSED,
                        aiohttp.WSMsgType.CLOSING,
                        aiohttp.WSMsgType.ERROR,
                    ):
                        break
        except aiohttp.WSServerHandshakeError as err:
            if err.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                LOGGER.warning(
                    "WebSocket handshake rejected (%s) for group %s; refreshing token",
                    err.status,
                    self._group_id,
                )
                return _ConnectionOutcome.AUTH_RETRY
            LOGGER.warning(
                "WebSocket handshake failed (%s) for group %s: %s",
                err.status,
                self._group_id,
                err,
            )
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            if not self._stopped:
                LOGGER.warning(
                    "WebSocket connection error for group %s: %s",
                    self._group_id,
                    err,
                )
        finally:
            self._ws = None

        return (
            _ConnectionOutcome.SUBSCRIBED_THEN_CLOSED
            if subscribed
            else _ConnectionOutcome.TRANSIENT_ERROR
        )

    def _build_subscribe_payload(self) -> dict[str, str]:
        """Build the ActionCable subscribe command payload."""
        return {
            "command": "subscribe",
            "identifier": json.dumps(
                {
                    "channel": WS_CHANNEL_INCIDENTS,
                    "group_id": str(self._group_id),
                },
                separators=(",", ":"),
            ),
        }

    async def _handle_text_message(self, raw_data: str) -> _FrameAction:
        """Process a single ActionCable JSON frame."""
        action = _FrameAction.CONTINUE
        try:
            payload = json.loads(raw_data)
        except ValueError:
            LOGGER.debug("Ignoring non-JSON WebSocket frame")
            return action

        if not isinstance(payload, dict):
            return action

        msg_type = payload.get("type")
        if msg_type in _CONTROL_FRAME_ACTIONS:
            action = _CONTROL_FRAME_ACTIONS[msg_type]
            if msg_type == "confirm_subscription":
                LOGGER.debug(
                    "Subscribed to %s for group %s",
                    WS_CHANNEL_INCIDENTS,
                    self._group_id,
                )
            elif msg_type == "reject_subscription":
                LOGGER.error(
                    "WebSocket subscription rejected for %s (group %s)",
                    WS_CHANNEL_INCIDENTS,
                    self._group_id,
                )
        elif msg_type == "disconnect":
            reason = payload.get("reason")
            LOGGER.warning("WebSocket disconnected by server (reason=%s)", reason)
            action = (
                _FrameAction.REAUTH
                if reason == "unauthorized"
                else _FrameAction.DISCONNECT
            )
        elif "message" in payload:
            await self._dispatch_incident_message(payload["message"])

        return action

    async def _dispatch_incident_message(self, message: Any) -> None:
        """Parse and forward an incident message to the registered callback."""
        if isinstance(message, str):
            try:
                message = json.loads(message)
            except ValueError:
                LOGGER.debug("Ignoring non-JSON incident message payload")
                return

        if not isinstance(message, dict):
            return

        if "id" not in message and isinstance(message.get("incident"), dict):
            message = message["incident"]

        try:
            result = self._on_incident(message)
            if inspect.isawaitable(result):
                await result
        except Exception:  # noqa: BLE001
            LOGGER.exception("Error handling real-time incident from WebSocket")

    async def _async_wait_backoff(self, delay: float) -> None:
        """Sleep for the backoff interval unless stop is requested."""
        with suppress(TimeoutError):
            await asyncio.wait_for(self._stop_event.wait(), timeout=delay)

    async def _async_close_ws(self) -> None:
        """Close the active WebSocket connection if open."""
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
        self._ws = None

    def _notify_auth_error(self) -> None:
        """Invoke the optional authentication failure callback."""
        if self._on_auth_error is not None:
            self._on_auth_error()

    def _notify_connected(self) -> None:
        """Invoke the optional subscription confirmation callback."""
        if self._on_connected is not None:
            self._on_connected()

    def _notify_connection_failed(self, consecutive_failures: int) -> None:
        """Invoke the optional connection failure callback."""
        if self._on_connection_failed is not None:
            self._on_connection_failed(consecutive_failures)


class _RetryLater:
    """Sentinel indicating token acquisition hit a transient error."""


class _FrameAction(StrEnum):
    """Outcome of processing a single ActionCable frame."""

    CONTINUE = "continue"
    CONFIRMED = "confirmed"
    REAUTH = "reauth"
    DISCONNECT = "disconnect"


class _ConnectionOutcome(StrEnum):
    """Outcome of a single WebSocket connection attempt."""

    SUBSCRIBED_THEN_CLOSED = "subscribed_then_closed"
    AUTH_RETRY = "auth_retry"
    TRANSIENT_ERROR = "transient_error"


_CONTROL_FRAME_ACTIONS: dict[str, _FrameAction] = {
    "ping": _FrameAction.CONTINUE,
    "welcome": _FrameAction.CONTINUE,
    "confirm_subscription": _FrameAction.CONFIRMED,
    "reject_subscription": _FrameAction.REAUTH,
}
