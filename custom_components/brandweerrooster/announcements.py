# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Parsing and serialization helpers for Brandweerrooster announcements."""

from __future__ import annotations

import html
import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .const import DEFAULT_HOST, build_base_url
from .data import (
    BrandweerroosterAnnouncement,
    BrandweerroosterAnnouncementAttachment,
    BrandweerroosterAnnouncementPoll,
    BrandweerroosterAnnouncementPollAnswer,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

MAX_ANNOUNCEMENT_ITEMS = 10
MAX_LATEST_CONTENT_LEN = 2000
MAX_LIST_CONTENT_LEN = 600

_BLOCK_BREAK_RE = re.compile(
    r"<\s*(?:br\s*/?|/\s*(?:p|div|h[1-6]|tr|ul|ol|blockquote))\s*>",
    re.IGNORECASE,
)
_LIST_ITEM_RE = re.compile(r"<\s*li\b[^>]*>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_HORIZONTAL_WS_RE = re.compile(r"[ \t\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")


def _optional_str(value: Any) -> str | None:
    """Return a stripped non-empty string or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_optional_int(value: Any) -> int | None:
    """Parse an optional integer value, rejecting booleans."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except TypeError, ValueError:
        return None


def _parse_iso_datetime(raw: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp into a UTC-aware datetime."""
    text = _optional_str(raw)
    if text is None:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _normalize_url(raw: Any, host: str) -> str | None:
    """Normalize an HTTP(S) or root-relative URL; reject unsafe schemes."""
    text = _optional_str(raw)
    if text is None:
        return None
    lower = text.lower()
    if lower.startswith(("https://", "http://")):
        return text
    if text.startswith("//"):
        return f"https:{text}"
    if text.startswith("/"):
        return f"{build_base_url(host)}{text}"
    return None


def html_to_plain_text(raw: Any) -> str | None:
    """Convert basic HTML announcement content into clean plain text."""
    text = _optional_str(raw)
    if text is None:
        return None
    text = _LIST_ITEM_RE.sub("\n• ", text)
    text = _BLOCK_BREAK_RE.sub("\n", text)
    text = _HTML_TAG_RE.sub("", text)
    text = html.unescape(text)
    lines = [_HORIZONTAL_WS_RE.sub(" ", line).strip() for line in text.splitlines()]
    cleaned = _MULTI_NEWLINE_RE.sub("\n", "\n".join(lines)).strip()
    return cleaned or None


def _truncate_text(text: str | None, max_len: int) -> str | None:
    """Truncate text cleanly at max_len characters with an ellipsis."""
    if text is None or len(text) <= max_len:
        return text
    return f"{text[: max_len - 1].rstrip()}…"


def _extract_creator_photo_url(raw_photo: Any, host: str) -> str | None:
    """Extract a normalized author avatar URL when creator_photo.present is true."""
    if not isinstance(raw_photo, dict) or raw_photo.get("present") is not True:
        return None
    for key in ("mini_thumbnail", "medium", "url"):
        normalized = _normalize_url(raw_photo.get(key), host)
        if normalized is not None:
            return normalized
    return None


def _parse_attachments(
    raw_attachments: Any,
    host: str,
) -> list[BrandweerroosterAnnouncementAttachment]:
    """Parse valid attachment records with normalized HTTP(S) URLs."""
    if not isinstance(raw_attachments, list):
        return []
    attachments: list[BrandweerroosterAnnouncementAttachment] = []
    for item in raw_attachments:
        if not isinstance(item, dict):
            continue
        url = _normalize_url(item.get("url"), host)
        if url is None:
            continue
        file_name = _optional_str(item.get("file_name")) or "Attachment"
        attachments.append(
            BrandweerroosterAnnouncementAttachment(file_name=file_name, url=url)
        )
    return attachments


def _parse_poll(raw_poll: Any) -> BrandweerroosterAnnouncementPoll | None:
    """Parse an optional announcement poll using vote counts without voter PII."""
    if not isinstance(raw_poll, dict):
        return None
    raw_answers = raw_poll.get("answers")
    if not isinstance(raw_answers, list):
        return None

    answers: list[BrandweerroosterAnnouncementPollAnswer] = []
    total_votes = 0
    for item in raw_answers:
        if not isinstance(item, dict):
            continue
        label = _optional_str(item.get("answer"))
        if label is None:
            continue
        voter_ids = item.get("voter_ids")
        votes = len(voter_ids) if isinstance(voter_ids, list) else 0
        total_votes += votes
        answers.append(
            BrandweerroosterAnnouncementPollAnswer(
                answer_id=_parse_optional_int(item.get("id")),
                answer=label,
                votes=votes,
            )
        )
    if not answers:
        return None
    return BrandweerroosterAnnouncementPoll(
        poll_id=_parse_optional_int(raw_poll.get("id")),
        subject=_optional_str(raw_poll.get("subject")),
        total_votes=total_votes,
        answers=answers,
    )


def _extract_recipient_group_ids(raw_recipients: Any) -> list[int]:
    """Extract recipient group IDs from announcement_recipients entries."""
    if not isinstance(raw_recipients, list):
        return []
    group_ids: list[int] = []
    for item in raw_recipients:
        if not isinstance(item, dict):
            continue
        gid = _parse_optional_int(item.get("group_id"))
        if gid is not None and gid not in group_ids:
            group_ids.append(gid)
    return group_ids


def _announcement_sort_key(item: BrandweerroosterAnnouncement) -> tuple[float, int]:
    """Sort announcements newest-first by publish_from/created_at and ID."""
    ref_dt = _parse_iso_datetime(item.publish_from) or _parse_iso_datetime(
        item.created_at
    )
    timestamp = ref_dt.timestamp() if ref_dt is not None else 0.0
    return (timestamp, item.announcement_id)


def parse_announcements(
    raw_announcements: Iterable[dict[str, Any]],
    now: datetime,
    *,
    host: str = DEFAULT_HOST,
) -> list[BrandweerroosterAnnouncement]:
    """Filter active non-trashed announcements and sort them newest-first."""
    now_utc = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    seen_ids: set[int] = set()
    parsed: list[BrandweerroosterAnnouncement] = []

    for raw in raw_announcements:
        if not isinstance(raw, dict):
            continue
        announcement_id = _parse_optional_int(raw.get("id"))
        if announcement_id is None or announcement_id in seen_ids:
            continue
        if _optional_str(raw.get("trashed_at")) is not None:
            continue

        publish_from_dt = _parse_iso_datetime(raw.get("publish_from"))
        if publish_from_dt is not None and publish_from_dt > now_utc:
            continue
        publish_until_dt = _parse_iso_datetime(raw.get("publish_until"))
        if publish_until_dt is not None and publish_until_dt < now_utc:
            continue

        seen_ids.add(announcement_id)
        parsed.append(
            BrandweerroosterAnnouncement(
                announcement_id=announcement_id,
                subject=_optional_str(raw.get("subject")),
                content=html_to_plain_text(raw.get("content")),
                creator_name=_optional_str(raw.get("creator_name")),
                creator_photo_url=_extract_creator_photo_url(
                    raw.get("creator_photo"), host
                ),
                created_at=_optional_str(raw.get("created_at")),
                publish_from=_optional_str(raw.get("publish_from")),
                publish_until=_optional_str(raw.get("publish_until")),
                system_announcement=raw.get("system_announcement") is True,
                group_ids=_extract_recipient_group_ids(
                    raw.get("announcement_recipients")
                ),
                attachments=_parse_attachments(raw.get("attachments"), host),
                poll=_parse_poll(raw.get("poll")),
            )
        )

    parsed.sort(key=_announcement_sort_key, reverse=True)
    return parsed


def _serialize_announcement(
    item: BrandweerroosterAnnouncement,
    *,
    max_content_len: int,
) -> dict[str, Any]:
    """Serialize one announcement into a JSON-safe, size-bounded dict."""
    serialized_poll: dict[str, Any] | None = None
    if item.poll is not None:
        serialized_poll = {
            "id": item.poll.poll_id,
            "subject": item.poll.subject,
            "total_votes": item.poll.total_votes,
            "answers": [
                {
                    "id": ans.answer_id,
                    "answer": ans.answer,
                    "votes": ans.votes,
                }
                for ans in item.poll.answers
            ],
        }
    return {
        "announcement_id": item.announcement_id,
        "subject": item.subject,
        "content": _truncate_text(item.content, max_content_len),
        "creator_name": item.creator_name,
        "creator_photo_url": item.creator_photo_url,
        "created_at": item.created_at,
        "publish_from": item.publish_from,
        "publish_until": item.publish_until,
        "system_announcement": item.system_announcement,
        "attachments": [
            {"file_name": att.file_name, "url": att.url} for att in item.attachments
        ],
        "poll": serialized_poll,
    }


def announcement_state_attributes(
    announcements: list[BrandweerroosterAnnouncement],
    *,
    max_items: int = MAX_ANNOUNCEMENT_ITEMS,
) -> dict[str, Any]:
    """Build sensor attributes for the latest announcement and recent list."""
    items = [
        _serialize_announcement(item, max_content_len=MAX_LIST_CONTENT_LEN)
        for item in announcements[:max_items]
    ]
    attrs: dict[str, Any] = {
        "announcement_count": len(announcements),
        "announcements": items,
    }
    if announcements:
        attrs.update(
            _serialize_announcement(
                announcements[0],
                max_content_len=MAX_LATEST_CONTENT_LEN,
            )
        )
    return attrs
