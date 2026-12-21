# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for dynamic SVG map marker badges."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import web
from homeassistant.components.http import KEY_HASS
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
)
from custom_components.brandweerrooster.markers import (
    MARKER_KIND_ALERT,
    MARKER_KIND_INCIDENT,
    MARKER_KIND_STATION,
    BrandweerroosterMarkerView,
    async_register_markers,
    build_marker_url,
    format_marker_station_label,
    render_marker_svg,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_NEW_WS_INCIDENT,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.core import HomeAssistant


def _create_mock_entry(station_name: str = "Weesp") -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=station_name,
        unique_id="42_10",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: station_name,
        },
    )


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client with coordinates on station and incident."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_group = AsyncMock(
        return_value={
            **SAMPLE_GROUPS[0],
            "coordinates": {"latitude": 52.3026675, "longitude": 5.0448121},
        }
    )
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(return_value=SAMPLE_INCIDENTS)
    client.async_get_tasks = AsyncMock(return_value=[])
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    return client


def test_format_marker_station_label() -> None:
    """Labels strip legacy prefixes, shorten long prefixes, and truncate cleanly."""
    assert format_marker_station_label("Weesp") == "Weesp"
    assert format_marker_station_label("45 - WSP — Weesp") == "Weesp"
    assert format_marker_station_label("Kazerne Centrum") == "Centrum"
    assert format_marker_station_label("Post Amsterdam") == "Amsterdam"
    assert format_marker_station_label("ZeerLangeKazerneNaam") == "ZeerLange…"
    assert format_marker_station_label("") == "Post"
    assert format_marker_station_label(None) == "Post"


def test_render_marker_svg_valid_distinct_and_escaped() -> None:
    """Rendered SVGs parse as valid XML, differentiate kinds, and escape labels."""
    station_svg = render_marker_svg(MARKER_KIND_STATION, "Weesp")
    incident_svg = render_marker_svg(MARKER_KIND_INCIDENT, "Weesp")
    alert_svg = render_marker_svg(MARKER_KIND_ALERT, "Weesp")

    for svg in (station_svg, incident_svg, alert_svg):
        root = ET.fromstring(svg)  # noqa: S314
        assert root.tag.endswith("svg")
        assert "Weesp" in svg

    assert "#e53935" in station_svg
    assert "#d32f2f" in incident_svg
    assert "#ff3d00" in alert_svg
    assert station_svg != incident_svg
    assert incident_svg != alert_svg

    escaped_svg = render_marker_svg(MARKER_KIND_STATION, "A&B<C>")
    ET.fromstring(escaped_svg)  # noqa: S314
    assert "A&amp;B&lt;C&gt;" in escaped_svg
    assert "A&B<C>" not in escaped_svg


async def test_marker_view_registration_and_responses(
    hass: HomeAssistant,
) -> None:
    """Marker registration no-ops without http, registers once, and validates inputs."""
    hass.http = None  # type: ignore[assignment]
    await async_register_markers(hass)
    assert hass.data[DOMAIN].get("marker_view_registered") is not True

    mock_http = MagicMock()
    hass.http = mock_http
    await async_register_markers(hass)
    await async_register_markers(hass)
    mock_http.register_view.assert_called_once()
    assert isinstance(
        mock_http.register_view.call_args.args[0], BrandweerroosterMarkerView
    )

    entry = _create_mock_entry("Weesp")
    entry.add_to_hass(hass)
    other_entry = MockConfigEntry(domain="other", title="Other", unique_id="other_1")
    other_entry.add_to_hass(hass)

    request = MagicMock(spec=web.Request)
    request.app = {KEY_HASS: hass}
    view = BrandweerroosterMarkerView()

    for kind in (MARKER_KIND_STATION, MARKER_KIND_INCIDENT, MARKER_KIND_ALERT):
        resp = await view.get(request, kind, entry.entry_id)
        assert resp.status == HTTPStatus.OK
        assert resp.content_type == "image/svg+xml"
        assert resp.headers["Cache-Control"] == "public, max-age=300"
        assert resp.text is not None
        assert "Weesp" in resp.text
        ET.fromstring(resp.text)  # noqa: S314

    bad_kind = await view.get(request, "unknown", entry.entry_id)
    assert bad_kind.status == HTTPStatus.NOT_FOUND

    missing_entry = await view.get(request, MARKER_KIND_STATION, "nonexistent")
    assert missing_entry.status == HTTPStatus.NOT_FOUND

    wrong_domain = await view.get(request, MARKER_KIND_STATION, other_entry.entry_id)
    assert wrong_domain.status == HTTPStatus.NOT_FOUND


async def test_entities_expose_marker_entity_pictures(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Station, incident, and active alert entities expose dynamic marker URLs."""
    freezer.move_to("2026-06-15T10:00:00+00:00")
    entry = _create_mock_entry("Weesp")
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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        by_key = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
        }

        station_state = hass.states.get(by_key["station_location"])
        incident_state = hass.states.get(by_key["latest_incident"])
        alert_state = hass.states.get(by_key["active_alert"])
        avail_state = hass.states.get(by_key["availability"])

        assert station_state is not None
        assert station_state.attributes["entity_picture"] == build_marker_url(
            MARKER_KIND_STATION, entry.entry_id, "Kazerne Centrum"
        )
        assert incident_state is not None
        assert incident_state.attributes["entity_picture"] == build_marker_url(
            MARKER_KIND_INCIDENT, entry.entry_id, "Kazerne Centrum"
        )
        assert alert_state is not None
        assert alert_state.attributes.get("entity_picture") is None
        assert avail_state is not None
        assert avail_state.attributes.get("entity_picture") is None

        # Fire an active alert with coordinates -> active_alert gets alert badge
        await entry.runtime_data.coordinator.async_handle_ws_incident(
            {
                **SAMPLE_NEW_WS_INCIDENT,
                "can_respond_until": "2026-06-15T10:15:00+00:00",
            }
        )
        await hass.async_block_till_done()

        active_alert_state = hass.states.get(by_key["active_alert"])
        assert active_alert_state is not None
        assert active_alert_state.state == "on"
        assert active_alert_state.attributes["entity_picture"] == build_marker_url(
            MARKER_KIND_ALERT, entry.entry_id, "Kazerne Centrum"
        )


def test_marker_label_fallback_and_long_font_size() -> None:
    """Marker helpers fall back to entry title and shrink font for long labels."""
    from custom_components.brandweerrooster.markers import (  # noqa: PLC0415
        _label_font_size,
        resolve_entry_station_name,
    )

    entry = MockConfigEntry(domain=DOMAIN, title="Kazerne Oost", data={})
    assert resolve_entry_station_name(entry) == "Kazerne Oost"
    assert _label_font_size("LONGSTATION") == 13
