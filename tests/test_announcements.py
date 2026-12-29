# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for Brandweerrooster announcements parser, API client, and sensor."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, STATE_UNKNOWN
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.brandweerrooster.announcements import (
    MAX_ANNOUNCEMENT_ITEMS,
    MAX_LATEST_CONTENT_LEN,
    MAX_LIST_CONTENT_LEN,
    announcement_state_attributes,
    html_to_plain_text,
    parse_announcements,
)
from custom_components.brandweerrooster.api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterTokens,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
)
from custom_components.brandweerrooster.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FROZEN_NOW = datetime(2026, 12, 29, 12, 0, 0, tzinfo=UTC)

SAMPLE_ANNOUNCEMENTS: list[dict[str, Any]] = [
    {
        "id": 101,
        "subject": "Oefening maandagavond",
        "creator_name": "Jan Jansen",
        "creator_photo": {
            "present": True,
            "content_type": "image/jpeg",
            "url": "/uploads/jan.jpg",
            "mini_thumbnail": "/uploads/jan_mini.jpg",
            "medium": "/uploads/jan_med.jpg",
        },
        "content": (
            "<p>Beste collega&#39;s,</p>"
            "<ul><li>Verzamelen 19:30</li><li>Tenue: uitrukpak</li></ul>"
        ),
        "creator_id": 7,
        "created_at": "2026-12-28T10:00:00+00:00",
        "publish_from": "2026-12-28T12:00:00+00:00",
        "publish_until": "2027-01-05T12:00:00+00:00",
        "announcement_recipients": [{"group_id": 10, "display_order": 1}],
        "poll": {
            "id": 50,
            "subject": "Ben je aanwezig?",
            "answers": [
                {"id": 1, "answer": "Ja", "voter_ids": [1, 2, 3]},
                {"id": 2, "answer": "Nee", "voter_ids": [4]},
            ],
        },
        "attachments": [
            {"file_name": "Draaiboek.pdf", "url": "/files/draaiboek.pdf"},
            {"file_name": "Unsafe", "url": "javascript:alert(1)"},
        ],
        "system_announcement": False,
        "trashed_at": None,
    },
    {
        "id": 102,
        "subject": "Systeemonderhoud",
        "creator_name": "Brandweerrooster",
        "creator_photo": {"present": False, "url": "/uploads/hidden.jpg"},
        "content": "Vanavond kort onderhoud.",
        "created_at": "2026-12-29T09:00:00+00:00",
        "publish_from": "2026-12-29T09:00:00+00:00",
        "publish_until": None,
        "system_announcement": True,
        "trashed_at": None,
    },
    {
        "id": 103,
        "subject": "Verwijderde mededeling",
        "trashed_at": "2026-12-29T08:00:00+00:00",
    },
    {
        "id": 104,
        "subject": "Toekomstige mededeling",
        "publish_from": "2027-01-10T00:00:00+00:00",
    },
    {
        "id": 105,
        "subject": "Verlopen mededeling",
        "publish_until": "2026-12-01T00:00:00+00:00",
    },
]


def _create_mock_entry() -> MockConfigEntry:
    """Create a test config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Kazerne Centrum",
        unique_id="42_10",
        data={
            CONF_USERNAME: "firefighter@brandweer.nl",
            CONF_PASSWORD: "secret",
            CONF_USER_ID: 42,
            CONF_MEMBERSHIP_ID: 1001,
            CONF_GROUP_ID: 10,
            CONF_STATION_NAME: "Kazerne Centrum",
        },
    )


def _configure_mock_client(mock_client_cls: MagicMock) -> MagicMock:
    """Configure mocked API client for announcement tests."""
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
    client.async_get_skills = AsyncMock(return_value=[])
    client.async_get_availability_requirements = AsyncMock(return_value=[])
    client.async_get_announcements = AsyncMock(return_value=SAMPLE_ANNOUNCEMENTS)
    client.async_get_memberships = AsyncMock(return_value=[])
    client.async_get_users = AsyncMock(return_value=[])
    return client


def test_html_to_plain_text() -> None:
    """html_to_plain_text strips HTML tags, formats lists, and unescapes entities."""
    assert html_to_plain_text(None) is None
    assert html_to_plain_text("   ") is None
    assert html_to_plain_text("<p><br/></p>") is None
    cleaned = html_to_plain_text(
        "<p>Hallo &amp; welkom!</p><ul><li>Punt 1</li><li>Punt 2</li></ul>"
    )
    assert cleaned == "Hallo & welkom!\n• Punt 1\n• Punt 2"


def test_parse_announcements_filters_sorts_and_sanitizes() -> None:
    """parse_announcements drops trashed/future/expired items and hides voter PII."""
    raw = [
        *SAMPLE_ANNOUNCEMENTS,
        SAMPLE_ANNOUNCEMENTS[0],  # duplicate ID
        "not-a-dict",  # type: ignore[list-item]
        {"id": "bad"},
        {
            "id": 106,
            "subject": "Protocol-relative",
            "creator_photo": {
                "present": True,
                "url": "//cdn.example.com/avatar.png",
            },
            "attachments": ["skip", {"file_name": "", "url": "https://x.nl/doc.pdf"}],
            "poll": {"id": 1, "answers": ["skip", {"answer": " "}]},
        },
    ]
    parsed = parse_announcements(raw, FROZEN_NOW, host="www.brandweerrooster.nl")
    assert [item.announcement_id for item in parsed] == [102, 101, 106]

    latest = parsed[0]
    assert latest.system_announcement is True
    assert latest.creator_photo_url is None

    exercise = parsed[1]
    assert exercise.creator_photo_url == (
        "https://www.brandweerrooster.nl/uploads/jan_mini.jpg"
    )
    assert (
        exercise.content == "Beste collega's,\n• Verzamelen 19:30\n• Tenue: uitrukpak"
    )
    assert [att.file_name for att in exercise.attachments] == ["Draaiboek.pdf"]
    assert exercise.attachments[0].url == (
        "https://www.brandweerrooster.nl/files/draaiboek.pdf"
    )
    assert exercise.poll is not None
    assert exercise.poll.total_votes == 4
    assert [ans.votes for ans in exercise.poll.answers] == [3, 1]

    proto_item = parsed[2]
    assert proto_item.creator_photo_url == "https://cdn.example.com/avatar.png"
    assert proto_item.attachments[0].file_name == "Attachment"
    assert proto_item.poll is None


def test_announcement_state_attributes_bounds_and_empty() -> None:
    """announcement_state_attributes caps list size and truncates long content."""
    empty_attrs = announcement_state_attributes([])
    assert empty_attrs == {"announcement_count": 0, "announcements": []}

    long_text = "A" * (MAX_LATEST_CONTENT_LEN + 200)
    raw = [
        {"id": idx, "subject": f"Item {idx}", "content": long_text}
        for idx in range(1, MAX_ANNOUNCEMENT_ITEMS + 4)
    ]
    parsed = parse_announcements(raw, FROZEN_NOW)
    attrs = announcement_state_attributes(parsed)
    assert attrs["announcement_count"] == MAX_ANNOUNCEMENT_ITEMS + 3
    assert len(attrs["announcements"]) == MAX_ANNOUNCEMENT_ITEMS
    assert len(attrs["content"]) == MAX_LATEST_CONTENT_LEN
    assert len(attrs["announcements"][0]["content"]) == MAX_LIST_CONTENT_LEN
    assert "voter_ids" not in json.dumps(attrs)


async def test_api_client_get_announcements() -> None:
    """async_get_announcements calls /announcements with group_ids & in_hierarchy."""
    response = MagicMock(spec=aiohttp.ClientResponse)
    response.status = HTTPStatus.OK
    response.headers = {}
    response.raise_for_status = MagicMock()
    response.json = AsyncMock(return_value=[])
    session = MagicMock(spec=aiohttp.ClientSession)
    session.request = AsyncMock(return_value=response)

    client = BrandweerroosterApiClient(
        username="ff@brandweer.nl",
        password="secret",
        session=session,
        tokens=BrandweerroosterTokens(
            access_token="tok",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ),
    )
    assert await client.async_get_announcements(group_id=10) == []
    url = session.request.await_args.kwargs["url"]
    assert "/announcements?group_ids=10&in_hierarchy=true" in url


async def test_latest_announcement_sensor_and_diagnostics_redaction(
    hass: HomeAssistant,
) -> None:
    """Sensor exposes latest announcement/list and soft-fails cleanly on API errors."""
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
        patch(
            "custom_components.brandweerrooster.coordinator.dt_util.utcnow",
            return_value=FROZEN_NOW,
        ),
    ):
        client = _configure_mock_client(mock_client_cls)
        mock_ws_cls.return_value.async_stop = AsyncMock()
        mock_ws_cls.return_value.ws_url = "wss://www.brandweerrooster.nl/cable"
        mock_ws_cls.return_value.group_id = 10
        mock_ws_cls.return_value.is_running = True
        mock_ws_cls.return_value.is_connected = True

        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entity_id = ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_latest_announcement"
        )
        assert entity_id is not None

        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == "Systeemonderhoud"
        assert state.attributes["announcement_count"] == 2
        assert len(state.attributes["announcements"]) == 2
        assert state.attributes["announcements"][1]["poll"]["total_votes"] == 4
        assert "voter_ids" not in json.dumps(state.attributes)

        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        serialized_diag = json.dumps(diagnostics)
        assert diagnostics["data"]["announcement_count"] == 2
        assert diagnostics["data"]["has_latest_announcement"] is True
        assert "Oefening maandagavond" not in serialized_diag
        assert "Jan Jansen" not in serialized_diag
        assert "draaiboek.pdf" not in serialized_diag

        # Soft-fail on API error keeps sensor healthy with unknown state.
        client.async_get_announcements.side_effect = (
            BrandweerroosterApiClientCommunicationError("unavailable")
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        empty_state = hass.states.get(entity_id)
        assert empty_state is not None
        assert empty_state.state == STATE_UNKNOWN
        assert empty_state.attributes["announcement_count"] == 0
