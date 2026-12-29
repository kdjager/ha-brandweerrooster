# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Media source platform exposing Brandweerrooster incident TTS and alert audio."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.media_player import BrowseError, MediaClass, MediaType
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.config_entries import ConfigEntryState

from .const import DOMAIN, MEDIA_ITEM_ALERT_TONE, MEDIA_ITEM_TTS
from .coordinator import infer_audio_mime_type

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import BrandweerroosterConfigEntry

_EXPECTED_IDENTIFIER_PARTS = 2


async def async_get_media_source(hass: HomeAssistant) -> BrandweerroosterMediaSource:
    """Set up the Brandweerrooster media source."""
    return BrandweerroosterMediaSource(hass)


class BrandweerroosterMediaSource(MediaSource):
    """Expose Brandweerrooster incident TTS and alert tone audio as media sources."""

    name = "Brandweerrooster"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the Brandweerrooster media source."""
        super().__init__(DOMAIN)
        self.hass = hass

    def _get_loaded_entries(self) -> list[BrandweerroosterConfigEntry]:
        """Return all loaded Brandweerrooster config entries."""
        return [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
            and hasattr(entry, "runtime_data")
            and entry.runtime_data is not None
        ]

    def _get_loaded_entry(self, entry_id: str) -> BrandweerroosterConfigEntry | None:
        """Return a loaded Brandweerrooster config entry by ID, or None."""
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
            or not hasattr(entry, "runtime_data")
            or entry.runtime_data is None
        ):
            return None
        return entry

    async def async_browse_media(
        self,
        item: MediaSourceItem,
    ) -> BrowseMediaSource:
        """Browse configured Brandweerrooster stations and their incident audio."""
        if not item.identifier:
            children = [
                BrowseMediaSource(
                    domain=DOMAIN,
                    identifier=entry.entry_id,
                    media_class=MediaClass.DIRECTORY,
                    media_content_type=MediaType.APPS,
                    title=entry.title,
                    can_play=False,
                    can_expand=True,
                    children_media_class=MediaClass.MUSIC,
                )
                for entry in self._get_loaded_entries()
            ]
            return BrowseMediaSource(
                domain=DOMAIN,
                identifier=None,
                media_class=MediaClass.DIRECTORY,
                media_content_type=MediaType.APPS,
                title=self.name or DOMAIN,
                can_play=False,
                can_expand=True,
                children=children,
                children_media_class=MediaClass.MUSIC,
            )

        entry = self._get_loaded_entry(item.identifier)
        if entry is None:
            raise BrowseError(
                translation_domain=DOMAIN,
                translation_key="media_station_unavailable",
                translation_placeholders={"entry_id": item.identifier},
            )

        children = [
            BrowseMediaSource(
                domain=DOMAIN,
                identifier=f"{entry.entry_id}/{MEDIA_ITEM_TTS}",
                media_class=MediaClass.MUSIC,
                media_content_type="audio/mpeg",
                title="Latest incident TTS",
                can_play=True,
                can_expand=False,
            ),
            BrowseMediaSource(
                domain=DOMAIN,
                identifier=f"{entry.entry_id}/{MEDIA_ITEM_ALERT_TONE}",
                media_class=MediaClass.MUSIC,
                media_content_type="audio/mpeg",
                title="Latest incident alert tone",
                can_play=True,
                can_expand=False,
            ),
        ]
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=entry.entry_id,
            media_class=MediaClass.DIRECTORY,
            media_content_type=MediaType.APPS,
            title=entry.title,
            can_play=False,
            can_expand=True,
            children=children,
            children_media_class=MediaClass.MUSIC,
        )

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        """Resolve a Brandweerrooster media source item into a playable audio URL."""
        parts = (item.identifier or "").split("/", 1)
        if len(parts) != _EXPECTED_IDENTIFIER_PARTS:
            raise Unresolvable(
                translation_domain=DOMAIN,
                translation_key="media_invalid_identifier",
                translation_placeholders={"identifier": item.identifier or ""},
            )

        entry_id, kind = parts
        if kind not in {MEDIA_ITEM_TTS, MEDIA_ITEM_ALERT_TONE}:
            raise Unresolvable(
                translation_domain=DOMAIN,
                translation_key="media_unknown_kind",
                translation_placeholders={"kind": kind},
            )

        entry = self._get_loaded_entry(entry_id)
        if entry is None:
            raise Unresolvable(
                translation_domain=DOMAIN,
                translation_key="media_station_unavailable",
                translation_placeholders={"entry_id": entry_id},
            )

        data = entry.runtime_data.coordinator.data
        latest = data.latest_incident if data is not None else None
        if latest is None:
            raise Unresolvable(
                translation_domain=DOMAIN,
                translation_key="media_no_incident_audio",
                translation_placeholders={"station_name": entry.title},
            )

        url = (
            latest.message_to_speech_url
            if kind == MEDIA_ITEM_TTS
            else latest.alert_tone_url
        )
        if url is None:
            raise Unresolvable(
                translation_domain=DOMAIN,
                translation_key="media_no_url_for_incident",
                translation_placeholders={
                    "kind": kind,
                    "incident_id": str(latest.incident_id),
                },
            )

        return PlayMedia(url=url, mime_type=infer_audio_mime_type(url))
