# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Dynamic SVG map marker badges for Brandweerrooster entities."""

from __future__ import annotations

import hashlib
import html
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from aiohttp import web
from homeassistant.components.http import KEY_HASS, HomeAssistantView

from .const import CONF_STATION_NAME, DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

MARKER_KIND_STATION = "station"
MARKER_KIND_INCIDENT = "incident"
MARKER_KIND_ALERT = "alert"
VALID_MARKER_KINDS = frozenset(
    {MARKER_KIND_STATION, MARKER_KIND_INCIDENT, MARKER_KIND_ALERT}
)
MARKER_URL_PATTERN = "/api/brandweerrooster/marker/{kind}/{entry_id}.svg"
_REGISTERED_KEY = "marker_view_registered"
_MAX_LABEL_LEN = 10
_SHORT_LABEL_LEN = 5
_MEDIUM_LABEL_LEN = 7
_STRIPPABLE_PREFIXES = ("kazerne ", "post ")


def format_marker_station_label(station_name: str | None) -> str:
    """Format a concise station label suitable for a 48x48px map marker badge."""
    cleaned = " ".join((station_name or "").split())
    if not cleaned:
        return "Post"

    if "—" in cleaned:
        tail = cleaned.rsplit("—", maxsplit=1)[-1].strip()
        if tail:
            cleaned = tail

    if len(cleaned) > _MAX_LABEL_LEN:
        lower = cleaned.lower()
        for prefix in _STRIPPABLE_PREFIXES:
            if lower.startswith(prefix):
                stripped = cleaned[len(prefix) :].strip()
                if stripped:
                    cleaned = stripped
                break

    if len(cleaned) > _MAX_LABEL_LEN:
        return f"{cleaned[: _MAX_LABEL_LEN - 1].rstrip()}…"
    return cleaned


def resolve_entry_station_name(entry: ConfigEntry[Any]) -> str | None:
    """Resolve the best available station display name for a config entry."""
    runtime_data = getattr(entry, "runtime_data", None)
    coordinator = getattr(runtime_data, "coordinator", None)
    data = getattr(coordinator, "data", None)
    station = getattr(data, "station", None)
    if isinstance(station, dict):
        raw_name = station.get("name")
        if raw_name is not None and str(raw_name).strip():
            return str(raw_name).strip()

    configured = entry.data.get(CONF_STATION_NAME)
    if configured is not None and str(configured).strip():
        return str(configured).strip()

    title = entry.title.strip()
    return title or None


def build_marker_url(
    kind: str,
    entry_id: str,
    station_name: str | None,
) -> str:
    """Build a cache-busted relative URL for a Brandweerrooster SVG map marker."""
    label = format_marker_station_label(station_name)
    tag = hashlib.sha256(label.encode("utf-8")).hexdigest()[:8]
    return f"/api/brandweerrooster/marker/{kind}/{entry_id}.svg?v={tag}"


def _label_font_size(label: str) -> int:
    """Choose a legible font size for the marker bottom band."""
    length = len(label)
    if length <= _SHORT_LABEL_LEN:
        return 18
    if length <= _MEDIUM_LABEL_LEN:
        return 15
    return 13


def render_marker_svg(kind: str, station_name: str | None) -> str:
    """Render a crisp 96x96 SVG map marker combining icon and station label."""
    label = format_marker_station_label(station_name)
    escaped_label = html.escape(label, quote=True)
    font_size = _label_font_size(label)

    if kind == MARKER_KIND_STATION:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" '
            'width="96" height="96">'
            '<rect width="96" height="96" fill="#ffffff"/>'
            '<rect x="26" y="10" width="44" height="46" rx="7" fill="#e53935"/>'
            '<rect x="33" y="17" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<rect x="44.5" y="17" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<rect x="56" y="17" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<rect x="33" y="26" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<rect x="44.5" y="26" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<rect x="56" y="26" width="7" height="6" rx="1.2" fill="#ffffff"/>'
            '<path d="M40 56V44C40 39.58 43.58 36 48 36C52.42 36 56 39.58 56 44V56Z" '
            'fill="#ffffff"/>'
            '<rect x="0" y="64" width="96" height="32" fill="#e53935"/>'
            f'<text x="48" y="83" text-anchor="middle" dominant-baseline="middle" '
            f'font-family="Roboto,Arial,sans-serif" font-weight="800" '
            f'font-size="{font_size}" fill="#ffffff">{escaped_label}</text>'
            "</svg>"
        )

    bg_color = "#ff3d00" if kind == MARKER_KIND_ALERT else "#d32f2f"
    text_color = "#c62828" if kind == MARKER_KIND_ALERT else "#b71c1c"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" '
        'width="96" height="96">'
        f'<rect width="96" height="96" fill="{bg_color}"/>'
        '<path d="M48 9L74 55H22Z" fill="#ffffff" stroke="#ffffff" '
        'stroke-width="3" stroke-linejoin="round"/>'
        f'<rect x="45" y="25" width="6" height="16" rx="3" fill="{bg_color}"/>'
        f'<circle cx="48" cy="47.5" r="3.4" fill="{bg_color}"/>'
        '<rect x="0" y="64" width="96" height="32" fill="#ffffff"/>'
        f'<text x="48" y="83" text-anchor="middle" dominant-baseline="middle" '
        f'font-family="Roboto,Arial,sans-serif" font-weight="800" '
        f'font-size="{font_size}" fill="{text_color}">{escaped_label}</text>'
        "</svg>"
    )


class BrandweerroosterMarkerView(HomeAssistantView):
    """Serve dynamic Brandweerrooster SVG map markers for HA native maps."""

    url = MARKER_URL_PATTERN
    name = "api:brandweerrooster:marker"
    requires_auth = False

    async def get(
        self,
        request: web.Request,
        kind: str,
        entry_id: str,
    ) -> web.Response:
        """Return an SVG map marker for the given kind and config entry."""
        if kind not in VALID_MARKER_KINDS:
            return web.Response(status=HTTPStatus.NOT_FOUND)

        hass: HomeAssistant = request.app[KEY_HASS]
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            return web.Response(status=HTTPStatus.NOT_FOUND)

        station_name = resolve_entry_station_name(entry)
        return web.Response(
            text=render_marker_svg(kind, station_name),
            content_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=300"},
        )


async def async_register_markers(hass: HomeAssistant) -> None:
    """Register the dynamic SVG map marker HTTP view once."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(_REGISTERED_KEY) or hass.http is None:
        return

    hass.http.register_view(BrandweerroosterMarkerView())
    domain_data[_REGISTERED_KEY] = True
