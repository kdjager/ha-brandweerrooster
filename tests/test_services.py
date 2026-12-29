# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for availability schedule exceptions and services."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol
import yaml
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientValidationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    ATTR_AVAILABLE,
    ATTR_CHANNEL,
    ATTR_COMMENTS,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DURATION,
    ATTR_END_TIME,
    ATTR_IGNORE_SCHEDULE_WARNINGS,
    ATTR_START_TIME,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    SERVICE_SET_AVAILABILITY,
)
from custom_components.brandweerrooster.coordinator import (
    resolve_default_availability_end_time,
)
from custom_components.brandweerrooster.data import BrandweerroosterAvailability

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "brandweerrooster"
)


def _create_mock_entry(
    *,
    group_id: int = 10,
    membership_id: int = 1001,
    station_name: str = "0123 — Kazerne Centrum",
) -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=station_name,
        unique_id=f"42_{group_id}",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: membership_id,
            CONF_GROUP_ID: group_id,
            CONF_STATION_NAME: station_name,
        },
    )


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client instance with happy-path responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_create_schedule_exception = AsyncMock(
        return_value={"start_time": "2026-06-15T12:00:00+02:00"}
    )
    return client


# ---------------------------------------------------------------------------
# Pure helper & API client tests
# ---------------------------------------------------------------------------


def test_resolve_default_availability_end_time() -> None:
    """Default end time uses future next_change or falls back to local midnight."""
    now = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)

    future_avail = BrandweerroosterAvailability(
        state="available",
        next_change="2026-06-15T18:00:00+02:00",
    )
    resolved = resolve_default_availability_end_time(future_avail, now)
    assert resolved == dt_util.as_local(datetime(2026, 6, 15, 16, 0, 0, tzinfo=UTC))

    past_avail = BrandweerroosterAvailability(
        state="unavailable",
        next_change="2026-06-15T09:00:00+00:00",
    )
    fallback = resolve_default_availability_end_time(past_avail, now)
    expected_midnight = (dt_util.as_local(now) + timedelta(days=1)).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    assert fallback == expected_midnight
    assert resolve_default_availability_end_time(None, now) == expected_midnight


async def test_api_client_create_schedule_exception_and_422_error() -> None:
    """POST schedule_exceptions sends expected payload and maps 422 errors."""
    ok_response = MagicMock()
    ok_response.status = HTTPStatus.CREATED
    ok_response.json = AsyncMock(return_value={"available": False})

    err_response = MagicMock()
    err_response.status = HTTPStatus.UNPROCESSABLE_ENTITY
    err_response.json = AsyncMock(
        return_value={
            "error_code": 422,
            "message": "Understaffing warning",
            "schedule_warnings": {"crew": ["Too few drivers"]},
        }
    )

    session = MagicMock()
    session.request = AsyncMock(side_effect=[ok_response, err_response])

    client = BrandweerroosterApiClient(
        username="firefighter@brandweer.nl",
        password="secret",
        session=session,
        tokens=BrandweerroosterTokens(
            access_token="tok",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
    )

    start = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
    end = datetime(2026, 6, 15, 16, 0, 0, tzinfo=UTC)

    res = await client.async_create_schedule_exception(
        membership_id=1001,
        start_time=start,
        end_time=end,
        available=None,
        comments="Cleared",
        availability_code_id=7,
        ignore_schedule_warnings=False,
        channel="geofencing",
    )
    assert res == {"available": False}
    call_kwargs = session.request.call_args_list[0].kwargs
    assert call_kwargs["method"] == "POST"
    assert call_kwargs["url"].endswith("/memberships/1001/schedule_exceptions")
    assert call_kwargs["json"] == {
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "available": None,
        "ignore_schedule_warnings": False,
        "channel": "geofencing",
        "comments": "Cleared",
        "availability_code_id": 7,
    }

    with pytest.raises(BrandweerroosterApiClientValidationError) as exc_info:
        await client.async_create_schedule_exception(
            membership_id=1001,
            start_time=start,
            end_time=end,
            available=False,
            ignore_schedule_warnings=False,
        )
    assert exc_info.value.schedule_warnings == {"crew": ["Too few drivers"]}


# ---------------------------------------------------------------------------
# Service action (brandweerrooster.set_availability) & no-switch tests
# ---------------------------------------------------------------------------


async def test_set_availability_service_api_errors_and_no_switch(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No switch is registered and service maps 422/auth errors cleanly."""
    freezer.move_to("2026-06-15T10:00:00+00:00")

    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        switch_entries = [
            item
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
            if item.domain == SWITCH_DOMAIN
        ]
        assert switch_entries == []

        # HTTP 422 validation error raises HomeAssistantError
        client.async_create_schedule_exception.side_effect = (
            BrandweerroosterApiClientValidationError(
                "Warning",
                schedule_warnings={"crew": ["Understaffed"]},
            )
        )
        with pytest.raises(HomeAssistantError) as err_val:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_AVAILABILITY,
                {ATTR_AVAILABLE: "unavailable", ATTR_IGNORE_SCHEDULE_WARNINGS: False},
                blocking=True,
            )
        assert err_val.value.translation_domain == DOMAIN
        assert err_val.value.translation_key == "api_validation_error_with_details"
        assert "Understaffed" in err_val.value.translation_placeholders["details"]

        # Auth error triggers reauth and raises HomeAssistantError
        client.async_create_schedule_exception.side_effect = (
            BrandweerroosterApiClientAuthenticationError("revoked")
        )
        with (
            patch.object(entry, "async_start_reauth") as mock_reauth,
            pytest.raises(HomeAssistantError),
        ):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_AVAILABILITY,
                {ATTR_AVAILABLE: "available"},
                blocking=True,
            )
        mock_reauth.assert_called_once_with(hass)

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_set_availability_service_modes_and_validation(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Service supports duration, clear, explicit times, and validates inputs."""
    freezer.move_to("2026-06-15T10:00:00+00:00")

    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        # Unavailable for 2 hours with comment and custom channel
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_AVAILABILITY,
            {
                ATTR_AVAILABLE: "unavailable",
                ATTR_DURATION: {"hours": 2, "minutes": 0},
                ATTR_COMMENTS: "Out of area",
                ATTR_IGNORE_SCHEDULE_WARNINGS: False,
                ATTR_CHANNEL: "geofencing",
            },
            blocking=True,
        )
        kwargs = client.async_create_schedule_exception.call_args.kwargs
        assert kwargs["available"] is False
        assert kwargs["end_time"] - kwargs["start_time"] == timedelta(hours=2)
        assert kwargs["comments"] == "Out of area"
        assert kwargs["ignore_schedule_warnings"] is False
        assert kwargs["channel"] == "geofencing"

        # Clear exception with explicit start/end
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_AVAILABILITY,
            {
                ATTR_AVAILABLE: "clear",
                ATTR_START_TIME: "2026-06-15T13:00:00+02:00",
                ATTR_END_TIME: "2026-06-15T17:00:00+02:00",
            },
            blocking=True,
        )
        assert client.async_create_schedule_exception.call_args.kwargs["available"] is (
            None
        )

        # Both end_time and duration -> ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_AVAILABILITY,
                {
                    ATTR_AVAILABLE: "available",
                    ATTR_END_TIME: "2026-06-15T17:00:00+02:00",
                    ATTR_DURATION: {"hours": 1},
                },
                blocking=True,
            )

        # end_time <= start_time -> ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_AVAILABILITY,
                {
                    ATTR_AVAILABLE: "available",
                    ATTR_START_TIME: "2026-06-15T17:00:00+02:00",
                    ATTR_END_TIME: "2026-06-15T16:00:00+02:00",
                },
                blocking=True,
            )

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_set_availability_service_multi_station_targeting(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Multiple configured stations require config_entry_id."""
    freezer.move_to("2026-06-15T10:00:00+00:00")

    entry_a = _create_mock_entry(group_id=10, membership_id=1001)
    entry_b = _create_mock_entry(
        group_id=20,
        membership_id=1002,
        station_name="0456 — Kazerne Noord",
    )
    entry_a.add_to_hass(hass)
    entry_b.add_to_hass(hass)

    with (
        patch(
            "custom_components.brandweerrooster.BrandweerroosterApiClient",
            autospec=True,
        ) as mock_client_cls,
        patch(
            "custom_components.brandweerrooster.BrandweerroosterIncidentWebsocket",
            autospec=True,
        ) as mock_ws_cls,
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        with pytest.raises(ServiceValidationError) as err_multi:
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_AVAILABILITY,
                {ATTR_AVAILABLE: "unavailable"},
                blocking=True,
            )
        assert err_multi.value.translation_domain == DOMAIN
        assert err_multi.value.translation_key == "multiple_entries_specify_id"

        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_AVAILABILITY,
            {
                ATTR_CONFIG_ENTRY_ID: entry_b.entry_id,
                ATTR_AVAILABLE: "unavailable",
            },
            blocking=True,
        )
        assert (
            client.async_create_schedule_exception.call_args.kwargs["membership_id"]
            == 1002
        )

        assert await hass.config_entries.async_unload(entry_a.entry_id)
        assert await hass.config_entries.async_unload(entry_b.entry_id)
        await hass.async_block_till_done()


def test_services_yaml_matches_strings_json() -> None:
    """services.yaml fields match strings.json service definitions."""
    services_yaml: dict[str, Any] = yaml.safe_load(
        (INTEGRATION_DIR / "services.yaml").read_text(encoding="utf-8")
    )
    strings: dict[str, Any] = json.loads(
        (INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8")
    )

    assert set(services_yaml.keys()) == set(strings["services"].keys())
    for service_name, service_spec in services_yaml.items():
        yaml_fields = set(service_spec["fields"].keys())
        strings_fields = set(strings["services"][service_name]["fields"].keys())
        assert yaml_fields == strings_fields


def test_service_parser_edge_cases() -> None:
    """Service input parsers handle bool/None/date/ISO strings and reject invalid."""
    from custom_components.brandweerrooster.services import (  # noqa: PLC0415
        _parse_available,
        _parse_response_status,
        _parse_stats_datetime,
    )

    assert _parse_available(True) is True  # noqa: FBT003
    assert _parse_available(False) is False  # noqa: FBT003
    assert _parse_available(None) is None
    assert _parse_available(" clear ") is None
    with pytest.raises(vol.Invalid):
        _parse_available(123)

    assert _parse_response_status("confirm") == "acknowledged"
    assert _parse_response_status("decline") == "rejected"
    with pytest.raises(vol.Invalid):
        _parse_response_status("maybe")

    naive_dt = datetime(2026, 6, 15, 10, 30)  # noqa: DTZ001
    assert _parse_stats_datetime(naive_dt).tzinfo is not None
    aware_dt = datetime(2026, 6, 15, 10, 30, tzinfo=UTC)
    assert _parse_stats_datetime(aware_dt) == aware_dt

    parsed_date_end = _parse_stats_datetime(date(2026, 6, 15), end_of_day=True)
    assert (parsed_date_end.hour, parsed_date_end.minute) == (23, 59)

    parsed_iso_naive = _parse_stats_datetime("2026-06-15T08:15:00")
    assert parsed_iso_naive.tzinfo is not None
    assert _parse_stats_datetime("2026-06-15T08:15:00+00:00").utcoffset() == timedelta()

    with pytest.raises(vol.Invalid):
        _parse_stats_datetime("2026-99-99")
    with pytest.raises(vol.Invalid):
        _parse_stats_datetime("not-a-date")
    with pytest.raises(vol.Invalid):
        _parse_stats_datetime(42)


def test_resolve_target_entry_and_owns_incident_edge_cases(
    hass: HomeAssistant,
) -> None:
    """_resolve_target_entry rejects missing/wrong-domain/unloaded/empty entries."""
    from custom_components.brandweerrooster.services import (  # noqa: PLC0415
        _entry_owns_incident,
        _resolve_target_entry,
    )

    with pytest.raises(ServiceValidationError) as err_none:
        _resolve_target_entry(hass, None)
    assert err_none.value.translation_domain == DOMAIN
    assert err_none.value.translation_key == "no_loaded_entries"

    with pytest.raises(ServiceValidationError) as err_missing:
        _resolve_target_entry(hass, "missing-id")
    assert err_missing.value.translation_key == "config_entry_not_found"
    assert err_missing.value.translation_placeholders == {"entry_id": "missing-id"}

    other_entry = MockConfigEntry(domain="other_domain", data={})
    other_entry.add_to_hass(hass)
    with pytest.raises(ServiceValidationError) as err_other:
        _resolve_target_entry(hass, other_entry.entry_id)
    assert err_other.value.translation_key == "config_entry_not_found"

    unloaded = _create_mock_entry()
    unloaded.add_to_hass(hass)
    with pytest.raises(ServiceValidationError) as err_unloaded:
        _resolve_target_entry(hass, unloaded.entry_id)
    assert err_unloaded.value.translation_key == "config_entry_not_loaded"
    assert err_unloaded.value.translation_placeholders == {
        "station_name": unloaded.title
    }

    fake_entry = MagicMock()
    fake_entry.runtime_data.coordinator.data = None
    assert _entry_owns_incident(fake_entry, 9001) is False
