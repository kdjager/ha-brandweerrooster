# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Parsing and attribute helpers for station availability requirements."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .const import DEFAULT_HOST, build_base_url

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from .data import (
        BrandweerroosterAvailabilityRequirement,
        BrandweerroosterAvailableMember,
        BrandweerroosterSkill,
        BrandweerroosterSkillStatus,
    )
else:
    from .data import (
        BrandweerroosterAvailabilityRequirement,
        BrandweerroosterAvailableMember,
        BrandweerroosterSkill,
        BrandweerroosterSkillStatus,
    )


def _optional_str(value: Any) -> str | None:
    """Return a trimmed non-empty string or None."""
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


def _parse_int_or_zero(value: Any) -> int:
    """Parse an integer value defaulting to 0."""
    parsed = _parse_optional_int(value)
    return parsed if parsed is not None else 0


def _parse_int_list(raw: Any) -> list[int]:
    """Safely convert a list of values to integers."""
    if not isinstance(raw, list):
        return []
    result: list[int] = []
    for item in raw:
        parsed = _parse_optional_int(item)
        if parsed is not None:
            result.append(parsed)
    return result


def _parse_iso_datetime(raw: Any) -> datetime | None:
    """Parse an ISO-8601 string into a UTC-aware datetime."""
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


def _normalize_icon_url(raw: Any, host: str) -> str | None:
    """Normalize an icon URL into an absolute HTTP(S) URL."""
    text = _optional_str(raw)
    if text is None:
        return None
    if text.startswith(("https://", "http://")):
        return text
    if text.startswith("//"):
        return f"https:{text}"
    if text.startswith("/"):
        return f"{build_base_url(host)}{text}"
    return None


def _extract_icon_url(raw_icon: Any, host: str) -> str | None:
    """Extract icon URL from either a string or an icon dict."""
    if isinstance(raw_icon, str):
        return _normalize_icon_url(raw_icon, host)
    if isinstance(raw_icon, dict):
        if raw_icon.get("present") is False:
            return None
        return _normalize_icon_url(raw_icon.get("url"), host)
    return None


def _extract_embedded_name(mapping: Mapping[str, Any]) -> str | None:
    """Extract a human-readable user name from a membership or user mapping."""
    user = mapping.get("user")
    if isinstance(user, dict):
        user_name = _extract_name_fields(user)
        if user_name is not None:
            return user_name
    return _extract_name_fields(mapping)


def _extract_name_fields(mapping: Mapping[str, Any]) -> str | None:
    """Extract name from common API user name fields."""
    for key in (
        "full_name",
        "display_name",
        "user_name",
        "name",
        "label",
        "nickname",
    ):
        candidate = _optional_str(mapping.get(key))
        if candidate is not None:
            return candidate
    first = _optional_str(mapping.get("first_name"))
    middle = next(
        (
            _optional_str(mapping.get(key))
            for key in ("middle_name", "infixes", "prefix", "tussenvoegsel")
            if _optional_str(mapping.get(key)) is not None
        ),
        None,
    )
    last = _optional_str(mapping.get("last_name"))
    combined = " ".join(part for part in (first, middle, last) if part is not None)
    return combined or None


def _extract_member_ids(item: Any) -> tuple[int | None, int | None]:
    """Extract (membership_id, user_id) from a membership entry or raw ID."""
    if not isinstance(item, dict):
        return (_parse_optional_int(item), None)
    membership_id = _parse_optional_int(item.get("membership_id", item.get("id")))
    user_id = _parse_optional_int(item.get("user_id"))
    if user_id is None and isinstance(item.get("user"), dict):
        user_id = _parse_optional_int(item["user"].get("id"))
    return (membership_id, user_id)


def _select_active_interval(
    raw_schedule: dict[str, Any] | None,
    now: datetime,
) -> tuple[dict[str, Any] | None, str | None]:
    """Return the active interval and next change timestamp from a schedule payload."""
    if not isinstance(raw_schedule, dict):
        return (None, None)
    raw_intervals = raw_schedule.get("intervals")
    if not isinstance(raw_intervals, list):
        return (None, None)

    now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
    parsed: list[tuple[datetime, datetime, dict[str, Any]]] = []
    for interval in raw_intervals:
        if not isinstance(interval, dict):
            continue
        start_dt = _parse_iso_datetime(interval.get("start_time"))
        end_dt = _parse_iso_datetime(interval.get("end_time"))
        if start_dt is not None and end_dt is not None and start_dt < end_dt:
            parsed.append((start_dt, end_dt, interval))

    parsed.sort(key=lambda entry: entry[0])
    for start_dt, end_dt, interval in parsed:
        if start_dt <= now_utc < end_dt:
            return (interval, _optional_str(interval.get("end_time")))

    future = next((entry for entry in parsed if entry[0] > now_utc), None)
    next_change = _optional_str(future[2].get("start_time")) if future else None
    return (None, next_change)


def parse_skills(
    raw_skills: list[dict[str, Any]],
    *,
    station_group_ids: Collection[int] | None = None,
    host: str = DEFAULT_HOST,
) -> dict[int, BrandweerroosterSkill]:
    """Parse and sort skills from /skills, optionally scoped to station groups."""
    parsed_by_id: dict[int, BrandweerroosterSkill] = {}
    group_filter = set(station_group_ids) if station_group_ids is not None else None

    for item in raw_skills:
        if not isinstance(item, dict):
            continue
        skill_id = _parse_optional_int(item.get("id"))
        if skill_id is None or skill_id in parsed_by_id:
            continue
        skill_groups = set(_parse_int_list(item.get("group_ids")))
        if (
            group_filter is not None
            and skill_groups
            and not (skill_groups & group_filter)
        ):
            continue

        parsed_by_id[skill_id] = BrandweerroosterSkill(
            skill_id=skill_id,
            name=(
                _optional_str(item.get("name"))
                or _optional_str(item.get("short_code"))
                or f"Skill {skill_id}"
            ),
            short_code=_optional_str(item.get("short_code")),
            description=_optional_str(item.get("description")),
            order=_parse_optional_int(item.get("order")),
            icon_url=_extract_icon_url(item.get("icon"), host),
            icon_dark_url=_extract_icon_url(item.get("icon_dark"), host),
        )

    sorted_skills = sorted(
        parsed_by_id.values(),
        key=lambda skill: (
            skill.order is None,
            skill.order or 0,
            skill.name.lower(),
            skill.skill_id,
        ),
    )
    return {skill.skill_id: skill for skill in sorted_skills}


def filter_station_availability_requirements(
    raw_requirements: list[dict[str, Any]],
    *,
    station_group_ids: Collection[int] | None = None,
    station_task_ids: Collection[int] | None = None,
) -> list[dict[str, Any]]:
    """Filter, deduplicate, and sort availability requirements for one station."""
    seen_ids: set[int] = set()
    selected: list[dict[str, Any]] = []
    group_filter = set(station_group_ids) if station_group_ids is not None else None
    task_filter = set(station_task_ids) if station_task_ids is not None else None

    for item in raw_requirements:
        if not isinstance(item, dict):
            continue
        req_id = _parse_optional_int(item.get("id"))
        if req_id is None or req_id in seen_ids:
            continue

        req_groups = set(_parse_int_list(item.get("group_ids")))
        req_tasks = set(_parse_int_list(item.get("task_ids")))

        if req_groups:
            if group_filter is not None and not (req_groups & group_filter):
                continue
        elif req_tasks and task_filter is not None and not (req_tasks & task_filter):
            continue

        seen_ids.add(req_id)
        selected.append(item)

    selected.sort(
        key=lambda item: (
            _parse_optional_int(item.get("order")) is None,
            _parse_optional_int(item.get("order")) or 0,
            (_optional_str(item.get("name")) or "").lower(),
            _parse_optional_int(item.get("id")) or 0,
        )
    )
    return selected


def _index_users_into_lookup(
    raw_users: list[dict[str, Any]] | None,
    by_membership_id: dict[int, str],
    by_user_id: dict[int, str],
) -> None:
    """Populate user and embedded membership names from /users payloads."""
    for user in raw_users or []:
        if not isinstance(user, dict):
            continue
        user_id = _parse_optional_int(user.get("id"))
        name = _extract_name_fields(user)
        if name is None:
            continue
        if user_id is not None and user_id not in by_user_id:
            by_user_id[user_id] = name
        embedded_memberships = user.get("memberships")
        if not isinstance(embedded_memberships, list):
            continue
        for mem in embedded_memberships:
            mem_id = (
                _parse_optional_int(mem.get("id")) if isinstance(mem, dict) else None
            )
            if mem_id is not None and mem_id not in by_membership_id:
                by_membership_id[mem_id] = name


def build_membership_name_lookup(
    raw_memberships: list[dict[str, Any]],
    raw_users: list[dict[str, Any]] | None = None,
) -> tuple[dict[int, str], dict[int, str]]:
    """Build (by_membership_id, by_user_id) name maps from memberships and users."""
    by_membership_id: dict[int, str] = {}
    by_user_id: dict[int, str] = {}
    membership_to_user: dict[int, int] = {}

    _index_users_into_lookup(raw_users, by_membership_id, by_user_id)

    for item in raw_memberships:
        if not isinstance(item, dict):
            continue
        membership_id, user_id = _extract_member_ids(item)
        if membership_id is not None and user_id is not None:
            membership_to_user[membership_id] = user_id
        name = _extract_embedded_name(item)
        if name is None:
            continue
        if membership_id is not None and membership_id not in by_membership_id:
            by_membership_id[membership_id] = name
        if user_id is not None and user_id not in by_user_id:
            by_user_id[user_id] = name

    for membership_id, user_id in membership_to_user.items():
        if membership_id not in by_membership_id and user_id in by_user_id:
            by_membership_id[membership_id] = by_user_id[user_id]

    return by_membership_id, by_user_id


def collect_unresolved_user_ids(
    raw_memberships: list[dict[str, Any]],
    known_user_ids: Collection[int],
) -> list[int]:
    """Return sorted user IDs referenced in memberships that lack a resolved name."""
    known = set(known_user_ids)
    missing: set[int] = set()
    for item in raw_memberships:
        if not isinstance(item, dict):
            continue
        _, user_id = _extract_member_ids(item)
        if user_id is not None and user_id not in known:
            missing.add(user_id)
    return sorted(missing)


def _entry_lacks_name(item: Any) -> bool:
    """Return True if an available_memberships entry does not carry a user name."""
    if isinstance(item, dict):
        return _extract_embedded_name(item) is None
    return _parse_optional_int(item) is not None


def needs_membership_lookup(
    schedule_payloads: Iterable[dict[str, Any] | None],
    now: datetime,
) -> bool:
    """Return True if any active interval membership entry is missing a user name."""
    for payload in schedule_payloads:
        interval, _ = _select_active_interval(payload, now)
        if interval is None:
            continue
        raw_members = interval.get("available_memberships")
        if isinstance(raw_members, list) and any(
            _entry_lacks_name(item) for item in raw_members
        ):
            return True
        for list_key in ("skill_statuses", "unchecked_skill_statuses"):
            raw_statuses = interval.get(list_key)
            if not isinstance(raw_statuses, list):
                continue
            for status in raw_statuses:
                if not isinstance(status, dict):
                    continue
                status_members = status.get("available_memberships")
                if isinstance(status_members, list) and any(
                    _entry_lacks_name(item) for item in status_members
                ):
                    return True
    return False


def _parse_available_members(
    raw_members: Any,
    *,
    membership_names_by_id: Mapping[int, str] | None = None,
    user_names_by_id: Mapping[int, str] | None = None,
) -> list[BrandweerroosterAvailableMember]:
    """Parse and deduplicate available_memberships entries into member dataclasses."""
    if not isinstance(raw_members, list):
        return []

    members: list[BrandweerroosterAvailableMember] = []
    seen_keys: set[tuple[str, int | str]] = set()

    for item in raw_members:
        membership_id, user_id = _extract_member_ids(item)
        embedded_name = _extract_embedded_name(item) if isinstance(item, dict) else None
        lookup_name = None
        if membership_id is not None and membership_names_by_id is not None:
            lookup_name = membership_names_by_id.get(membership_id)
        if lookup_name is None and user_id is not None and user_names_by_id is not None:
            lookup_name = user_names_by_id.get(user_id)

        name = embedded_name or lookup_name
        if name is None:
            fallback_id = membership_id if membership_id is not None else user_id
            if fallback_id is None:
                continue
            name = f"Member #{fallback_id}"

        dedup_key: tuple[str, int | str] = (
            ("m", membership_id)
            if membership_id is not None
            else (("u", user_id) if user_id is not None else ("n", name.lower()))
        )
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        assigned = (
            item.get("assigned")
            if isinstance(item, dict) and isinstance(item.get("assigned"), bool)
            else None
        )
        standby = (
            item.get("standby")
            if isinstance(item, dict) and isinstance(item.get("standby"), bool)
            else None
        )
        members.append(
            BrandweerroosterAvailableMember(
                name=name,
                membership_id=membership_id,
                user_id=user_id,
                assigned=assigned,
                standby=standby,
            )
        )

    members.sort(key=lambda member: member.name.lower())
    return members


def _parse_skill_status_list(  # noqa: PLR0913
    raw_statuses: Any,
    *,
    checked: bool,
    skills: Mapping[int, BrandweerroosterSkill] | None,
    membership_names_by_id: Mapping[int, str] | None,
    user_names_by_id: Mapping[int, str] | None,
    host: str,
) -> list[BrandweerroosterSkillStatus]:
    """Parse skill_statuses or unchecked_skill_statuses entries."""
    if not isinstance(raw_statuses, list):
        return []

    parsed: list[BrandweerroosterSkillStatus] = []
    seen_skill_ids: set[int] = set()

    for item in raw_statuses:
        if not isinstance(item, dict):
            continue
        skill_id = _parse_optional_int(item.get("skill_id"))
        if skill_id is None or skill_id in seen_skill_ids:
            continue
        seen_skill_ids.add(skill_id)

        skill_meta = skills.get(skill_id) if skills is not None else None
        short_code = _optional_str(item.get("short_code")) or (
            skill_meta.short_code if skill_meta is not None else None
        )
        name = (
            (skill_meta.name if skill_meta is not None else None)
            or short_code
            or f"Skill {skill_id}"
        )
        icon_url = _normalize_icon_url(item.get("icon_url"), host) or (
            skill_meta.icon_url if skill_meta is not None else None
        )
        raw_level = _optional_str(item.get("level"))
        level = raw_level.lower() if raw_level is not None else None
        assigned_count = _parse_int_or_zero(item.get("assigned_count"))
        members = _parse_available_members(
            item.get("available_memberships"),
            membership_names_by_id=membership_names_by_id,
            user_names_by_id=user_names_by_id,
        )
        available_count = len(members) if members else assigned_count

        parsed.append(
            BrandweerroosterSkillStatus(
                skill_id=skill_id,
                name=name,
                short_code=short_code,
                icon_url=icon_url,
                level=level,
                minimum=_parse_int_or_zero(item.get("minimum")),
                buffer=_parse_int_or_zero(item.get("buffer")),
                assigned_count=assigned_count,
                available_count=available_count,
                available_members=members,
                checked=checked,
            )
        )

    return parsed


def _fallback_skills_from_requirement(
    raw_req: dict[str, Any],
    skills: Mapping[int, BrandweerroosterSkill] | None,
) -> list[BrandweerroosterSkillStatus]:
    """Build baseline skill entries from single_skill_availability_requirements."""
    raw_single = raw_req.get("single_skill_availability_requirements")
    if not isinstance(raw_single, list):
        return []

    parsed: list[BrandweerroosterSkillStatus] = []
    seen_skill_ids: set[int] = set()
    for item in raw_single:
        if not isinstance(item, dict):
            continue
        skill_id = _parse_optional_int(item.get("skill_id"))
        if skill_id is None or skill_id in seen_skill_ids:
            continue
        seen_skill_ids.add(skill_id)

        skill_meta = skills.get(skill_id) if skills is not None else None
        short_code = skill_meta.short_code if skill_meta is not None else None
        name = (
            skill_meta.name
            if skill_meta is not None
            else (short_code or f"Skill {skill_id}")
        )
        parsed.append(
            BrandweerroosterSkillStatus(
                skill_id=skill_id,
                name=name,
                short_code=short_code,
                icon_url=skill_meta.icon_url if skill_meta is not None else None,
                level=None,
                minimum=_parse_int_or_zero(item.get("assigned")),
                buffer=_parse_int_or_zero(item.get("standby")),
                assigned_count=0,
                available_count=0,
                available_members=[],
                checked=True,
            )
        )
    return parsed


def parse_availability_requirement_schedule(  # noqa: PLR0913
    raw_req: dict[str, Any],
    raw_schedule: dict[str, Any] | None,
    now: datetime,
    *,
    skills: Mapping[int, BrandweerroosterSkill] | None = None,
    membership_names_by_id: Mapping[int, str] | None = None,
    user_names_by_id: Mapping[int, str] | None = None,
    host: str = DEFAULT_HOST,
) -> BrandweerroosterAvailabilityRequirement | None:
    """Parse an availability requirement and its active schedule interval."""
    req_id = _parse_optional_int(raw_req.get("id"))
    if req_id is None:
        return None

    interval, next_change = _select_active_interval(raw_schedule, now)
    req_meta = raw_req
    if interval is not None and isinstance(
        interval.get("availability_requirement"), dict
    ):
        req_meta = {**raw_req, **interval["availability_requirement"]}

    short_code = _optional_str(req_meta.get("short_code"))
    name = _optional_str(req_meta.get("name")) or short_code or f"Requirement {req_id}"
    raw_service_level = _optional_str(
        interval.get("service_level") if interval is not None else None
    )
    raw_warning_level = _optional_str(
        interval.get("warning_level") if interval is not None else None
    )

    available_members = (
        _parse_available_members(
            interval.get("available_memberships"),
            membership_names_by_id=membership_names_by_id,
            user_names_by_id=user_names_by_id,
        )
        if interval is not None
        else []
    )
    skill_statuses = (
        _parse_skill_status_list(
            interval.get("skill_statuses"),
            checked=True,
            skills=skills,
            membership_names_by_id=membership_names_by_id,
            user_names_by_id=user_names_by_id,
            host=host,
        )
        if interval is not None
        else []
    )
    if not skill_statuses:
        skill_statuses = _fallback_skills_from_requirement(req_meta, skills)

    unchecked_skill_statuses = (
        _parse_skill_status_list(
            interval.get("unchecked_skill_statuses"),
            checked=False,
            skills=skills,
            membership_names_by_id=membership_names_by_id,
            user_names_by_id=user_names_by_id,
            host=host,
        )
        if interval is not None
        else []
    )

    return BrandweerroosterAvailabilityRequirement(
        requirement_id=req_id,
        name=name,
        short_code=short_code,
        html_color=_optional_str(req_meta.get("html_color")),
        composite=bool(req_meta.get("composite", False)),
        order=_parse_optional_int(req_meta.get("order")),
        group_ids=_parse_int_list(req_meta.get("group_ids")),
        task_ids=_parse_int_list(req_meta.get("task_ids")),
        service_level=(
            raw_service_level.lower() if raw_service_level is not None else None
        ),
        warning_level=(
            raw_warning_level.lower() if raw_warning_level is not None else None
        ),
        interval_start=(
            _optional_str(interval.get("start_time")) if interval is not None else None
        ),
        interval_end=(
            _optional_str(interval.get("end_time")) if interval is not None else None
        ),
        next_change=next_change,
        available_members=available_members,
        skill_statuses=skill_statuses,
        unchecked_skill_statuses=unchecked_skill_statuses,
    )


def _serialize_skill_status(skill: BrandweerroosterSkillStatus) -> dict[str, Any]:
    """Serialize a skill status entry into HA entity state attributes."""
    return {
        "skill_id": skill.skill_id,
        "name": skill.name,
        "short_code": skill.short_code,
        "icon_url": skill.icon_url,
        "level": skill.level,
        "minimum": skill.minimum,
        "buffer": skill.buffer,
        "assigned_count": skill.assigned_count,
        "available_count": skill.available_count,
        "available_users": [member.name for member in skill.available_members],
        "available_members": [asdict(member) for member in skill.available_members],
        "checked": skill.checked,
    }


def availability_requirement_attributes(
    req: BrandweerroosterAvailabilityRequirement,
) -> dict[str, Any]:
    """Build Home Assistant state attributes for a station availability requirement."""
    skills_payload = [_serialize_skill_status(skill) for skill in req.skill_statuses]
    unchecked_payload = [
        _serialize_skill_status(skill) for skill in req.unchecked_skill_statuses
    ]
    skills_by_code = {
        (skill.short_code or skill.name): {
            "skill_id": skill.skill_id,
            "name": skill.name,
            "level": skill.level,
            "assigned_count": skill.assigned_count,
            "minimum": skill.minimum,
            "buffer": skill.buffer,
            "available_users": [member.name for member in skill.available_members],
        }
        for skill in req.skill_statuses
    }
    return {
        "requirement_id": req.requirement_id,
        "requirement_name": req.name,
        "short_code": req.short_code,
        "html_color": req.html_color,
        "composite": req.composite,
        "order": req.order,
        "group_ids": list(req.group_ids),
        "task_ids": list(req.task_ids),
        "service_level": req.service_level,
        "warning_level": req.warning_level,
        "interval_start": req.interval_start,
        "interval_end": req.interval_end,
        "next_change": req.next_change,
        "available_count": len(req.available_members),
        "available_users": [member.name for member in req.available_members],
        "available_members": [asdict(member) for member in req.available_members],
        "skills": skills_payload,
        "unchecked_skills": unchecked_payload,
        "skills_by_code": skills_by_code,
    }


def skill_status_attributes(
    req: BrandweerroosterAvailabilityRequirement,
    skill: BrandweerroosterSkillStatus,
) -> dict[str, Any]:
    """Build Home Assistant state attributes for one requirement skill sensor."""
    return {
        "requirement_id": req.requirement_id,
        "requirement_name": req.name,
        "requirement_short_code": req.short_code,
        "service_level": req.service_level,
        "skill_id": skill.skill_id,
        "skill_name": skill.name,
        "short_code": skill.short_code,
        "icon_url": skill.icon_url,
        "level": skill.level,
        "minimum": skill.minimum,
        "buffer": skill.buffer,
        "assigned_count": skill.assigned_count,
        "available_count": skill.available_count,
        "available_users": [member.name for member in skill.available_members],
        "available_members": [asdict(member) for member in skill.available_members],
        "interval_start": req.interval_start,
        "interval_end": req.interval_end,
        "next_change": req.next_change,
    }
