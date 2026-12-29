# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Contract tests for translations, manifest, HACS metadata, and services.yaml."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from homeassistant.helpers import icon as icon_helper
from homeassistant.helpers import translation as translation_helper

from custom_components.brandweerrooster.const import (
    DOMAIN,
    SERVICE_GET_INCIDENT_STATS,
    SERVICE_PLAY_INCIDENT_TTS,
    SERVICE_RESPOND_TO_INCIDENT,
    SERVICE_SET_AVAILABILITY,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

ROOT = Path(__file__).resolve().parent.parent
COMPONENT_DIR = ROOT / "custom_components" / DOMAIN


def _collect_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    """Recursively collect dotted key paths from a nested mapping."""
    keys: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        keys.add(path)
        if isinstance(value, dict):
            keys.update(_collect_keys(value, path))
    return keys


def test_translation_key_parity() -> None:
    """strings.json, translations/en.json, and translations/nl.json share all keys."""
    strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    nl = json.loads(
        (COMPONENT_DIR / "translations" / "nl.json").read_text(encoding="utf-8")
    )

    strings_keys = _collect_keys(strings)
    assert _collect_keys(en) == strings_keys
    assert _collect_keys(nl) == strings_keys


def test_blueprint_translations_match_automation_files() -> None:
    """Dutch blueprint translations cover every YAML blueprint in automation/."""
    automation_dir = COMPONENT_DIR / "blueprints" / "automation"
    blueprint_files = {path.name for path in automation_dir.glob("*.yaml")}
    assert blueprint_files

    nl_path = COMPONENT_DIR / "blueprints" / "translations" / "nl.json"
    nl_data = json.loads(nl_path.read_text(encoding="utf-8"))
    assert isinstance(nl_data, dict)
    assert set(nl_data) == blueprint_files


def test_manifest_and_hacs_metadata() -> None:
    """manifest.json and hacs.json satisfy required repository invariants."""
    manifest = json.loads((COMPONENT_DIR / "manifest.json").read_text(encoding="utf-8"))
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))

    assert manifest["domain"] == DOMAIN
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "cloud_push"
    assert manifest["categories"]
    assert manifest["connectivity"] == ["cloud"]
    assert manifest["version"]
    assert hacs["homeassistant"]
    assert hacs["render_readme"] is True
    assert (COMPONENT_DIR / "py.typed").is_file()


def test_services_yaml_matches_registered_services() -> None:
    """services.yaml documents the exact set of integration services."""
    services = yaml.safe_load(
        (COMPONENT_DIR / "services.yaml").read_text(encoding="utf-8")
    )
    assert set(services) == {
        SERVICE_SET_AVAILABILITY,
        SERVICE_RESPOND_TO_INCIDENT,
        SERVICE_PLAY_INCIDENT_TTS,
        SERVICE_GET_INCIDENT_STATS,
    }


_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
_SINGLE_QUOTED_PLACEHOLDER_RE = re.compile(r"'\{[^}]+\}'")
_EXC_KEY_RE = re.compile(r'translation_domain=DOMAIN,\s*translation_key="([a-z0-9_]+)"')
_RAISE_ACTION_KEY_RE = re.compile(r'_raise_action_error\(\s*\w+,\s*"([a-z0-9_]+)"\s*\)')


def _collect_string_values(
    data: dict[str, Any], prefix: str = ""
) -> list[tuple[str, str]]:
    """Recursively collect dotted key paths and string values from a mapping."""
    items: list[tuple[str, str]] = []
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            items.extend(_collect_string_values(value, path))
        elif isinstance(value, str):
            items.append((path, value))
    return items


def test_translations_have_no_single_quoted_placeholders() -> None:
    """Reject placeholders wrapped in single quotes (Hassfest rule)."""
    for rel_path in (
        Path("strings.json"),
        Path("translations") / "en.json",
        Path("translations") / "nl.json",
    ):
        data = json.loads((COMPONENT_DIR / rel_path).read_text(encoding="utf-8"))
        offending = [
            f"{rel_path}:{path}: {value!r}"
            for path, value in _collect_string_values(data)
            if _SINGLE_QUOTED_PLACEHOLDER_RE.search(value)
        ]
        assert not offending, f"Single-quoted placeholders found: {offending}"


def test_exception_translations_and_placeholder_parity() -> None:
    """Every exception message exists in EN/NL with identical placeholder sets."""
    strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    nl = json.loads(
        (COMPONENT_DIR / "translations" / "nl.json").read_text(encoding="utf-8")
    )

    strings_exc = strings["exceptions"]
    en_exc = en["exceptions"]
    nl_exc = nl["exceptions"]
    assert set(strings_exc) == set(en_exc) == set(nl_exc)

    for key in strings_exc:
        en_msg = en_exc[key]["message"]
        nl_msg = nl_exc[key]["message"]
        assert isinstance(strings_exc[key]["message"], str)
        assert strings_exc[key]["message"].strip()
        assert en_msg.strip()
        assert nl_msg.strip()
        assert set(_PLACEHOLDER_RE.findall(en_msg)) == set(
            _PLACEHOLDER_RE.findall(nl_msg)
        ), f"Placeholder mismatch for exception '{key}'"

    # Every exception translation_key referenced in component code must exist
    referenced_keys: set[str] = set()
    for py_file in COMPONENT_DIR.glob("*.py"):
        source = py_file.read_text(encoding="utf-8")
        referenced_keys.update(_EXC_KEY_RE.findall(source))
        referenced_keys.update(_RAISE_ACTION_KEY_RE.findall(source))

    assert referenced_keys
    assert referenced_keys <= set(strings_exc), referenced_keys - set(strings_exc)


async def test_exception_messages_render_in_en_and_nl(hass: HomeAssistant) -> None:
    """Home Assistant resolves translated exception messages in English and Dutch."""
    en_msgs = await translation_helper.async_get_translations(
        hass, "en", "exceptions", {DOMAIN}
    )
    nl_msgs = await translation_helper.async_get_translations(
        hass, "nl", "exceptions", {DOMAIN}
    )

    en_key = f"component.{DOMAIN}.exceptions.no_tts_url_for_incident.message"
    assert en_msgs[en_key].format(incident_id="9001") == (
        "No text-to-speech URL is available for incident 9001."
    )
    assert nl_msgs[en_key].format(incident_id="9001") == (
        "Er is geen tekst-naar-spraak-URL beschikbaar voor melding 9001."
    )


def test_icons_json_matches_entities_and_services() -> None:
    """icons.json defines valid MDI icons for every entity and service."""
    icons = json.loads((COMPONENT_DIR / "icons.json").read_text(encoding="utf-8"))
    strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
    services = yaml.safe_load(
        (COMPONENT_DIR / "services.yaml").read_text(encoding="utf-8")
    )

    entity_icons = icons["entity"]
    entity_strings = strings["entity"]
    assert set(entity_icons) == set(entity_strings)

    for platform, entities in entity_strings.items():
        assert set(entity_icons[platform]) == set(entities)
        for key, spec in entity_icons[platform].items():
            default_icon = spec["default"]
            assert default_icon.startswith("mdi:"), f"{platform}.{key}"
            for state_val, state_icon in spec.get("state", {}).items():
                assert state_icon.startswith("mdi:"), f"{platform}.{key}.{state_val}"
                assert state_icon != default_icon, (
                    f"{platform}.{key}.{state_val} duplicates default icon"
                )

    service_icons = icons["services"]
    assert set(service_icons) == set(services)
    for service_name, spec in service_icons.items():
        assert spec["service"].startswith("mdi:"), service_name


async def test_icons_load_via_home_assistant(hass: HomeAssistant) -> None:
    """Home Assistant loads entity and service icons cleanly from icons.json."""
    entity_icons = await icon_helper.async_get_icons(hass, "entity", [DOMAIN])
    service_icons = await icon_helper.async_get_icons(hass, "services", [DOMAIN])

    domain_entities = entity_icons[DOMAIN]
    assert domain_entities["binary_sensor"]["active_alert"]["state"]["on"] == (
        "mdi:alarm-light"
    )
    assert domain_entities["sensor"]["availability"]["state"]["available"] == (
        "mdi:account-check"
    )
    assert (
        domain_entities["sensor"]["availability_requirement"]["state"]["below_required"]
        == "mdi:shield-alert"
    )
    assert (
        domain_entities["sensor"]["availability_requirement_skill"]["state"][
            "below_required"
        ]
        == "mdi:account-alert"
    )
    assert set(service_icons[DOMAIN]) == {
        SERVICE_SET_AVAILABILITY,
        SERVICE_RESPOND_TO_INCIDENT,
        SERVICE_PLAY_INCIDENT_TTS,
        SERVICE_GET_INCIDENT_STATS,
    }


def test_platforms_declare_parallel_updates() -> None:
    """Every entity platform declares an explicit PARALLEL_UPDATES constant."""
    import importlib  # noqa: PLC0415

    from custom_components.brandweerrooster import PLATFORMS  # noqa: PLC0415

    expected = {
        "binary_sensor": 0,
        "calendar": 0,
        "event": 0,
        "sensor": 0,
        "button": 1,
        "datetime": 1,
    }
    assert {str(platform) for platform in PLATFORMS} == set(expected)
    for platform_name, expected_value in expected.items():
        module = importlib.import_module(f"custom_components.{DOMAIN}.{platform_name}")
        assert expected_value == module.PARALLEL_UPDATES
