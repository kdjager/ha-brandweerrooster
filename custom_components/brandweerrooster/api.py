# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""API Client for Brandweerrooster."""

from __future__ import annotations

import asyncio
import math
import socket
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any
from urllib.parse import urlencode

import aiohttp

from .const import (
    DEFAULT_HOST,
    DEFAULT_REQUIREMENT_SCHEDULE_DAYS,
    DEFAULT_SCHEDULE_LOOKAHEAD_DAYS,
    build_api_url,
    build_oauth_token_url,
    normalize_host,
)

BASE_URL = build_api_url(DEFAULT_HOST)
OAUTH_TOKEN_URL = build_oauth_token_url(DEFAULT_HOST)


class BrandweerroosterApiClientError(Exception):
    """Exception to indicate a general API error."""


class BrandweerroosterApiClientCommunicationError(
    BrandweerroosterApiClientError,
):
    """Exception to indicate a communication error."""


class BrandweerroosterApiClientAuthenticationError(
    BrandweerroosterApiClientError,
):
    """Exception to indicate an authentication error."""


class BrandweerroosterApiClientRateLimitError(
    BrandweerroosterApiClientCommunicationError,
):
    """Exception to indicate the API is rate limiting us."""

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        """Store the backoff period requested by the API."""
        super().__init__(message)
        self.retry_after = retry_after


class BrandweerroosterApiClientValidationError(BrandweerroosterApiClientError):
    """Exception to indicate a validation or schedule-warning error (HTTP 422)."""

    def __init__(
        self,
        message: str,
        *,
        schedule_warnings: dict[str, Any] | None = None,
        validation_errors: dict[str, Any] | None = None,
    ) -> None:
        """Store optional API validation and schedule-warning details."""
        super().__init__(message)
        self.schedule_warnings = schedule_warnings
        self.validation_errors = validation_errors


def _parse_retry_after(response: aiohttp.ClientResponse) -> int:
    """Return the backoff period (whole seconds) from the Retry-After header."""
    value: float | None = None
    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        with suppress(ValueError):
            value = float(retry_after)
    if value is not None and math.isfinite(value) and value >= 0:
        return math.ceil(value)
    return 60


def _verify_response_or_raise(response: aiohttp.ClientResponse) -> None:
    """Verify that the response is valid."""
    if response.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        msg = "Invalid credentials or expired token"
        raise BrandweerroosterApiClientAuthenticationError(msg)
    if response.status == HTTPStatus.TOO_MANY_REQUESTS:
        msg = "Rate limited by the API"
        raise BrandweerroosterApiClientRateLimitError(
            msg,
            retry_after=_parse_retry_after(response),
        )
    response.raise_for_status()


async def _raise_validation_error(response: aiohttp.ClientResponse) -> None:
    """Parse an HTTP 422 response and raise a validation error."""
    error_data: dict[str, Any] = {}
    with suppress(ValueError, aiohttp.ContentTypeError):
        parsed_error = await response.json()
        if isinstance(parsed_error, dict):
            error_data = parsed_error
    msg = str(error_data.get("message") or "Validation failed")
    raise BrandweerroosterApiClientValidationError(
        msg,
        schedule_warnings=error_data.get("schedule_warnings"),
        validation_errors=error_data.get("validation_errors"),
    )


@dataclass
class BrandweerroosterTokens:
    """OAuth2 tokens for Brandweerrooster."""

    access_token: str | None = None
    refresh_token: str | None = None
    expires_at: datetime | None = None


class BrandweerroosterApiClient:
    """Asynchronous API Client for Brandweerrooster."""

    def __init__(
        self,
        username: str,
        password: str,
        session: aiohttp.ClientSession,
        tokens: BrandweerroosterTokens | None = None,
        *,
        host: str = DEFAULT_HOST,
    ) -> None:
        """Initialize the API client."""
        self._username = username
        self._password = password
        self._session = session
        self._tokens = tokens or BrandweerroosterTokens()
        self._host = normalize_host(host)
        self._base_url = build_api_url(self._host)
        self._oauth_token_url = build_oauth_token_url(self._host)

    @property
    def host(self) -> str:
        """Return the normalized API hostname."""
        return self._host

    @property
    def tokens(self) -> BrandweerroosterTokens:
        """Return the current OAuth2 tokens."""
        return self._tokens

    async def async_authenticate(self) -> dict[str, Any]:
        """Authenticate using OAuth2 password grant and store tokens."""
        payload = {
            "grant_type": "password",
            "username": self._username,
            "password": self._password,
        }
        return await self._request_oauth_token(payload)

    async def async_refresh_token(self) -> dict[str, Any]:
        """Refresh the access token using the stored refresh token."""
        if not self._tokens.refresh_token:
            return await self.async_authenticate()

        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self._tokens.refresh_token,
        }
        try:
            return await self._request_oauth_token(payload)
        except BrandweerroosterApiClientAuthenticationError:
            # Fallback to full password login if refresh token was revoked/expired
            return await self.async_authenticate()

    async def _request_oauth_token(self, payload: dict[str, str]) -> dict[str, Any]:
        """Perform an OAuth2 token request."""
        try:
            async with asyncio.timeout(10):
                response = await self._session.post(
                    url=self._oauth_token_url,
                    data=payload,
                )
                if response.status == HTTPStatus.BAD_REQUEST:
                    msg = "Invalid credentials or expired token"
                    raise BrandweerroosterApiClientAuthenticationError(msg)
                _verify_response_or_raise(response)
                token_data: dict[str, Any] = await response.json()
        except TimeoutError as exception:
            msg = f"Timeout during OAuth2 token request - {exception}"
            raise BrandweerroosterApiClientCommunicationError(msg) from exception
        except (aiohttp.ClientError, socket.gaierror) as exception:
            msg = f"Communication error during OAuth2 token request - {exception}"
            raise BrandweerroosterApiClientCommunicationError(msg) from exception

        self._tokens.access_token = token_data.get("access_token")
        if "refresh_token" in token_data:
            self._tokens.refresh_token = token_data["refresh_token"]

        expires_in = int(token_data.get("expires_in", 1209600))
        # Refresh 5 minutes early to avoid edge-case expirations
        self._tokens.expires_at = datetime.now(UTC) + timedelta(
            seconds=max(expires_in - 300, 60)
        )
        return token_data

    async def _ensure_valid_token(self) -> None:
        """Ensure we have a valid access token before making an API request."""
        if not self._tokens.access_token:
            await self.async_authenticate()
            return

        if self._tokens.expires_at and datetime.now(UTC) >= self._tokens.expires_at:
            await self.async_refresh_token()

    async def async_get_access_token(self, *, force_refresh: bool = False) -> str:
        """Return a valid OAuth2 access token, refreshing if requested."""
        if force_refresh:
            await self.async_refresh_token()
        else:
            await self._ensure_valid_token()

        if not self._tokens.access_token:
            msg = "No access token available after authentication"
            raise BrandweerroosterApiClientAuthenticationError(msg)

        return self._tokens.access_token

    async def async_get_current_user(self) -> dict[str, Any]:
        """Get the currently authenticated user profile and memberships."""
        result: dict[str, Any] = await self._api_wrapper(
            method="GET",
            endpoint="/users/current",
        )
        return result

    async def async_get_groups(self) -> list[dict[str, Any]]:
        """Get all stations and teams visible to the current user."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint="/groups",
        )
        return result

    async def async_get_group(self, group_id: int) -> dict[str, Any]:
        """Get full details (including coordinates) for one group/station."""
        result: dict[str, Any] = await self._api_wrapper(
            method="GET",
            endpoint=f"/groups/{group_id}",
        )
        return result

    @staticmethod
    def _build_group_scoped_endpoint(
        base_path: str,
        group_id: int | None,
        *,
        in_hierarchy: bool,
    ) -> str:
        """Build an endpoint path optionally filtered by group_ids and hierarchy."""
        if group_id is None:
            return base_path
        params = urlencode(
            {
                "group_ids": str(group_id),
                "in_hierarchy": "true" if in_hierarchy else "false",
            }
        )
        return f"{base_path}?{params}"

    async def async_get_tasks(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
    ) -> list[dict[str, Any]]:
        """Get accessible tasks (vehicles/roles), optionally scoped to a station."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=self._build_group_scoped_endpoint(
                "/tasks",
                group_id,
                in_hierarchy=in_hierarchy,
            ),
        )
        return result

    async def async_get_standby_duty_functions(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
    ) -> list[dict[str, Any]]:
        """Get accessible standby duty functions, optionally scoped to a station."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=self._build_group_scoped_endpoint(
                "/standby_duty_functions",
                group_id,
                in_hierarchy=in_hierarchy,
            ),
        )
        return result

    async def async_get_availability_codes(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
    ) -> list[dict[str, Any]]:
        """Get accessible availability codes, optionally scoped to a station."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=self._build_group_scoped_endpoint(
                "/availability_codes",
                group_id,
                in_hierarchy=in_hierarchy,
            ),
        )
        return result

    async def async_get_skills(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
    ) -> list[dict[str, Any]]:
        """Get accessible skills/competencies, optionally scoped to a station."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=self._build_group_scoped_endpoint(
                "/skills",
                group_id,
                in_hierarchy=in_hierarchy,
            ),
        )
        return result

    async def async_get_announcements(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
    ) -> list[dict[str, Any]]:
        """Get accessible announcements, optionally scoped to a station."""
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=self._build_group_scoped_endpoint(
                "/announcements",
                group_id,
                in_hierarchy=in_hierarchy,
            ),
        )
        return result

    async def async_get_memberships(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
        ids: list[int] | None = None,
        page: int = 1,
        per_page: int = 100,
    ) -> list[dict[str, Any]]:
        """Get accessible memberships, optionally scoped to a station or IDs."""
        params: dict[str, str] = {
            "page": str(page),
            "per_page": str(per_page),
        }
        if group_id is not None:
            params["group_ids"] = str(group_id)
            params["in_hierarchy"] = "true" if in_hierarchy else "false"
        if ids:
            params["ids"] = ",".join(str(item) for item in ids)
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=f"/memberships?{urlencode(params)}",
        )
        return result

    async def async_get_users(
        self,
        group_id: int | None = None,
        *,
        in_hierarchy: bool = True,
        ids: list[int] | None = None,
        page: int = 1,
        per_page: int = 100,
    ) -> list[dict[str, Any]]:
        """Get accessible users, optionally scoped to a station or user IDs."""
        params: dict[str, str] = {
            "page": str(page),
            "per_page": str(per_page),
        }
        if group_id is not None:
            params["group_ids"] = str(group_id)
            params["in_hierarchy"] = "true" if in_hierarchy else "false"
        if ids:
            params["ids"] = ",".join(str(item) for item in ids)
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=f"/users?{urlencode(params)}",
        )
        return result

    async def async_get_availability_requirements(
        self,
        *,
        ids: list[int] | None = None,
        include_hidden: bool = False,
    ) -> list[dict[str, Any]]:
        """Get all accessible availability requirements."""
        params: dict[str, str] = {}
        if ids:
            params["ids"] = ",".join(str(item) for item in ids)
        if include_hidden:
            params["include_hidden"] = "true"
        endpoint = "/availability_requirements"
        if params:
            endpoint = f"{endpoint}?{urlencode(params)}"
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=endpoint,
        )
        return result

    @staticmethod
    def _align_day_range(
        start_time: datetime | None,
        end_time: datetime | None,
        default_days: int,
    ) -> tuple[datetime, datetime]:
        """Align start/end timestamps to local midnight for API caching."""
        start_ref = (
            start_time.astimezone()
            if start_time is not None
            else datetime.now().astimezone()
        )
        start = start_ref.replace(hour=0, minute=0, second=0, microsecond=0)
        if end_time is None:
            end = start + timedelta(days=default_days)
        else:
            end_ref = end_time.astimezone()
            end = end_ref.replace(hour=0, minute=0, second=0, microsecond=0)
            if end < end_ref:
                end += timedelta(days=1)
        if end <= start:
            end = start + timedelta(days=1)
        return start, end

    async def async_get_availability_requirement_schedule(
        self,
        requirement_id: int,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Get status and skill breakdown schedule for one availability requirement."""
        start, end = self._align_day_range(
            start_time,
            end_time,
            DEFAULT_REQUIREMENT_SCHEDULE_DAYS,
        )
        params = urlencode(
            {
                "start_time": start.isoformat(),
                "end_time": end.isoformat(),
            }
        )
        result: dict[str, Any] = await self._api_wrapper(
            method="GET",
            endpoint=f"/availability_requirements/{requirement_id}/schedule?{params}",
        )
        return result

    async def async_get_incident(self, incident_id: int) -> dict[str, Any]:
        """Get full details (including address and coordinates) for one incident."""
        result: dict[str, Any] = await self._api_wrapper(
            method="GET",
            endpoint=f"/incidents/{incident_id}",
        )
        return result

    async def async_get_incidents(
        self,
        page: int = 1,
        per_page: int = 10,
        *,
        request_timeout: float | None = None,
    ) -> list[dict[str, Any]]:
        """Get recent and active incidents."""
        params = urlencode({"page": page, "per_page": per_page})
        result: list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=f"/incidents?{params}",
            request_timeout=10 if request_timeout is None else request_timeout,
        )
        return result

    async def async_get_membership_schedule(
        self,
        membership_id: int,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """Get combined schedule (duties & availability) aligned to start of day."""
        start, end = self._align_day_range(
            start_time,
            end_time,
            DEFAULT_SCHEDULE_LOOKAHEAD_DAYS,
        )

        params = urlencode(
            {
                "start_time": start.isoformat(),
                "end_time": end.isoformat(),
            }
        )
        result: dict[str, Any] | list[dict[str, Any]] = await self._api_wrapper(
            method="GET",
            endpoint=f"/memberships/{membership_id}/combined_schedule?{params}",
        )
        return result

    async def async_create_schedule_exception(  # noqa: PLR0913
        self,
        membership_id: int,
        start_time: datetime,
        end_time: datetime,
        *,
        available: bool | None,
        comments: str | None = None,
        availability_code_id: int | None = None,
        ignore_schedule_warnings: bool = True,
        channel: str = "app",
    ) -> dict[str, Any]:
        """Create a schedule exception (availability update) for a membership."""
        payload: dict[str, Any] = {
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "available": available,
            "ignore_schedule_warnings": ignore_schedule_warnings,
            "channel": channel,
        }
        if comments is not None:
            payload["comments"] = comments
        if availability_code_id is not None:
            payload["availability_code_id"] = availability_code_id

        result: dict[str, Any] = await self._api_wrapper(
            method="POST",
            endpoint=f"/memberships/{membership_id}/schedule_exceptions",
            data=payload,
        )
        return result

    async def async_respond_to_incident(
        self,
        incident_id: int,
        *,
        status: str,
        membership_id: int | None = None,
        channel: str = "home_automation",
    ) -> dict[str, Any]:
        """Confirm or decline attendance for an incident."""
        payload: dict[str, Any] = {
            "status": status,
            "channel": channel,
        }
        if membership_id is not None:
            payload["membership_id"] = membership_id

        result: dict[str, Any] = await self._api_wrapper(
            method="POST",
            endpoint=f"/incidents/{incident_id}/incident_responses",
            data=payload,
        )
        return result

    async def _api_wrapper(
        self,
        method: str,
        endpoint: str,
        data: dict[str, Any] | None = None,
        *,
        retry_on_auth_error: bool = True,
        request_timeout: float = 10,
    ) -> Any:
        """Execute an authenticated request against the Brandweerrooster API."""
        await self._ensure_valid_token()

        url = f"{self._base_url}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self._tokens.access_token}",
            "Accept": "application/json",
        }

        try:
            async with asyncio.timeout(request_timeout):
                response = await self._session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data,
                )
                if response.status == HTTPStatus.UNAUTHORIZED and retry_on_auth_error:
                    await self.async_refresh_token()
                    return await self._api_wrapper(
                        method=method,
                        endpoint=endpoint,
                        data=data,
                        retry_on_auth_error=False,
                        request_timeout=request_timeout,
                    )

                if response.status == HTTPStatus.UNPROCESSABLE_ENTITY:
                    await _raise_validation_error(response)

                _verify_response_or_raise(response)
                if response.status == HTTPStatus.NO_CONTENT:
                    return None
                return await response.json()

        except TimeoutError as exception:
            msg = f"Timeout error fetching {endpoint} - {exception}"
            raise BrandweerroosterApiClientCommunicationError(msg) from exception
        except (aiohttp.ClientError, socket.gaierror) as exception:
            msg = f"Error fetching {endpoint} - {exception}"
            raise BrandweerroosterApiClientCommunicationError(msg) from exception
        except BrandweerroosterApiClientError:
            raise
        except Exception as exception:
            msg = f"Unexpected error calling {endpoint} - {exception}"
            raise BrandweerroosterApiClientError(msg) from exception
