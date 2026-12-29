# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Tests for Brandweerrooster bundled automation blueprints and installer."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, EVENT_CORE_CONFIG_UPDATE
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.brandweerrooster.blueprints import (
    BLUEPRINTS_SOURCE_DIR,
    BLUEPRINTS_TRANSLATIONS_DIR,
    BUNDLED_BLUEPRINTS,
    async_install_blueprints,
    render_blueprint_yaml,
    resolve_blueprint_language,
)
from custom_components.brandweerrooster.const import (
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DOMAIN,
    EVENT_INCIDENT,
)

from .conftest import (
    SAMPLE_GROUPS,
    SAMPLE_INCIDENTS,
    SAMPLE_SCHEDULE,
    SINGLE_STATION_USER,
)

if TYPE_CHECKING:
    from pathlib import Path

    from homeassistant.core import HomeAssistant


def _create_mock_entry() -> MockConfigEntry:
    """Create a mock Brandweerrooster config entry."""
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
    """Configure mocked API client instance with happy-path responses."""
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
    client.async_get_tasks = AsyncMock(
        return_value=[{"id": 101, "name": "TS 4531", "alertable": True}]
    )
    client.async_get_standby_duty_functions = AsyncMock(return_value=[])
    client.async_get_availability_codes = AsyncMock(return_value=[])
    return client


async def _setup_integration_with_blueprints(
    hass: HomeAssistant,
    tmp_path: Path,
) -> tuple[MockConfigEntry, str, dict[str, str]]:
    """Set up integration with temporary blueprint dir and return device + entities."""
    entry = _create_mock_entry()
    entry.add_to_hass(hass)

    with (
        patch.object(hass.config, "config_dir", str(tmp_path)),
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

    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, entry.entry_id),
        entry.entry_id,
    )
    assert device is not None
    entity_map = {
        item.unique_id.removeprefix(f"{entry.entry_id}_"): item.entity_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }
    return entry, device.id, entity_map


def test_all_bundled_blueprints_pass_ha_schema() -> None:
    """Every bundled YAML file loads and passes AUTOMATION_BLUEPRINT_SCHEMA."""
    assert BLUEPRINTS_SOURCE_DIR.is_dir()
    assert len(BUNDLED_BLUEPRINTS) == 4

    for filename in BUNDLED_BLUEPRINTS:
        path = BLUEPRINTS_SOURCE_DIR / filename
        assert path.is_file(), f"Missing blueprint file: {filename}"
        raw = load_yaml(str(path))
        assert isinstance(raw, dict)
        blueprint = Blueprint(
            raw,
            expected_domain="automation",
            path=f"{DOMAIN}/{filename}",
            schema=AUTOMATION_BLUEPRINT_SCHEMA,
        )
        assert blueprint.domain == "automation"
        assert blueprint.name.startswith("Brandweerrooster")


async def test_async_install_blueprints_copies_updates_and_survives_oserror(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Installer copies bundled YAMLs, refreshes stale files, and survives errors."""
    with patch.object(hass.config, "config_dir", str(tmp_path)):
        await async_install_blueprints(hass)
        target_dir = tmp_path / "blueprints" / "automation" / DOMAIN
        for filename in BUNDLED_BLUEPRINTS:
            dest = target_dir / filename
            assert dest.is_file()
            assert dest.read_text(encoding="utf-8") == (
                BLUEPRINTS_SOURCE_DIR / filename
            ).read_text(encoding="utf-8")

        # Repeat call while flag is set is a fast no-op
        stale_file = target_dir / BUNDLED_BLUEPRINTS[0]
        stale_file.write_text("# stale\n", encoding="utf-8")
        await async_install_blueprints(hass)
        assert stale_file.read_text(encoding="utf-8") == "# stale\n"

        # Simulate next HA startup (language state cleared) -> refreshes modified file
        hass.data[DOMAIN].pop("blueprints_installed_language", None)
        await async_install_blueprints(hass)
        assert stale_file.read_text(encoding="utf-8") == (
            BLUEPRINTS_SOURCE_DIR / BUNDLED_BLUEPRINTS[0]
        ).read_text(encoding="utf-8")

        # OSError during installation warns without raising
        hass.data[DOMAIN].pop("blueprints_installed", None)
        hass.data[DOMAIN].pop("blueprints_installed_language", None)
        with patch(
            "custom_components.brandweerrooster.blueprints._sync_blueprints_dir",
            side_effect=OSError("read-only config"),
        ):
            await async_install_blueprints(hass)
        assert hass.data[DOMAIN].get("blueprints_installed") is not True


def test_dutch_blueprint_translations_complete_and_valid(tmp_path: Path) -> None:
    """Every blueprint, input, description, and option has valid Dutch translations."""
    assert resolve_blueprint_language("nl") == "nl"
    assert resolve_blueprint_language("nl-NL") == "nl"
    assert resolve_blueprint_language("nl_BE") == "nl"
    assert resolve_blueprint_language("en") == "en"
    assert resolve_blueprint_language("de-DE") == "en"
    assert resolve_blueprint_language(None) == "en"

    nl_path = BLUEPRINTS_TRANSLATIONS_DIR / "nl.json"
    nl_data = json.loads(nl_path.read_text(encoding="utf-8"))
    assert set(nl_data.keys()) == set(BUNDLED_BLUEPRINTS)

    for filename in BUNDLED_BLUEPRINTS:
        en_raw = load_yaml(str(BLUEPRINTS_SOURCE_DIR / filename))
        tr = nl_data[filename]
        assert tr.get("name")
        assert tr.get("description")

        en_inputs = en_raw["blueprint"]["input"]
        tr_inputs = tr["inputs"]
        assert set(tr_inputs.keys()) == set(en_inputs.keys())

        for key, en_cfg in en_inputs.items():
            tr_cfg = tr_inputs[key]
            assert tr_cfg.get("name"), f"{filename}:{key} missing Dutch name"
            if "description" in en_cfg:
                assert tr_cfg.get("description"), (
                    f"{filename}:{key} missing Dutch description"
                )
            options = (en_cfg.get("selector") or {}).get("select", {}).get("options")
            if options:
                en_values = {opt["value"] for opt in options}
                assert set(tr_cfg.get("options", {}).keys()) == en_values

        rendered_nl = render_blueprint_yaml(filename, "nl")
        rendered_path = tmp_path / filename
        rendered_path.write_text(rendered_nl, encoding="utf-8")
        nl_raw = load_yaml(str(rendered_path))
        nl_bp = Blueprint(
            nl_raw,
            expected_domain="automation",
            path=f"{DOMAIN}/{filename}",
            schema=AUTOMATION_BLUEPRINT_SCHEMA,
        )
        assert nl_bp.name == tr["name"]
        assert nl_bp.metadata["description"] == tr["description"]
        assert set(nl_bp.inputs.keys()) == set(en_inputs.keys())


async def test_blueprint_language_switches_on_core_config_update(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Changing hass.config.language re-syncs blueprints between Dutch and English."""
    target_dir = tmp_path / "blueprints" / "automation" / DOMAIN
    hass.config.language = "nl-NL"

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        await async_install_blueprints(hass)
        nl_raw = load_yaml(str(target_dir / "incident_turnout_routine.yaml"))
        assert "Uitrukroutine" in nl_raw["blueprint"]["name"]

        hass.config.language = "en"
        hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE)
        await hass.async_block_till_done()
        en_raw = load_yaml(str(target_dir / "incident_turnout_routine.yaml"))
        assert "Incident Turnout Routine" in en_raw["blueprint"]["name"]

        hass.config.language = "nl"
        hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE)
        await hass.async_block_till_done()
        nl_raw_again = load_yaml(str(target_dir / "incident_turnout_routine.yaml"))
        assert "Uitrukroutine" in nl_raw_again["blueprint"]["name"]


async def test_dutch_actionable_notification_uses_dutch_defaults(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """With HA language set to Dutch, default button labels are Dutch end-to-end."""
    hass.config.language = "nl"
    entry, device_id, _ = await _setup_integration_with_blueprints(hass, tmp_path)

    notify_calls = async_mock_service(hass, "notify", "mobile_app_nl_phone")
    respond_calls = async_mock_service(hass, DOMAIN, "respond_to_incident")

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Test NL Actionable Notification",
                    "use_blueprint": {
                        "path": f"{DOMAIN}/actionable_incident_notification.yaml",
                        "input": {
                            "station_device": device_id,
                            "notify_action": "notify.mobile_app_nl_phone",
                        },
                    },
                }
            },
        )
        await hass.async_block_till_done()

    hass.bus.async_fire(
        EVENT_INCIDENT,
        {
            "entry_id": entry.entry_id,
            "group_id": 10,
            "station_name": "Kazerne Centrum",
            "incident_id": 9300,
            "prio": "prio1",
        },
    )
    for _ in range(50):
        if notify_calls:
            break
        await asyncio.sleep(0.01)

    assert len(notify_calls) == 1
    assert notify_calls[0].data["message"] == "Melding"
    sent_actions = notify_calls[0].data["data"]["actions"]
    assert sent_actions[0]["title"] == "Opkomst bevestigen"
    assert sent_actions[1]["title"] == "Weigeren"

    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": "BRANDWEERROOSTER_CONFIRM_9300"},
    )
    await hass.async_block_till_done()
    assert len(respond_calls) == 1
    assert respond_calls[0].data["status"] == "acknowledged"


async def test_turnout_routine_blueprint_filters_and_actions(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Turnout blueprint filters priority/task and triggers lights + TTS."""
    entry, device_id, _ = await _setup_integration_with_blueprints(hass, tmp_path)

    light_calls = async_mock_service(hass, "light", "turn_on")
    tts_calls = async_mock_service(hass, DOMAIN, "play_incident_tts")

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Test Turnout Routine",
                    "use_blueprint": {
                        "path": f"{DOMAIN}/incident_turnout_routine.yaml",
                        "input": {
                            "station_device": device_id,
                            "priority_filter": ["prio1"],
                            "task_filter": "TS 4531",
                            "turnout_lights": ["light.hallway"],
                            "light_brightness_pct": 85,
                            "tts_media_players": ["media_player.speaker"],
                            "tts_announce": True,
                        },
                    },
                }
            },
        )
        await hass.async_block_till_done()

    base_event: dict[str, Any] = {
        "entry_id": entry.entry_id,
        "group_id": 10,
        "station_name": "Kazerne Centrum",
        "incident_id": 9100,
        "prio": "prio1",
        "task_ids": [101],
        "task_names": ["TS 4531"],
        "message_to_speech_url": "https://www.brandweerrooster.nl/tts/9100.mp3",
    }

    # Non-matching priority -> ignored
    hass.bus.async_fire(EVENT_INCIDENT, {**base_event, "prio": "prio2"})
    await hass.async_block_till_done()
    assert len(light_calls) == 0
    assert len(tts_calls) == 0

    # Non-matching vehicle/task -> ignored
    hass.bus.async_fire(EVENT_INCIDENT, {**base_event, "task_names": ["HV 4571"]})
    await hass.async_block_till_done()
    assert len(light_calls) == 0

    # Matching alert -> light.turn_on + play_incident_tts called
    hass.bus.async_fire(EVENT_INCIDENT, base_event)
    await hass.async_block_till_done()
    assert len(light_calls) == 1
    assert light_calls[0].data["entity_id"] == ["light.hallway"]
    assert light_calls[0].data["brightness_pct"] == 85
    assert len(tts_calls) == 1
    assert tts_calls[0].data["config_entry_id"] == entry.entry_id
    assert tts_calls[0].data["incident_id"] == 9100
    assert tts_calls[0].data["entity_id"] == ["media_player.speaker"]


async def test_actionable_notification_blueprint_round_trip(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Actionable notification blueprint sends mobile actions and forwards response."""
    entry, device_id, _ = await _setup_integration_with_blueprints(hass, tmp_path)

    notify_calls = async_mock_service(hass, "notify", "mobile_app_test_phone")
    respond_calls = async_mock_service(hass, DOMAIN, "respond_to_incident")

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Test Actionable Notification",
                    "use_blueprint": {
                        "path": f"{DOMAIN}/actionable_incident_notification.yaml",
                        "input": {
                            "station_device": device_id,
                            "notify_action": "notify.mobile_app_test_phone",
                            "confirm_label": "Opkomst bevestigen",
                            "decline_label": "Weigeren",
                        },
                    },
                }
            },
        )
        await hass.async_block_till_done()

    hass.bus.async_fire(
        EVENT_INCIDENT,
        {
            "entry_id": entry.entry_id,
            "group_id": 10,
            "station_name": "Kazerne Centrum",
            "incident_id": 9200,
            "prio": "prio1",
            "body": "P 1 Brand woning",
            "formatted_address": "Hoofdstraat 1, Weesp",
            "maps_url": "https://www.google.com/maps/search/?api=1&query=52.3,5.0",
        },
    )
    # Do not call async_block_till_done() yet because wait_for_trigger is waiting
    # up to 10 minutes for mobile_app_notification_action.
    for _ in range(50):
        if notify_calls:
            break
        await asyncio.sleep(0.01)

    assert len(notify_calls) == 1
    sent_actions = notify_calls[0].data["data"]["actions"]
    assert sent_actions[0] == {
        "action": "BRANDWEERROOSTER_CONFIRM_9200",
        "title": "Opkomst bevestigen",
    }
    assert sent_actions[1] == {
        "action": "BRANDWEERROOSTER_DECLINE_9200",
        "title": "Weigeren",
    }

    # Simulate firefighter tapping "Opkomst bevestigen" on phone notification
    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": "BRANDWEERROOSTER_CONFIRM_9200"},
    )
    await hass.async_block_till_done()

    assert len(respond_calls) == 1
    assert respond_calls[0].data == {
        "config_entry_id": entry.entry_id,
        "incident_id": 9200,
        "status": "acknowledged",
        "channel": "smartphone_app",
    }


async def test_geofence_availability_blueprint(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Geofence blueprint triggers unavailable when moving outside station radius."""
    entry, _, entity_map = await _setup_integration_with_blueprints(hass, tmp_path)

    # Start person inside station radius
    hass.states.async_set(
        "person.firefighter",
        "home",
        {"latitude": 52.3026, "longitude": 5.0448},
    )
    set_avail_calls = async_mock_service(hass, DOMAIN, "set_availability")

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Test Geofence Availability",
                    "use_blueprint": {
                        "path": f"{DOMAIN}/geofence_availability.yaml",
                        "input": {
                            "config_entry_id": entry.entry_id,
                            "person_entity": "person.firefighter",
                            "station_location_sensor": entity_map["station_location"],
                            "max_distance_km": 5.0,
                            "leave_delay_minutes": 0,
                            "return_delay_minutes": 0,
                            "unavailable_duration_hours": 6,
                        },
                    },
                }
            },
        )
        await hass.async_block_till_done()

    # Move firefighter > 20 km away (Utrecht) -> triggers left_area
    hass.states.async_set(
        "person.firefighter",
        "not_home",
        {"latitude": 52.0907, "longitude": 5.1214},
    )
    await hass.async_block_till_done()

    assert len(set_avail_calls) == 1
    assert set_avail_calls[0].data == {
        "config_entry_id": entry.entry_id,
        "available": "unavailable",
        "duration": {"hours": 6},
        "comments": "Auto-geofence (Home Assistant)",
        "channel": "geofencing",
    }

    # Return firefighter near station -> triggers returned_area and clears exception
    hass.states.async_set(
        "person.firefighter",
        "home",
        {"latitude": 52.3028, "longitude": 5.0450},
    )
    await hass.async_block_till_done()

    assert len(set_avail_calls) == 2
    assert set_avail_calls[1].data["available"] == "clear"
    assert set_avail_calls[1].data["channel"] == "geofencing"


async def test_duty_reminder_blueprint_substitutes_and_loads(
    hass: HomeAssistant,
    tmp_path: Path,
) -> None:
    """Duty reminder blueprint validates inputs and registers calendar automation."""
    _, _, entity_map = await _setup_integration_with_blueprints(hass, tmp_path)

    raw = load_yaml(str(BLUEPRINTS_SOURCE_DIR / "duty_reminder.yaml"))
    blueprint = Blueprint(
        raw,
        expected_domain="automation",
        path=f"{DOMAIN}/duty_reminder.yaml",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    inputs = BlueprintInputs(
        blueprint,
        {
            "use_blueprint": {
                "path": f"{DOMAIN}/duty_reminder.yaml",
                "input": {
                    "duties_calendar": entity_map["duties"],
                    "reminder_offset": "-00:30:00",
                    "notify_action": "notify.mobile_app_test_phone",
                    "reminder_title": "Dienst begint bijna",
                },
            }
        },
    )
    inputs.validate()
    substituted = inputs.async_substitute()
    assert substituted["triggers"][0]["entity_id"] == entity_map["duties"]
    assert substituted["triggers"][0]["offset"] == "-00:30:00"

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Test Duty Reminder",
                    "use_blueprint": {
                        "path": f"{DOMAIN}/duty_reminder.yaml",
                        "input": {
                            "duties_calendar": entity_map["duties"],
                            "reminder_offset": "-00:30:00",
                            "notify_action": "notify.mobile_app_test_phone",
                        },
                    },
                }
            },
        )
        await hass.async_block_till_done()

    auto_states = hass.states.async_all("automation")
    assert len(auto_states) == 1
    assert auto_states[0].state == "on"
    assert (datetime.now(UTC) - auto_states[0].last_updated) < timedelta(minutes=5)

    # Detach CalendarEventListener interval timer cleanly before teardown
    await hass.services.async_call(
        "automation",
        "turn_off",
        {"entity_id": auto_states[0].entity_id},
        blocking=True,
    )
    await hass.async_block_till_done()


async def test_blueprint_helper_edge_cases(hass: HomeAssistant, tmp_path: Path) -> None:
    """Blueprint helpers handle missing translation files, non-dict YAML, and cache."""
    from custom_components.brandweerrooster.blueprints import (  # noqa: PLC0415
        _async_reset_automation_blueprint_cache,
        _load_blueprint_translations,
        render_blueprint_yaml,
    )

    assert _load_blueprint_translations("zz") == {}

    fake_dir = tmp_path / "src"
    fake_dir.mkdir()
    (fake_dir / "list.yaml").write_text("- item1\n- item2\n", encoding="utf-8")
    with patch(
        "custom_components.brandweerrooster.blueprints.BLUEPRINTS_SOURCE_DIR",
        fake_dir,
    ):
        assert render_blueprint_yaml("list.yaml", "en") == "- item1\n- item2\n"

    mock_blueprints = MagicMock()
    mock_blueprints.async_reset_cache = AsyncMock()
    hass.config.components.add("automation")
    with patch(
        "homeassistant.components.automation.async_get_blueprints",
        return_value=mock_blueprints,
    ):
        await _async_reset_automation_blueprint_cache(hass)
    mock_blueprints.async_reset_cache.assert_awaited_once()
    hass.config.components.remove("automation")
