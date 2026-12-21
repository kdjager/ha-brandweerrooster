# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Contract tests for translations, manifest, HACS metadata, and services.yaml."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from custom_components.brandweerrooster.const import (
    DOMAIN,
    SERVICE_GET_INCIDENT_STATS,
    SERVICE_PLAY_INCIDENT_TTS,
    SERVICE_RESPOND_TO_INCIDENT,
    SERVICE_SET_AVAILABILITY,
)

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
