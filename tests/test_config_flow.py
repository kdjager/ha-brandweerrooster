# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster config flow."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientError,
)
from custom_components.brandweerrooster.config_flow import (
    _build_station_options,
    _format_station_label,
    _is_active_membership,
    _parse_iso_datetime,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DEFAULT_HOST,
    DOMAIN,
    HOST_FIRESERVICEROTA,
)

from .conftest import MULTI_STATION_USER, SAMPLE_GROUPS, SINGLE_STATION_USER

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "brandweerrooster"
)


def _create_mock_entry(
    *,
    user_id: int = 42,
    membership_id: int = 1001,
    group_id: int = 10,
    station_name: str = "Kazerne Centrum",
) -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=station_name,
        unique_id=f"{user_id}_{group_id}",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "old-secret",
            CONF_USER_ID: user_id,
            CONF_MEMBERSHIP_ID: membership_id,
            CONF_GROUP_ID: group_id,
            CONF_STATION_NAME: station_name,
        },
    )


# ---------------------------------------------------------------------------
# Pure helper tests
# ---------------------------------------------------------------------------


def test_parse_iso_datetime_handles_naive_and_aware() -> None:
    """Naive and timezone-aware ISO strings both parse to UTC-aware datetimes."""
    aware = _parse_iso_datetime("2026-05-01T12:00:00+02:00")
    assert aware == datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC)

    naive_dt = _parse_iso_datetime("2026-05-01T12:00:00")
    assert naive_dt == datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)

    naive_date = _parse_iso_datetime("2026-05-01")
    assert naive_date == datetime(2026, 5, 1, 0, 0, 0, tzinfo=UTC)

    assert _parse_iso_datetime("") is None
    assert _parse_iso_datetime("not-a-date") is None
    assert _parse_iso_datetime(None) is None


def test_is_active_membership_edge_cases() -> None:
    """Membership filtering handles status, past/future bounds, and naive dates."""
    now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
    past = (now - timedelta(days=5)).isoformat()
    future = (now + timedelta(days=5)).isoformat()

    assert _is_active_membership({"status": "active"}, now) is True
    assert _is_active_membership({"status": "ACTIVE"}, now) is True
    assert _is_active_membership({"status": "inactive"}, now) is False
    assert _is_active_membership({"status": "active", "active_from": past}, now) is True
    assert (
        _is_active_membership({"status": "active", "active_from": future}, now) is False
    )
    # Naive date strings must not raise TypeError
    assert (
        _is_active_membership({"status": "active", "active_from": "2026-06-01"}, now)
        is True
    )
    assert (
        _is_active_membership({"status": "active", "active_from": "2026-07-01"}, now)
        is False
    )
    # Expired vs future active_until
    assert (
        _is_active_membership({"status": "active", "active_until": past}, now) is False
    )
    assert (
        _is_active_membership({"status": "active", "active_until": future}, now) is True
    )
    assert (
        _is_active_membership({"status": "active", "active_until": "invalid"}, now)
        is False
    )


def test_format_station_label() -> None:
    """Station label uses only the station name, ignoring short_code."""
    assert _format_station_label(None, 7) == "Station 7"
    assert (
        _format_station_label({"name": "Kazerne Centrum", "short_code": "0123"}, 10)
        == "Kazerne Centrum"
    )
    assert (
        _format_station_label({"name": "  Kazerne Zuid  ", "short_code": "0999"}, 11)
        == "Kazerne Zuid"
    )
    assert (
        _format_station_label({"name": "   ", "short_code": "0123"}, 12) == "Station 12"
    )


def test_build_station_options_prefers_direct_station_over_team() -> None:
    """Direct station membership takes precedence over a team under the same station."""
    memberships = [
        {"id": 2001, "group_id": 21, "status": "active"},  # Team under station 20
        {"id": 2002, "group_id": 20, "status": "active"},  # Direct station 20
        {"id": 2003, "group_id": 10, "status": "inactive"},
        {"id": "bad", "group_id": 10, "status": "active"},
    ]
    options = _build_station_options(memberships, SAMPLE_GROUPS)
    assert list(options.keys()) == ["20"]
    assert options["20"] == {
        "membership_id": 2002,
        "group_id": 20,
        "label": "Kazerne Noord",
    }


# ---------------------------------------------------------------------------
# User setup flow tests
# ---------------------------------------------------------------------------


async def test_user_flow_single_station_creates_entry(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
) -> None:
    """Single active station skips selection step and creates entry directly."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "  firefighter@brandweer.nl  ",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kazerne Centrum"
    assert result["data"] == {
        CONF_HOST: DEFAULT_HOST,
        CONF_USERNAME: "firefighter@brandweer.nl",
        CONF_PASSWORD: "secret-password",
        CONF_USER_ID: 42,
        CONF_MEMBERSHIP_ID: 1001,
        CONF_GROUP_ID: 10,
        CONF_STATION_NAME: "Kazerne Centrum",
    }
    assert result["result"].unique_id == "42_10"
    assert mock_api_client.async_get_current_user.await_count == 1
    assert mock_api_client.async_get_groups.await_count == 1
    assert mock_setup_entry.await_count == 1


async def test_user_flow_multiple_stations_shows_picker(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
) -> None:
    """Multiple active stations show select_membership and create the chosen entry."""
    mock_api_client.async_get_current_user.return_value = MULTI_STATION_USER

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "select_membership"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_GROUP_ID: "20"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kazerne Noord"
    assert result["data"] == {
        CONF_HOST: DEFAULT_HOST,
        CONF_USERNAME: "firefighter@brandweer.nl",
        CONF_PASSWORD: "secret-password",
        CONF_USER_ID: 42,
        CONF_MEMBERSHIP_ID: 1002,
        CONF_GROUP_ID: 20,
        CONF_STATION_NAME: "Kazerne Noord",
    }
    assert result["result"].unique_id == "42_20"
    assert mock_setup_entry.await_count == 1


@pytest.mark.parametrize(
    ("side_effect", "expected_error"),
    [
        (BrandweerroosterApiClientAuthenticationError("bad creds"), "invalid_auth"),
        (BrandweerroosterApiClientCommunicationError("timeout"), "cannot_connect"),
        (BrandweerroosterApiClientError("boom"), "unknown"),
    ],
)
async def test_user_flow_api_errors_and_recovery(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
    side_effect: Exception,
    expected_error: str,
) -> None:
    """API errors display the appropriate error key and allow recovery."""
    mock_api_client.async_get_current_user.side_effect = side_effect

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "wrong-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": expected_error}

    # Recover on retry
    mock_api_client.async_get_current_user.side_effect = None
    mock_api_client.async_get_current_user.return_value = SINGLE_STATION_USER

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_setup_entry.await_count == 1


async def test_user_flow_no_memberships(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Account with no active memberships returns no_memberships error."""
    mock_api_client.async_get_current_user.return_value = {
        "id": 42,
        "memberships": [{"id": 1001, "group_id": 10, "status": "inactive"}],
    }

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_memberships"}


async def test_user_flow_missing_user_id(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Malformed user profile without an id returns unknown error."""
    mock_api_client.async_get_current_user.return_value = {"memberships": []}

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "unknown"}


async def test_user_flow_aborts_if_already_configured(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,  # noqa: ARG001
) -> None:
    """Configuring an already-configured station aborts with already_configured."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# ---------------------------------------------------------------------------
# Re-authentication flow tests
# ---------------------------------------------------------------------------


async def test_reauth_flow_success(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,  # noqa: ARG001
    mock_setup_entry: AsyncMock,
) -> None:
    """Re-authentication updates credentials, reloads entry, and aborts cleanly."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"] is not None
    assert result["description_placeholders"]["station_name"] == "Kazerne Centrum"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "new-email@brandweer.nl",
            CONF_PASSWORD: "new-secret-password",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_USERNAME] == "new-email@brandweer.nl"
    assert entry.data[CONF_PASSWORD] == "new-secret-password"
    await hass.async_block_till_done()
    assert mock_setup_entry.await_count == 1


async def test_reauth_flow_wrong_account_aborts(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Signing in with a different user account during reauth aborts."""
    entry = _create_mock_entry(user_id=42, group_id=10)
    entry.add_to_hass(hass)

    mock_api_client.async_get_current_user.return_value = {
        **SINGLE_STATION_USER,
        "id": 99,
    }

    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "other@brandweer.nl",
            CONF_PASSWORD: "other-password",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_account"


async def test_reauth_flow_error_and_recovery(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
) -> None:
    """Reauth shows invalid_auth on failure and succeeds on retry."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    mock_api_client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientAuthenticationError("bad creds")
    )

    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "wrong",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": "invalid_auth"}

    mock_api_client.async_get_current_user.side_effect = None
    mock_api_client.async_get_current_user.return_value = SINGLE_STATION_USER

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "fixed-password",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "fixed-password"
    await hass.async_block_till_done()
    assert mock_setup_entry.await_count == 1


async def test_reauth_flow_station_no_longer_active(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Reauth returns no_memberships if the configured station is no longer active."""
    entry = _create_mock_entry(user_id=42, group_id=10)
    entry.add_to_hass(hass)

    mock_api_client.async_get_current_user.return_value = {
        "id": 42,
        "memberships": [
            {"id": 1002, "group_id": 21, "status": "active"},
        ],
    }

    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": "no_memberships"}


# ---------------------------------------------------------------------------
# Reconfigure flow tests
# ---------------------------------------------------------------------------


async def test_reconfigure_flow_single_station(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,  # noqa: ARG001
    mock_setup_entry: AsyncMock,
) -> None:
    """Reconfigure with a single station updates entry directly."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "updated@brandweer.nl",
            CONF_PASSWORD: "new-password",
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_USERNAME] == "updated@brandweer.nl"
    assert entry.data[CONF_PASSWORD] == "new-password"
    assert entry.unique_id == "42_10"
    await hass.async_block_till_done()
    assert mock_setup_entry.await_count == 1


async def test_reconfigure_flow_switch_station(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
) -> None:
    """Reconfigure with multiple stations allows switching to a different station."""
    mock_api_client.async_get_current_user.return_value = MULTI_STATION_USER
    entry = _create_mock_entry(group_id=10, membership_id=1001)
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "new-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure_membership"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_GROUP_ID: "20"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Kazerne Noord"
    assert entry.unique_id == "42_20"
    assert entry.data[CONF_GROUP_ID] == 20
    assert entry.data[CONF_MEMBERSHIP_ID] == 1002
    assert entry.data[CONF_PASSWORD] == "new-password"
    await hass.async_block_till_done()
    assert mock_setup_entry.await_count == 1


async def test_reconfigure_flow_aborts_when_target_station_already_configured(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Switching to a station already owned by another entry aborts."""
    mock_api_client.async_get_current_user.return_value = MULTI_STATION_USER
    entry_a = _create_mock_entry(group_id=10, membership_id=1001)
    entry_b = _create_mock_entry(
        group_id=20,
        membership_id=1002,
        station_name="Kazerne Noord",
    )
    entry_a.add_to_hass(hass)
    entry_b.add_to_hass(hass)

    result = await entry_a.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "new-password",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure_membership"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_GROUP_ID: "20"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure_flow_auth_error(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
) -> None:
    """Reconfigure shows invalid_auth on authentication error."""
    mock_api_client.async_get_current_user.side_effect = (
        BrandweerroosterApiClientAuthenticationError("bad creds")
    )
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "wrong",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    assert result["errors"] == {"base": "invalid_auth"}


# ---------------------------------------------------------------------------
# API OAuth2 400 handling & translation consistency tests
# ---------------------------------------------------------------------------


async def test_oauth_token_bad_request_raises_auth_error() -> None:
    """HTTP 400 (RFC 6749 invalid_grant) from OAuth token endpoint raises auth error."""
    mock_response = MagicMock()
    mock_response.status = HTTPStatus.BAD_REQUEST

    mock_session = MagicMock()
    mock_session.post = AsyncMock(return_value=mock_response)

    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="wrong",
        session=mock_session,
    )
    with pytest.raises(BrandweerroosterApiClientAuthenticationError):
        await client.async_authenticate()


def _extract_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    """Recursively collect dot-separated keys from a translation dictionary."""
    keys: set[str] = set()
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= _extract_keys(value, full_key)
        else:
            keys.add(full_key)
    return keys


def test_strings_and_translations_match() -> None:
    """strings.json, en.json, and nl.json are valid JSON with matching keys."""
    strings = json.loads((INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (INTEGRATION_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    nl = json.loads(
        (INTEGRATION_DIR / "translations" / "nl.json").read_text(encoding="utf-8")
    )

    assert strings == en
    assert _extract_keys(strings) == _extract_keys(nl)


async def test_user_flow_fireservicerota_and_coexistence(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,  # noqa: ARG001
    mock_setup_entry: AsyncMock,
) -> None:
    """FireServiceRota entry uses FSR host and coexists with Brandweerrooster."""
    nl_entry = _create_mock_entry(user_id=42, group_id=10)
    nl_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_HOST: HOST_FIRESERVICEROTA,
            CONF_USERNAME: "ff@fireservicerota.co.uk",
            CONF_PASSWORD: "secret-password",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_HOST] == HOST_FIRESERVICEROTA
    assert result["result"].unique_id == f"{HOST_FIRESERVICEROTA}_42_10"
    assert mock_setup_entry.await_count >= 1
    assert any(
        call.args[1].unique_id == f"{HOST_FIRESERVICEROTA}_42_10"
        for call in mock_setup_entry.await_args_list
    )


async def test_reauth_and_reconfigure_fireservicerota_host(
    hass: HomeAssistant,
    mock_api_client: AsyncMock,
    mock_setup_entry: AsyncMock,
) -> None:
    """Reauth preserves FSR host and reconfigure can switch from NL to FSR."""
    fsr_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Station UK",
        unique_id=f"{HOST_FIRESERVICEROTA}_42_10",
        data={
            CONF_HOST: HOST_FIRESERVICEROTA,
            CONF_USERNAME: "ff@fireservicerota.co.uk",
            CONF_PASSWORD: "old",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Station UK",
        },
    )
    fsr_entry.add_to_hass(hass)

    reauth = await fsr_entry.start_reauth_flow(hass)
    reauth = await hass.config_entries.flow.async_configure(
        reauth["flow_id"],
        {
            CONF_USERNAME: "ff@fireservicerota.co.uk",
            CONF_PASSWORD: "new-password",
        },
    )
    assert reauth["type"] is FlowResultType.ABORT
    assert reauth["reason"] == "reauth_successful"
    assert fsr_entry.data[CONF_HOST] == HOST_FIRESERVICEROTA
    assert fsr_entry.data[CONF_PASSWORD] == "new-password"
    await hass.async_block_till_done()
    assert mock_setup_entry.await_count >= 1

    mock_api_client.async_get_current_user.return_value = MULTI_STATION_USER
    nl_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kazerne Centrum",
        unique_id="42_20",
        data={
            CONF_HOST: DEFAULT_HOST,
            CONF_USERNAME: "ff@brandweer.nl",
            CONF_PASSWORD: "old",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1002,
            CONF_GROUP_ID: 20,
            CONF_STATION_NAME: "Kazerne Centrum",
        },
    )
    nl_entry.add_to_hass(hass)

    reconf = await nl_entry.start_reconfigure_flow(hass)
    reconf = await hass.config_entries.flow.async_configure(
        reconf["flow_id"],
        {
            CONF_HOST: HOST_FIRESERVICEROTA,
            CONF_USERNAME: "ff@fireservicerota.co.uk",
            CONF_PASSWORD: "updated-password",
        },
    )
    assert reconf["type"] is FlowResultType.FORM
    assert reconf["step_id"] == "reconfigure_membership"
    reconf = await hass.config_entries.flow.async_configure(
        reconf["flow_id"],
        {CONF_GROUP_ID: "20"},
    )
    assert reconf["type"] is FlowResultType.ABORT
    assert reconf["reason"] == "reconfigure_successful"
    assert nl_entry.data[CONF_HOST] == HOST_FIRESERVICEROTA
    assert nl_entry.unique_id == f"{HOST_FIRESERVICEROTA}_42_20"
    await hass.async_block_till_done()


def test_config_flow_helper_edge_cases() -> None:
    """Config flow helpers safely handle malformed user, group, and option values."""
    from custom_components.brandweerrooster.config_flow import (  # noqa: PLC0415
        _build_station_options,
        _parse_user_id,
        _resolve_scan_interval_minutes,
    )

    assert _parse_user_id({"id": "not-an-int"}) is None
    assert _resolve_scan_interval_minutes(True) == 5  # noqa: FBT003
    assert _resolve_scan_interval_minutes("invalid") == 5
    assert _resolve_scan_interval_minutes(None) == 5

    stations = _build_station_options(
        [{"id": 1001, "group_id": 21, "status": "active"}],
        [
            {"id": None, "name": "No ID"},
            {"id": "bad", "name": "Bad ID"},
            {"id": 21, "name": "Team A", "type": "team", "parent_group_id": "bad"},
        ],
    )
    assert list(stations) == ["21"]
    assert stations["21"]["group_id"] == 21
