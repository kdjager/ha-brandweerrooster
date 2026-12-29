# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Custom types for Brandweerrooster."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.loader import Integration

    from .api import BrandweerroosterApiClient
    from .coordinator import BrandweerroosterDataUpdateCoordinator
    from .websocket import BrandweerroosterIncidentWebsocket


type BrandweerroosterConfigEntry = ConfigEntry[BrandweerroosterData]


@dataclass(frozen=True, slots=True)
class BrandweerroosterTask:
    """Normalized Brandweerrooster task (vehicle/callout role)."""

    task_id: int
    name: str
    description: str | None = None
    alertable: bool | None = None
    order: int | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterDutyFunction:
    """Normalized Brandweerrooster standby duty function."""

    function_id: int
    name: str
    short_code: str | None = None
    active: bool | None = None
    display_order: int | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterAvailabilityCode:
    """Normalized Brandweerrooster availability code."""

    code_id: int
    name: str
    short_code: str | None = None
    description: str | None = None
    html_color: str | None = None
    available_for_crewing: bool | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterSkill:
    """Normalized Brandweerrooster skill/competency."""

    skill_id: int
    name: str
    short_code: str | None = None
    description: str | None = None
    order: int | None = None
    icon_url: str | None = None
    icon_dark_url: str | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterAvailableMember:
    """Normalized available crew member entry."""

    name: str
    membership_id: int | None = None
    user_id: int | None = None
    assigned: bool | None = None
    standby: bool | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterSkillStatus:
    """Normalized skill staffing status within an availability requirement interval."""

    skill_id: int
    name: str
    short_code: str | None = None
    icon_url: str | None = None
    level: str | None = None
    minimum: int = 0
    buffer: int = 0
    assigned_count: int = 0
    available_count: int = 0
    available_members: list[BrandweerroosterAvailableMember] = field(
        default_factory=list
    )
    checked: bool = True


@dataclass(frozen=True, slots=True)
class BrandweerroosterAvailabilityRequirement:
    """Normalized station availability requirement (appliance/crewing status)."""

    requirement_id: int
    name: str
    short_code: str | None = None
    html_color: str | None = None
    composite: bool = False
    order: int | None = None
    group_ids: list[int] = field(default_factory=list)
    task_ids: list[int] = field(default_factory=list)
    service_level: str | None = None
    warning_level: str | None = None
    interval_start: str | None = None
    interval_end: str | None = None
    next_change: str | None = None
    available_members: list[BrandweerroosterAvailableMember] = field(
        default_factory=list
    )
    skill_statuses: list[BrandweerroosterSkillStatus] = field(default_factory=list)
    unchecked_skill_statuses: list[BrandweerroosterSkillStatus] = field(
        default_factory=list
    )


@dataclass(frozen=True, slots=True)
class BrandweerroosterAvailability:
    """Normalized current availability snapshot derived from combined_schedule."""

    state: str | None
    interval: dict[str, Any] | None = None
    start_time: str | None = None
    end_time: str | None = None
    schedule_type: str | None = None
    standby_duty: bool | None = None
    assigned_function_ids: list[int] | None = None
    next_change: str | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterIncident:
    """Normalized Brandweerrooster incident alert payload."""

    incident_id: int
    incident_type: str
    body: str | None = None
    description: str | None = None
    state: str | None = None
    prio: str | None = None
    created_at: str | None = None
    start_time: str | None = None
    location: str | None = None
    formatted_address: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    street_name: str | None = None
    house_number: str | None = None
    postcode: str | None = None
    city: str | None = None
    address_state: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    maps_url: str | None = None
    distance_from_station_km: float | None = None
    groups: list[int] = field(default_factory=list)
    task_ids: list[int] = field(default_factory=list)
    task_names: list[str] = field(default_factory=list)
    radio_channels: list[str] = field(default_factory=list)
    message_to_speech_url: str | None = None
    alert_tone_url: str | None = None
    tts_repeat_count: int | None = None
    can_respond_until: str | None = None
    external_id: str | None = None
    backup_alert: bool | None = None
    my_response_status: str | None = None
    user_was_alerted: bool = False
    alerted_at: str | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterAnnouncementAttachment:
    """Normalized attachment linked to an announcement."""

    file_name: str
    url: str


@dataclass(frozen=True, slots=True)
class BrandweerroosterAnnouncementPollAnswer:
    """Normalized poll answer with aggregate vote count (no voter PII)."""

    answer_id: int | None
    answer: str
    votes: int


@dataclass(frozen=True, slots=True)
class BrandweerroosterAnnouncementPoll:
    """Normalized poll embedded in an announcement."""

    poll_id: int | None
    subject: str | None
    total_votes: int
    answers: list[BrandweerroosterAnnouncementPollAnswer] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class BrandweerroosterAnnouncement:
    """Normalized station announcement from GET /announcements."""

    announcement_id: int
    subject: str | None = None
    content: str | None = None
    creator_name: str | None = None
    creator_photo_url: str | None = None
    created_at: str | None = None
    publish_from: str | None = None
    publish_until: str | None = None
    system_announcement: bool = False
    group_ids: list[int] = field(default_factory=list)
    attachments: list[BrandweerroosterAnnouncementAttachment] = field(
        default_factory=list
    )
    poll: BrandweerroosterAnnouncementPoll | None = None


@dataclass(frozen=True, slots=True)
class BrandweerroosterCoordinatorData:
    """Typed data snapshot managed by BrandweerroosterDataUpdateCoordinator."""

    user: dict[str, Any]
    groups: list[dict[str, Any]]
    station: dict[str, Any] | None
    schedule: list[dict[str, Any]]
    incidents: list[dict[str, Any]]
    availability: BrandweerroosterAvailability
    latest_incident: BrandweerroosterIncident | None = None
    station_group_ids: frozenset[int] = field(default_factory=frozenset)
    tasks: dict[int, BrandweerroosterTask] = field(default_factory=dict)
    duty_functions: dict[int, BrandweerroosterDutyFunction] = field(
        default_factory=dict
    )
    availability_codes: dict[int, BrandweerroosterAvailabilityCode] = field(
        default_factory=dict
    )
    skills: dict[int, BrandweerroosterSkill] = field(default_factory=dict)
    availability_requirements: dict[int, BrandweerroosterAvailabilityRequirement] = (
        field(default_factory=dict)
    )
    availability_requirements_synced: bool = False
    synced_requirement_schedule_ids: frozenset[int] = field(default_factory=frozenset)
    announcements: list[BrandweerroosterAnnouncement] = field(default_factory=list)


@dataclass
class BrandweerroosterData:
    """Data for the Brandweerrooster integration."""

    client: BrandweerroosterApiClient
    coordinator: BrandweerroosterDataUpdateCoordinator
    integration: Integration
    websocket: BrandweerroosterIncidentWebsocket | None = None
