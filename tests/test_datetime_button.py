# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for availability datetime and button platforms."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.components.datetime import ATTR_DATETIME, SERVICE_SET_VALUE
from homeassistant.components.datetime import DOMAIN as DATETIME_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import State
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache,
)

from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant


def _create_mock_entry() -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="0123 — Kazerne Centrum",
        unique_id="42_10",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "0123 — Kazerne Centrum",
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
        return_value={"start_time": "2026-06-20T08:00:00+02:00"}
    )
    return client


def _get_entities_by_unique_key(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    domain: str,
) -> dict[str, str]:
    """Map entity key suffix to entity_id for a given platform domain."""
    prefix = f"{entry.entry_id}_"
    return {
        item.unique_id.removeprefix(prefix): item.entity_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if item.domain == domain
    }


async def test_datetime_and_button_range_workflow(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Setting from/to datetimes and pressing buttons updates availability range."""
    freezer.move_to("2026-06-15T10:00:25+00:00")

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

        dt_entities = _get_entities_by_unique_key(hass, entry, DATETIME_DOMAIN)
        btn_entities = _get_entities_by_unique_key(hass, entry, BUTTON_DOMAIN)
        assert set(dt_entities) == {"availability_from", "availability_to"}
        assert set(btn_entities) == {
            "mark_available",
            "mark_unavailable",
            "clear_availability_exception",
            "confirm_incident_response",
            "decline_incident_response",
        }

        from_id = dt_entities["availability_from"]
        to_id = dt_entities["availability_to"]

        assert hass.states.get(from_id).state == "2026-06-15T10:00:00+00:00"
        assert hass.states.get(to_id).state == "2026-06-15T11:00:00+00:00"

        custom_from = datetime(2026, 6, 20, 8, 0, 0, tzinfo=UTC)
        custom_to = datetime(2026, 6, 22, 18, 0, 0, tzinfo=UTC)

        await hass.services.async_call(
            DATETIME_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: from_id, ATTR_DATETIME: custom_from},
            blocking=True,
        )
        await hass.services.async_call(
            DATETIME_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: to_id, ATTR_DATETIME: custom_to},
            blocking=True,
        )
        await hass.async_block_till_done()

        assert hass.states.get(from_id).state == "2026-06-20T08:00:00+00:00"
        assert hass.states.get(to_id).state == "2026-06-22T18:00:00+00:00"

        for button_key, expected_available in (
            ("mark_unavailable", False),
            ("mark_available", True),
            ("clear_availability_exception", None),
        ):
            await hass.services.async_call(
                BUTTON_DOMAIN,
                SERVICE_PRESS,
                {ATTR_ENTITY_ID: btn_entities[button_key]},
                blocking=True,
            )
            await hass.async_block_till_done()
            kwargs = client.async_create_schedule_exception.call_args.kwargs
            assert kwargs["membership_id"] == 1001
            assert kwargs["available"] is expected_available
            assert kwargs["start_time"] == dt_util.as_local(custom_from)
            assert kwargs["end_time"] == dt_util.as_local(custom_to)

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_button_validation_for_invalid_or_missing_range(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Pressing buttons rejects missing or inverted from/to ranges."""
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

        dt_entities = _get_entities_by_unique_key(hass, entry, DATETIME_DOMAIN)
        btn_entities = _get_entities_by_unique_key(hass, entry, BUTTON_DOMAIN)

        # Invert range (to <= from)
        await hass.services.async_call(
            DATETIME_DOMAIN,
            SERVICE_SET_VALUE,
            {
                ATTR_ENTITY_ID: dt_entities["availability_from"],
                ATTR_DATETIME: datetime(2026, 6, 20, 18, 0, 0, tzinfo=UTC),
            },
            blocking=True,
        )
        await hass.services.async_call(
            DATETIME_DOMAIN,
            SERVICE_SET_VALUE,
            {
                ATTR_ENTITY_ID: dt_entities["availability_to"],
                ATTR_DATETIME: datetime(2026, 6, 20, 12, 0, 0, tzinfo=UTC),
            },
            blocking=True,
        )

        with pytest.raises(ServiceValidationError) as err_range:
            await hass.services.async_call(
                BUTTON_DOMAIN,
                SERVICE_PRESS,
                {ATTR_ENTITY_ID: btn_entities["mark_unavailable"]},
                blocking=True,
            )
        assert err_range.value.translation_domain == DOMAIN
        assert err_range.value.translation_key == "end_time_before_start_time"

        # Missing range on coordinator
        entry.runtime_data.coordinator.availability_to = None
        with pytest.raises(ServiceValidationError) as err_missing:
            await hass.services.async_call(
                BUTTON_DOMAIN,
                SERVICE_PRESS,
                {ATTR_ENTITY_ID: btn_entities["mark_available"]},
                blocking=True,
            )
        assert err_missing.value.translation_domain == DOMAIN
        assert err_missing.value.translation_key == "missing_availability_range"

        client.async_create_schedule_exception.assert_not_awaited()

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_datetime_restores_previous_state(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Saved availability_from and availability_to values restore across restarts."""
    freezer.move_to("2026-06-15T10:00:00+00:00")

    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    entity_reg = er.async_get(hass)
    from_reg = entity_reg.async_get_or_create(
        DATETIME_DOMAIN,
        DOMAIN,
        f"{entry.entry_id}_availability_from",
        config_entry=entry,
    )
    to_reg = entity_reg.async_get_or_create(
        DATETIME_DOMAIN,
        DOMAIN,
        f"{entry.entry_id}_availability_to",
        config_entry=entry,
    )
    mock_restore_cache(
        hass,
        [
            State(from_reg.entity_id, "2026-07-01T07:00:00+00:00"),
            State(to_reg.entity_id, "2026-07-05T19:00:00+00:00"),
        ],
    )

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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        assert hass.states.get(from_reg.entity_id).state == "2026-07-01T07:00:00+00:00"
        assert hass.states.get(to_reg.entity_id).state == "2026-07-05T19:00:00+00:00"

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
