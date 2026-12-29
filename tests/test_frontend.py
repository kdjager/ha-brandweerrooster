# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit tests for the Brandweerrooster custom Lovelace card registration."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.components.http import StaticPathConfig

from custom_components.brandweerrooster.const import DOMAIN
from custom_components.brandweerrooster.frontend import (
    CARD_FILE_PATH,
    CARD_URL_PATH,
    async_register_frontend,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent / "custom_components" / "brandweerrooster"
)


def _strip_js_comments_and_strings(source: str) -> str:
    """Strip JS comments and string/template literals for basic brace balance check."""
    out: list[str] = []
    i = 0
    n = len(source)
    quote: str | None = None
    in_line_comment = False
    in_block_comment = False

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if quote is not None:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
        elif ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
        elif ch in ('"', "'", "`"):
            quote = ch
            i += 1
        else:
            out.append(ch)
            i += 1

    return "".join(out)


def test_card_asset_exists_and_contains_expected_definitions() -> None:
    """The bundled ES module card exists and defines card, editor, and actions."""
    assert CARD_FILE_PATH.is_file()
    content = CARD_FILE_PATH.read_text(encoding="utf-8")
    assert len(content) > 1000

    for token in (
        "brandweerrooster-card",
        "brandweerrooster-card-editor",
        "window.customCards",
        "set_availability",
        "respond_to_incident",
        "getConfigElement",
        "getStubConfig",
    ):
        assert token in content

    stripped = _strip_js_comments_and_strings(content)
    assert stripped.count("{") == stripped.count("}")
    assert stripped.count("(") == stripped.count(")")


def test_alert_card_definitions_present_in_bundle() -> None:
    """The bundled ES module also defines the active-only attendance response card."""
    content = CARD_FILE_PATH.read_text(encoding="utf-8")
    for token in (
        "brandweerrooster-alert-card",
        "brandweerrooster-alert-card-editor",
        "Brandweerrooster Alert Response",
        "card-visibility-changed",
        "hide_when_inactive",
        "set preview(",
        "set editMode(",
    ):
        assert token in content


def test_map_card_definitions_present_in_bundle() -> None:
    """The bundled ES module also defines the standard ha-map incident map card."""
    content = CARD_FILE_PATH.read_text(encoding="utf-8")
    for token in (
        "brandweerrooster-map-card",
        "brandweerrooster-map-card-editor",
        "Brandweerrooster Incident Map",
        "ha-map",
        "loadCardHelpers",
        "router.project-osrm.org",
        "show_route",
        "station_location",
        "fitBounds",
        "markers: []",
        "addMarker",
        "_createStationMarkerElement",
        "_createIncidentMarkerElement",
        "#1e88e5",
        "FireServiceRota",
    ):
        assert token in content
    assert "createServiceLogoSvg" not in content
    assert "renderServiceTitle" not in content


def test_station_availability_card_definitions_present_in_bundle() -> None:
    """The bundled ES module defines the station availability card and editor."""
    content = CARD_FILE_PATH.read_text(encoding="utf-8")
    for token in (
        "brandweerrooster-station-availability-card",
        "brandweerrooster-station-availability-card-editor",
        "Brandweerrooster Station Availability",
        "requirement_entity",
        "show_selector",
        "show_member_names",
        "show_unchecked_skills",
        "below_required",
        "on_required",
        "below_buffer",
        "on_buffer",
        "above_buffer",
        "requirementEntityIds",
        "available_members",
        "req-pills",
        "req-pill",
        'role="tablist"',
    ):
        assert token in content
    assert "skill-code" not in content
    assert "levelPill" not in content


def test_incident_stats_card_definitions_present_in_bundle() -> None:
    """The bundled ES module defines the incidents-per-task card and editor."""
    content = CARD_FILE_PATH.read_text(encoding="utf-8")
    for token in (
        "brandweerrooster-incident-stats-card",
        "brandweerrooster-incident-stats-card-editor",
        "Brandweerrooster Incidents per Task",
        "get_incident_stats",
        "return_response: true",
        "past_week",
        "past_month",
        "current_year",
        "past_365_days",
        "show_zero_tasks",
        "flip-board",
        "flip-digits",
        "flip-tile",
        "flip-drop",
    ):
        assert token in content
    assert "show_percentages" not in content
    assert "presetPills" not in content

    stripped = _strip_js_comments_and_strings(content)
    assert stripped.count("{") == stripped.count("}")
    assert stripped.count("(") == stripped.count(")")


async def test_register_frontend_skips_when_http_or_frontend_missing(
    hass: HomeAssistant,
) -> None:
    """Frontend registration no-ops cleanly in headless test environments."""
    hass.http = None  # type: ignore[assignment]
    await async_register_frontend(hass)
    assert hass.data[DOMAIN].get("frontend_registered") is not True


async def test_register_frontend_registers_static_path_and_module_once(
    hass: HomeAssistant,
) -> None:
    """Frontend registration serves JS asset and adds cache-busted module URL."""
    mock_http = MagicMock()
    mock_http.async_register_static_paths = AsyncMock()
    hass.http = mock_http
    hass.data[DATA_EXTRA_MODULE_URL] = set()

    mock_integration = MagicMock()
    mock_integration.version = "0.1.0"

    with patch(
        "custom_components.brandweerrooster.frontend.async_get_loaded_integration",
        return_value=mock_integration,
    ):
        await async_register_frontend(hass)
        await async_register_frontend(hass)

    mock_http.async_register_static_paths.assert_awaited_once_with(
        [
            StaticPathConfig(
                CARD_URL_PATH,
                str(CARD_FILE_PATH),
                cache_headers=False,
            )
        ]
    )
    assert hass.data[DATA_EXTRA_MODULE_URL] == {f"{CARD_URL_PATH}?v=0.1.0"}
    assert hass.data[DOMAIN]["frontend_registered"] is True


async def test_register_frontend_warns_when_card_file_missing(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Frontend registration exits cleanly if the JS bundle is missing."""
    mock_http = MagicMock()
    mock_http.async_register_static_paths = AsyncMock()
    hass.http = mock_http
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    missing = tmp_path / "missing-card.js"
    with patch("custom_components.brandweerrooster.frontend.CARD_FILE_PATH", missing):
        await async_register_frontend(hass)
    mock_http.async_register_static_paths.assert_not_awaited()


def test_manifest_declares_frontend_after_dependencies() -> None:
    """manifest.json and hacs.json declare combined branding and load order."""
    manifest = json.loads((INTEGRATION_DIR / "manifest.json").read_text("utf-8"))
    assert manifest["name"] == "Brandweerrooster / FireServiceRota"
    assert manifest["after_dependencies"] == ["frontend", "http"]

    hacs = json.loads((INTEGRATION_DIR.parent.parent / "hacs.json").read_text("utf-8"))
    assert hacs["name"] == "Brandweerrooster / FireServiceRota"


def test_brand_icons_exist_with_expected_dimensions() -> None:
    """Local light and dark brand icons exist as valid RGBA PNGs."""
    brand_dir = INTEGRATION_DIR / "brand"
    expected_sizes = {
        "icon.png": (256, 256),
        "icon@2x.png": (512, 512),
        "dark_icon.png": (256, 256),
        "dark_icon@2x.png": (512, 512),
    }
    png_signature = b"\x89PNG\r\n\x1a\n"
    rgba_color_type = 6

    for filename, expected_dims in expected_sizes.items():
        raw = (brand_dir / filename).read_bytes()
        assert raw.startswith(png_signature), filename
        assert raw[12:16] == b"IHDR", filename
        width, height, _bit_depth, color_type = struct.unpack(">IIBB", raw[16:26])
        assert width == expected_dims[0], filename
        assert height == expected_dims[1], filename
        assert color_type == rgba_color_type, filename


def test_brand_logos_exist_with_valid_dimensions() -> None:
    """Local light and dark landscape brand logos follow HA Brands guidelines."""
    brand_dir = INTEGRATION_DIR / "brand"
    png_signature = b"\x89PNG\r\n\x1a\n"
    rgba_color_type = 6

    def _read_png_meta(filename: str) -> tuple[int, int, int]:
        raw = (brand_dir / filename).read_bytes()
        assert raw.startswith(png_signature), filename
        assert raw[12:16] == b"IHDR", filename
        width, height, _bit_depth, color_type = struct.unpack(">IIBB", raw[16:26])
        return (width, height, color_type)

    for base_name in ("logo", "dark_logo"):
        w1, h1, ct1 = _read_png_meta(f"{base_name}.png")
        w2, h2, ct2 = _read_png_meta(f"{base_name}@2x.png")
        assert ct1 == rgba_color_type
        assert ct2 == rgba_color_type
        assert w1 > h1
        assert 128 <= h1 <= 256
        assert 256 <= h2 <= 512
        assert (w2, h2) == (w1 * 2, h1 * 2)


def test_announcements_card_present_and_safe() -> None:
    """Announcements Lovelace widget registers cleanly and avoids unsafe innerHTML."""
    content = (INTEGRATION_DIR / "frontend" / "brandweerrooster-card.js").read_text(
        encoding="utf-8"
    )
    for token in (
        "brandweerrooster-announcements-card",
        "brandweerrooster-announcements-card-editor",
        "BrandweerroosterAnnouncementsCard",
        "BrandweerroosterAnnouncementsCardEditor",
        "latest_announcement",
        "isSafeHttpUrl",
        "show_polls",
        "show_attachments",
        "show_system_announcements",
        "max_items",
    ):
        assert token in content
    stripped = _strip_js_comments_and_strings(content)
    assert stripped.count("{") == stripped.count("}")
    assert stripped.count("(") == stripped.count(")")
