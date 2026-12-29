# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Unit and integration tests for incident TTS URLs, MediaSource, and playback."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.media_player import (
    ATTR_MEDIA_ANNOUNCE,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    SERVICE_PLAY_MEDIA,
)
from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
)
from homeassistant.components.media_player.errors import BrowseError
from homeassistant.components.media_source import (
    DOMAIN as MEDIA_SOURCE_DOMAIN,
)
from homeassistant.components.media_source import (
    Unresolvable,
    async_browse_media,
    async_resolve_media,
)
from homeassistant.const import ATTR_ENTITY_ID, CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.brandweerrooster.const import (
    ATTR_ANNOUNCE,
    ATTR_INCIDENT_ID,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
    MEDIA_ITEM_ALERT_TONE,
    MEDIA_ITEM_TTS,
    SERVICE_PLAY_INCIDENT_TTS,
)
from custom_components.brandweerrooster.coordinator import (
    infer_audio_mime_type,
    normalize_media_url,
    parse_incident,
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
    from homeassistant.core import Event, HomeAssistant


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


def _configure_mock_client(
    mock_client_cls: MagicMock,
    *,
    incidents: list[dict[str, Any]] | None = None,
) -> MagicMock:
    """Configure mocked API client with happy-path responses."""
    client = mock_client_cls.return_value
    client.async_get_current_user = AsyncMock(return_value=SINGLE_STATION_USER)
    client.async_get_groups = AsyncMock(return_value=SAMPLE_GROUPS)
    client.async_get_membership_schedule = AsyncMock(
        return_value={"intervals": SAMPLE_SCHEDULE}
    )
    client.async_get_incidents = AsyncMock(
        return_value=SAMPLE_INCIDENTS if incidents is None else incidents
    )
    client.async_get_incident = AsyncMock(return_value=SAMPLE_NEW_WS_INCIDENT)
    return client


# ---------------------------------------------------------------------------
# Unit tests: URL normalization, MIME inference, and incident parsing
# ---------------------------------------------------------------------------


def test_normalize_media_url_and_mime_inference() -> None:
    """Media URLs normalize relative paths safely and infer audio MIME types."""
    assert (
        normalize_media_url("https://www.brandweerrooster.nl/tts/1.mp3")
        == "https://www.brandweerrooster.nl/tts/1.mp3"
    )
    assert (
        normalize_media_url("http://cdn.brandweerrooster.nl/tts/1.mp3")
        == "http://cdn.brandweerrooster.nl/tts/1.mp3"
    )
    assert (
        normalize_media_url("//cdn.brandweerrooster.nl/tts/1.mp3")
        == "https://cdn.brandweerrooster.nl/tts/1.mp3"
    )
    assert (
        normalize_media_url("/tts/123.mp3?token=abc")
        == "https://www.brandweerrooster.nl/tts/123.mp3?token=abc"
    )
    assert normalize_media_url("javascript:alert(1)") is None
    assert normalize_media_url("   ") is None
    assert normalize_media_url(None) is None

    assert (
        infer_audio_mime_type("https://www.brandweerrooster.nl/tts/1.mp3?x=1")
        == "audio/mpeg"
    )
    assert (
        infer_audio_mime_type("https://www.brandweerrooster.nl/tts/1.wav")
        == "audio/wav"
    )
    assert (
        infer_audio_mime_type("https://www.brandweerrooster.nl/tts/1.ogg")
        == "audio/ogg"
    )
    assert (
        infer_audio_mime_type("https://www.brandweerrooster.nl/tts/1.aac")
        == "audio/aac"
    )
    assert (
        infer_audio_mime_type("https://www.brandweerrooster.nl/tts/1.m4a")
        == "audio/mp4"
    )


def test_parse_incident_extracts_normalized_tts_and_repeat_count() -> None:
    """parse_incident normalizes TTS/alert URLs and parses tts_repeat_count."""
    parsed = parse_incident(
        {
            **SAMPLE_NEW_WS_INCIDENT,
            "message_to_speech_url": "/tts/9002.mp3",
            "alert_tone_url": "//cdn.brandweerrooster.nl/tones/prio1.wav",
            "tts_repeat_count": 2,
        }
    )
    assert parsed is not None
    assert (
        parsed.message_to_speech_url == "https://www.brandweerrooster.nl/tts/9002.mp3"
    )
    assert parsed.alert_tone_url == "https://cdn.brandweerrooster.nl/tones/prio1.wav"
    assert parsed.tts_repeat_count == 2


# ---------------------------------------------------------------------------
# Integration tests: WS TTS enrichment, MediaSource, and play_incident_tts
# ---------------------------------------------------------------------------


async def test_ws_incident_missing_tts_enriches_via_rest(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """WS alert with location but missing message_to_speech_url enriches via REST."""
    freezer.move_to("2026-06-15T10:06:00+00:00")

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

        entities = {
            item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
            for item in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
        }
        events: list[Event] = []
        hass.bus.async_listen(EVENT_INCIDENT, events.append)

        ws_without_tts = {
            key: value
            for key, value in SAMPLE_NEW_WS_INCIDENT.items()
            if key != "message_to_speech_url"
        }
        client.async_get_incident.return_value = {
            **SAMPLE_NEW_WS_INCIDENT,
            "message_to_speech_url": "/tts/9002.mp3",
            "tts_repeat_count": 3,
        }

        assert await entry.runtime_data.coordinator.async_handle_ws_incident(
            ws_without_tts
        )
        await hass.async_block_till_done()

        client.async_get_incident.assert_awaited_once_with(9002)
        expected_url = "https://www.brandweerrooster.nl/tts/9002.mp3"
        assert (
            hass.states.get(entities["latest_incident"]).attributes[
                "message_to_speech_url"
            ]
            == expected_url
        )
        assert (
            hass.states.get(entities["active_alert"]).attributes["tts_repeat_count"]
            == 3
        )
        assert events[0].data["message_to_speech_url"] == expected_url
        assert events[0].data["tts_repeat_count"] == 3

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_media_source_browse_and_resolve(hass: HomeAssistant) -> None:
    """Brandweerrooster MediaSource browses stations and resolves TTS/alert audio."""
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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()

        assert await async_setup_component(hass, MEDIA_SOURCE_DOMAIN, {})
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        root = await async_browse_media(hass, f"media-source://{DOMAIN}")
        assert len(root.children) == 1
        assert (
            root.children[0].media_content_id
            == f"media-source://{DOMAIN}/{entry.entry_id}"
        )
        assert root.children[0].title == "0123 — Kazerne Centrum"

        station_folder = await async_browse_media(
            hass, f"media-source://{DOMAIN}/{entry.entry_id}"
        )
        assert [child.media_content_id for child in station_folder.children] == [
            f"media-source://{DOMAIN}/{entry.entry_id}/{MEDIA_ITEM_TTS}",
            f"media-source://{DOMAIN}/{entry.entry_id}/{MEDIA_ITEM_ALERT_TONE}",
        ]

        tts_media = await async_resolve_media(
            hass,
            f"media-source://{DOMAIN}/{entry.entry_id}/{MEDIA_ITEM_TTS}",
            target_media_player=None,
        )
        assert tts_media.url == "https://www.brandweerrooster.nl/tts/9001.mp3"
        assert tts_media.mime_type == "audio/mpeg"

        tone_media = await async_resolve_media(
            hass,
            f"media-source://{DOMAIN}/{entry.entry_id}/{MEDIA_ITEM_ALERT_TONE}",
            target_media_player=None,
        )
        assert tone_media.url == "https://www.brandweerrooster.nl/tones/prio1.mp3"
        assert tone_media.mime_type == "audio/mpeg"

        with pytest.raises(BrowseError):
            await async_browse_media(hass, f"media-source://{DOMAIN}/missing-entry")

        with pytest.raises(Unresolvable):
            await async_resolve_media(
                hass,
                f"media-source://{DOMAIN}/{entry.entry_id}/invalid",
                target_media_player=None,
            )

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_play_incident_tts_service(hass: HomeAssistant) -> None:
    """brandweerrooster.play_incident_tts calls media_player.play_media with TTS."""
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

        play_calls = async_mock_service(hass, MEDIA_PLAYER_DOMAIN, SERVICE_PLAY_MEDIA)

        # Play latest incident TTS with default announce=True
        await hass.services.async_call(
            DOMAIN,
            SERVICE_PLAY_INCIDENT_TTS,
            {ATTR_ENTITY_ID: "media_player.living_room"},
            blocking=True,
        )
        assert len(play_calls) == 1
        assert play_calls[0].data == {
            ATTR_ENTITY_ID: ["media_player.living_room"],
            ATTR_MEDIA_CONTENT_ID: "https://www.brandweerrooster.nl/tts/9001.mp3",
            ATTR_MEDIA_CONTENT_TYPE: "audio/mpeg",
            ATTR_MEDIA_ANNOUNCE: True,
        }

        # Play specific incident_id fetched via REST with announce=False
        client.async_get_incident.return_value = {
            **SAMPLE_NEW_WS_INCIDENT,
            "id": 9055,
            "message_to_speech_url": "https://www.brandweerrooster.nl/tts/9055.wav",
        }
        await hass.services.async_call(
            DOMAIN,
            SERVICE_PLAY_INCIDENT_TTS,
            {
                ATTR_ENTITY_ID: ["media_player.kitchen", "media_player.garage"],
                ATTR_INCIDENT_ID: 9055,
                ATTR_ANNOUNCE: False,
            },
            blocking=True,
        )
        client.async_get_incident.assert_awaited_once_with(9055)
        assert len(play_calls) == 2
        assert play_calls[1].data == {
            ATTR_ENTITY_ID: ["media_player.kitchen", "media_player.garage"],
            ATTR_MEDIA_CONTENT_ID: "https://www.brandweerrooster.nl/tts/9055.wav",
            ATTR_MEDIA_CONTENT_TYPE: "audio/wav",
            ATTR_MEDIA_ANNOUNCE: False,
        }

        # Missing TTS URL raises ServiceValidationError
        client.async_get_incident.return_value = {
            **SAMPLE_NEW_WS_INCIDENT,
            "id": 9056,
            "message_to_speech_url": None,
        }
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_PLAY_INCIDENT_TTS,
                {
                    ATTR_ENTITY_ID: "media_player.living_room",
                    ATTR_INCIDENT_ID: 9056,
                },
                blocking=True,
            )

        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_media_source_resolve_errors(hass: HomeAssistant) -> None:
    """MediaSource raises Unresolvable for malformed, missing, or empty items."""
    from dataclasses import replace  # noqa: PLC0415

    from homeassistant.components.media_source import (  # noqa: PLC0415
        MediaSourceItem,
    )

    from custom_components.brandweerrooster.media_source import (  # noqa: PLC0415
        BrandweerroosterMediaSource,
    )

    source = BrandweerroosterMediaSource(hass)

    with pytest.raises(Unresolvable) as err_invalid:
        await source.async_resolve_media(
            MediaSourceItem(hass, DOMAIN, "no-slash", None)
        )
    assert err_invalid.value.translation_domain == DOMAIN
    assert err_invalid.value.translation_key == "media_invalid_identifier"

    with pytest.raises(Unresolvable) as err_unknown:
        await source.async_resolve_media(
            MediaSourceItem(hass, DOMAIN, "entry1/unknown_kind", None)
        )
    assert err_unknown.value.translation_key == "media_unknown_kind"

    with pytest.raises(Unresolvable) as err_unloaded:
        await source.async_resolve_media(
            MediaSourceItem(hass, DOMAIN, f"missing/{MEDIA_ITEM_TTS}", None)
        )
    assert err_unloaded.value.translation_key == "media_station_unavailable"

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
        _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

        coord = entry.runtime_data.coordinator
        assert coord.data is not None
        assert coord.data.latest_incident is not None

        # No URL on latest incident -> Unresolvable
        coord.data = replace(
            coord.data,
            latest_incident=replace(
                coord.data.latest_incident,
                message_to_speech_url=None,
                alert_tone_url=None,
            ),
        )
        with pytest.raises(Unresolvable) as err_no_url:
            await source.async_resolve_media(
                MediaSourceItem(
                    hass, DOMAIN, f"{entry.entry_id}/{MEDIA_ITEM_TTS}", None
                )
            )
        assert err_no_url.value.translation_key == "media_no_url_for_incident"
        assert err_no_url.value.translation_placeholders["kind"] == MEDIA_ITEM_TTS

        # No latest incident at all -> Unresolvable
        coord.data = replace(coord.data, latest_incident=None)
        with pytest.raises(Unresolvable) as err_no_audio:
            await source.async_resolve_media(
                MediaSourceItem(
                    hass, DOMAIN, f"{entry.entry_id}/{MEDIA_ITEM_ALERT_TONE}", None
                )
            )
        assert err_no_audio.value.translation_key == "media_no_incident_audio"

        assert await hass.config_entries.async_unload(entry.entry_id)
