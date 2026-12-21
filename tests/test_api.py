# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster API client and error handling."""

from __future__ import annotations

import socket
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientError,
    BrandweerroosterApiClientRateLimitError,
    BrandweerroosterApiClientValidationError,
    BrandweerroosterTokens,
    _parse_retry_after,
    _raise_validation_error,
    _verify_response_or_raise,
)
from custom_components.brandweerrooster.const import HOST_FIRESERVICEROTA


def _make_response(
    status: int = HTTPStatus.OK,
    *,
    json_data: Any = None,
    json_error: Exception | None = None,
    headers: dict[str, str] | None = None,
) -> MagicMock:
    """Build a minimal mocked aiohttp.ClientResponse."""
    response = MagicMock(spec=aiohttp.ClientResponse)
    response.status = status
    response.headers = headers or {}
    if json_error is not None:
        response.json = AsyncMock(side_effect=json_error)
    else:
        response.json = AsyncMock(return_value=json_data)
    if status >= 400:
        request_info = MagicMock()
        response.raise_for_status = MagicMock(
            side_effect=aiohttp.ClientResponseError(
                request_info=request_info,
                history=(),
                status=status,
                message=f"HTTP {status}",
            )
        )
    else:
        response.raise_for_status = MagicMock()
    return response


def _make_client(
    session: MagicMock | None = None,
    tokens: BrandweerroosterTokens | None = None,
    *,
    host: str | None = None,
) -> BrandweerroosterApiClient:
    """Construct a BrandweerroosterApiClient with test credentials."""
    kwargs: dict[str, Any] = {}
    if host is not None:
        kwargs["host"] = host
    return BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=session or MagicMock(spec=aiohttp.ClientSession),
        tokens=tokens,
        **kwargs,
    )


@pytest.mark.parametrize(
    ("header_value", "expected"),
    [
        ("12", 12),
        ("12.2", 13),
        ("0", 0),
        ("-5", 60),
        ("nan", 60),
        ("inf", 60),
        ("not-a-number", 60),
        (None, 60),
    ],
)
def test_parse_retry_after(header_value: str | None, expected: int) -> None:
    """_parse_retry_after handles integers, floats, invalid values, and missing."""
    headers = {"Retry-After": header_value} if header_value is not None else {}
    response = _make_response(HTTPStatus.TOO_MANY_REQUESTS, headers=headers)
    assert _parse_retry_after(response) == expected


@pytest.mark.parametrize("status", [HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN])
def test_verify_response_auth_errors(status: int) -> None:
    """HTTP 401 and 403 raise BrandweerroosterApiClientAuthenticationError."""
    response = _make_response(status)
    with pytest.raises(BrandweerroosterApiClientAuthenticationError):
        _verify_response_or_raise(response)


def test_verify_response_rate_limit() -> None:
    """HTTP 429 raises BrandweerroosterApiClientRateLimitError with retry_after."""
    response = _make_response(
        HTTPStatus.TOO_MANY_REQUESTS,
        headers={"Retry-After": "42.5"},
    )
    with pytest.raises(BrandweerroosterApiClientRateLimitError) as err_info:
        _verify_response_or_raise(response)
    assert err_info.value.retry_after == 43


def test_verify_response_server_error() -> None:
    """HTTP 500 propagates aiohttp.ClientResponseError."""
    response = _make_response(HTTPStatus.INTERNAL_SERVER_ERROR)
    with pytest.raises(aiohttp.ClientResponseError):
        _verify_response_or_raise(response)


async def test_raise_validation_error_variants() -> None:
    """_raise_validation_error extracts structured details or falls back cleanly."""
    rich = _make_response(
        HTTPStatus.UNPROCESSABLE_ENTITY,
        json_data={
            "message": "Schedule conflict",
            "schedule_warnings": {"overlap": True},
            "validation_errors": {"start_time": ["invalid"]},
        },
    )
    with pytest.raises(BrandweerroosterApiClientValidationError) as rich_err:
        await _raise_validation_error(rich)
    assert str(rich_err.value) == "Schedule conflict"
    assert rich_err.value.schedule_warnings == {"overlap": True}
    assert rich_err.value.validation_errors == {"start_time": ["invalid"]}

    non_dict = _make_response(HTTPStatus.UNPROCESSABLE_ENTITY, json_data=["bad"])
    with pytest.raises(BrandweerroosterApiClientValidationError, match="Validation"):
        await _raise_validation_error(non_dict)

    invalid_json = _make_response(
        HTTPStatus.UNPROCESSABLE_ENTITY,
        json_error=ValueError("bad json"),
    )
    with pytest.raises(BrandweerroosterApiClientValidationError, match="Validation"):
        await _raise_validation_error(invalid_json)


async def test_client_properties_and_password_auth() -> None:
    """host/tokens properties reflect state and async_authenticate stores tokens."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(
        return_value=_make_response(
            HTTPStatus.OK,
            json_data={
                "access_token": "acc-1",
                "refresh_token": "ref-1",
                "expires_in": 3600,
            },
        )
    )
    client = _make_client(session=session, host=HOST_FIRESERVICEROTA)
    assert client.host == HOST_FIRESERVICEROTA

    data = await client.async_authenticate()
    assert data["access_token"] == "acc-1"
    assert client.tokens.access_token == "acc-1"
    assert client.tokens.refresh_token == "ref-1"
    assert client.tokens.expires_at is not None


@pytest.mark.parametrize(
    ("side_effect", "exc_cls"),
    [
        (TimeoutError("slow"), BrandweerroosterApiClientCommunicationError),
        (aiohttp.ClientError("boom"), BrandweerroosterApiClientCommunicationError),
        (socket.gaierror("dns"), BrandweerroosterApiClientCommunicationError),
    ],
)
async def test_oauth_token_communication_errors(
    side_effect: Exception,
    exc_cls: type[Exception],
) -> None:
    """OAuth network failures map to BrandweerroosterApiClientCommunicationError."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(side_effect=side_effect)
    client = _make_client(session=session)
    with pytest.raises(exc_cls):
        await client.async_authenticate()


async def test_oauth_token_bad_request_raises_auth_error() -> None:
    """HTTP 400 on OAuth token endpoint raises authentication error."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(return_value=_make_response(HTTPStatus.BAD_REQUEST))
    client = _make_client(session=session)
    with pytest.raises(BrandweerroosterApiClientAuthenticationError):
        await client.async_authenticate()


async def test_refresh_token_paths_and_fallback() -> None:
    """async_refresh_token handles missing token, success, and 401 fallback."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(
        side_effect=[
            _make_response(
                HTTPStatus.OK,
                json_data={"access_token": "acc-pw", "refresh_token": "ref-pw"},
            ),
            _make_response(
                HTTPStatus.OK,
                json_data={"access_token": "acc-ref", "refresh_token": "ref-2"},
            ),
            _make_response(HTTPStatus.UNAUTHORIZED),
            _make_response(
                HTTPStatus.OK,
                json_data={"access_token": "acc-fallback", "refresh_token": "ref-3"},
            ),
        ]
    )
    client = _make_client(session=session)

    # No refresh token yet -> password grant
    await client.async_refresh_token()
    assert client.tokens.access_token == "acc-pw"

    # Valid refresh token -> refresh grant
    await client.async_refresh_token()
    assert client.tokens.access_token == "acc-ref"

    # Revoked refresh token (401) -> falls back to password grant
    await client.async_refresh_token()
    assert client.tokens.access_token == "acc-fallback"


async def test_ensure_valid_token_and_empty_token_error() -> None:
    """Missing/expired tokens authenticate or refresh; empty token raises auth error."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.post = AsyncMock(
        side_effect=[
            _make_response(
                HTTPStatus.OK,
                json_data={
                    "access_token": "acc-initial",
                    "refresh_token": "ref-initial",
                    "expires_in": 3600,
                },
            ),
            _make_response(
                HTTPStatus.OK,
                json_data={"access_token": "acc-renewed", "expires_in": 3600},
            ),
            _make_response(HTTPStatus.OK, json_data={}),
        ]
    )
    client = _make_client(session=session)

    assert await client.async_get_access_token() == "acc-initial"

    client.tokens.expires_at = datetime.now(UTC) - timedelta(seconds=10)
    assert await client.async_get_access_token() == "acc-renewed"

    with pytest.raises(BrandweerroosterApiClientAuthenticationError):
        await client.async_get_access_token(force_refresh=True)


async def test_api_wrapper_retry_validation_no_content_and_errors() -> None:
    """_api_wrapper handles 401 retry-once, 422, 204, and wrapped exceptions."""
    session = MagicMock(spec=aiohttp.ClientSession)
    tokens = BrandweerroosterTokens(
        access_token="tok-1",
        refresh_token="ref-1",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    client = _make_client(session=session, tokens=tokens)
    session.post = AsyncMock(
        return_value=_make_response(
            HTTPStatus.OK,
            json_data={"access_token": "tok-2", "refresh_token": "ref-2"},
        )
    )

    # 401 triggers refresh + retry once
    session.request = AsyncMock(
        side_effect=[
            _make_response(HTTPStatus.UNAUTHORIZED),
            _make_response(HTTPStatus.OK, json_data={"ok": True}),
        ]
    )
    assert await client.async_get_groups() == {"ok": True}
    assert session.request.await_count == 2

    # Second 401 on retry does not loop
    session.request = AsyncMock(return_value=_make_response(HTTPStatus.UNAUTHORIZED))
    with pytest.raises(BrandweerroosterApiClientAuthenticationError):
        await client.async_get_groups()

    # 422 validation error
    session.request = AsyncMock(
        return_value=_make_response(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            json_data={"message": "Invalid exception"},
        )
    )
    with pytest.raises(BrandweerroosterApiClientValidationError):
        await client.async_get_groups()

    # 204 No Content returns None
    session.request = AsyncMock(return_value=_make_response(HTTPStatus.NO_CONTENT))
    assert await client.async_get_groups() is None


@pytest.mark.parametrize(
    ("side_effect", "exc_cls"),
    [
        (TimeoutError("timeout"), BrandweerroosterApiClientCommunicationError),
        (aiohttp.ClientError("conn"), BrandweerroosterApiClientCommunicationError),
        (socket.gaierror("dns"), BrandweerroosterApiClientCommunicationError),
        (RuntimeError("unexpected"), BrandweerroosterApiClientError),
    ],
)
async def test_api_wrapper_exception_mapping(
    side_effect: Exception,
    exc_cls: type[Exception],
) -> None:
    """_api_wrapper wraps timeout, network, and unexpected exceptions."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.request = AsyncMock(side_effect=side_effect)
    tokens = BrandweerroosterTokens(
        access_token="tok-1",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    client = _make_client(session=session, tokens=tokens)
    with pytest.raises(exc_cls):
        await client.async_get_groups()


async def test_api_endpoints_and_align_day_range() -> None:
    """Endpoint helpers build expected URLs and payloads."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.request = AsyncMock(
        return_value=_make_response(HTTPStatus.OK, json_data=[])
    )
    tokens = BrandweerroosterTokens(
        access_token="tok-1",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    client = _make_client(session=session, tokens=tokens)

    await client.async_get_group(10)
    await client.async_get_tasks()
    await client.async_get_tasks(group_id=10, in_hierarchy=False)
    await client.async_get_memberships(ids=[1, 2])
    await client.async_get_availability_requirements()
    await client.async_get_incident(99)
    await client.async_get_incidents(page=2, per_page=50, request_timeout=30.0)
    await client.async_create_schedule_exception(
        1001,
        datetime(2026, 6, 15, 8, 0, tzinfo=UTC),
        datetime(2026, 6, 15, 10, 0, tzinfo=UTC),
        available=False,
        comments="Holiday",
        availability_code_id=5,
    )
    await client.async_respond_to_incident(
        99, status="acknowledged", membership_id=1001
    )

    urls = [call.kwargs["url"] for call in session.request.await_args_list]
    assert any(u.endswith("/groups/10") for u in urls)
    assert any(u.endswith("/tasks") for u in urls)
    assert any("group_ids=10&in_hierarchy=false" in u for u in urls)
    assert any("ids=1%2C2" in u for u in urls)
    assert any(u.endswith("/availability_requirements") for u in urls)
    assert any(u.endswith("/incidents/99") for u in urls)
    assert any("/incidents?page=2&per_page=50" in u for u in urls)
    assert any("/memberships/1001/schedule_exceptions" in u for u in urls)
    assert any("/incidents/99/incident_responses" in u for u in urls)

    # _align_day_range ensures end > start when end_time <= start_time
    start_dt = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
    aligned_start, aligned_end = client._align_day_range(
        start_dt,
        start_dt - timedelta(days=2),
        1,
    )
    assert aligned_end == aligned_start + timedelta(days=1)
