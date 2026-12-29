# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Bundled automation blueprints installer with language localization."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import Event, callback
from homeassistant.util.yaml import dump as yaml_dump
from homeassistant.util.yaml import load_yaml

from .const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

BLUEPRINTS_SOURCE_DIR = Path(__file__).parent / "blueprints" / "automation"
BLUEPRINTS_TRANSLATIONS_DIR = Path(__file__).parent / "blueprints" / "translations"
SUPPORTED_BLUEPRINT_LANGUAGES = frozenset({"nl"})
BUNDLED_BLUEPRINTS: tuple[str, ...] = (
    "incident_turnout_routine.yaml",
    "actionable_incident_notification.yaml",
    "geofence_availability.yaml",
    "duty_reminder.yaml",
)


def resolve_blueprint_language(language: str | None) -> str:
    """Resolve Home Assistant's configured language to a supported blueprint locale."""
    if not language:
        return "en"
    normalized = language.strip().lower().replace("_", "-")
    base = normalized.split("-", maxsplit=1)[0]
    if base in SUPPORTED_BLUEPRINT_LANGUAGES:
        return base
    return "en"


def _load_blueprint_translations(language: str) -> dict[str, Any]:
    """Load the blueprint translation overlay JSON for the given normalized locale."""
    if language == "en":
        return {}
    path = BLUEPRINTS_TRANSLATIONS_DIR / f"{language}.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _apply_template_replacements(obj: Any, replacements: dict[str, str]) -> Any:
    """Recursively replace template fallback strings without mutating Input tags."""
    if isinstance(obj, str):
        updated = obj
        for source, target in replacements.items():
            updated = updated.replace(source, target)
        return updated
    if isinstance(obj, list):
        return [_apply_template_replacements(item, replacements) for item in obj]
    if isinstance(obj, dict):
        return {
            key: _apply_template_replacements(value, replacements)
            for key, value in obj.items()
        }
    return obj


def _translate_input_config(
    input_cfg: dict[str, Any],
    translation: dict[str, Any],
) -> dict[str, Any]:
    """Return a copy of one blueprint input config with localized text fields."""
    new_cfg = dict(input_cfg)
    for field in ("name", "description", "default"):
        if field in translation:
            new_cfg[field] = translation[field]

    option_translations = translation.get("options")
    selector_cfg = new_cfg.get("selector")
    select_cfg = selector_cfg.get("select") if isinstance(selector_cfg, dict) else None
    options = select_cfg.get("options") if isinstance(select_cfg, dict) else None
    if (
        isinstance(selector_cfg, dict)
        and isinstance(select_cfg, dict)
        and isinstance(option_translations, dict)
        and isinstance(options, list)
    ):
        new_options = [
            {**opt, "label": option_translations[opt["value"]]}
            if isinstance(opt, dict) and opt.get("value") in option_translations
            else opt
            for opt in options
        ]
        new_cfg["selector"] = {
            **selector_cfg,
            "select": {
                **select_cfg,
                "options": new_options,
            },
        }
    return new_cfg


def _apply_blueprint_translation(
    data: dict[str, Any],
    translation: dict[str, Any],
) -> dict[str, Any]:
    """Apply localized metadata, input labels, defaults, options, and fallbacks."""
    localized: dict[str, Any] = dict(data)
    blueprint_meta = dict(data.get("blueprint", {}))

    for field in ("name", "description"):
        if field in translation:
            blueprint_meta[field] = translation[field]

    input_translations = translation.get("inputs")
    raw_inputs = blueprint_meta.get("input")
    if isinstance(input_translations, dict) and isinstance(raw_inputs, dict):
        blueprint_meta["input"] = {
            key: _translate_input_config(cfg, tr)
            if isinstance(cfg, dict)
            and isinstance(tr := input_translations.get(key), dict)
            else cfg
            for key, cfg in raw_inputs.items()
        }

    replacements = translation.get("template_replacements")
    if isinstance(replacements, dict) and replacements:
        localized = _apply_template_replacements(localized, replacements)

    localized["blueprint"] = blueprint_meta
    return localized


def render_blueprint_yaml(filename: str, language: str = "en") -> str:
    """Render a bundled blueprint YAML localized for the requested HA language."""
    source_file = BLUEPRINTS_SOURCE_DIR / filename
    resolved_lang = resolve_blueprint_language(language)
    translations = _load_blueprint_translations(resolved_lang)
    blueprint_tr = translations.get(filename)
    if not isinstance(blueprint_tr, dict):
        return source_file.read_text(encoding="utf-8")

    raw_data = load_yaml(str(source_file))
    if not isinstance(raw_data, dict):
        return source_file.read_text(encoding="utf-8")

    localized = _apply_blueprint_translation(raw_data, blueprint_tr)
    return yaml_dump(localized)


def _sync_blueprints_dir(target_dir: Path, language: str = "en") -> int:
    """Copy localized bundled blueprint YAML files into HA's blueprints directory."""
    target_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for filename in BUNDLED_BLUEPRINTS:
        source_file = BLUEPRINTS_SOURCE_DIR / filename
        if not source_file.is_file():
            continue
        content = render_blueprint_yaml(filename, language)
        dest_file = target_dir / filename
        if dest_file.is_file() and dest_file.read_text(encoding="utf-8") == content:
            continue
        dest_file.write_text(content, encoding="utf-8")
        written += 1
    return written


async def _async_reset_automation_blueprint_cache(hass: HomeAssistant) -> None:
    """Reset HA's automation blueprint cache so updated translations load right away."""
    if "automation" not in hass.config.components:
        return
    from homeassistant.components.automation import (  # noqa: PLC0415
        async_get_blueprints,
    )

    await async_get_blueprints(hass).async_reset_cache()


async def async_install_blueprints(
    hass: HomeAssistant,
    *,
    force: bool = False,
) -> None:
    """Install bundled automation blueprints matching Home Assistant's language."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if "blueprints_lang_listener" not in domain_data:

        @callback
        def _handle_core_config_update(_event: Event) -> None:
            new_lang = resolve_blueprint_language(hass.config.language)
            if domain_data.get("blueprints_installed_language") != new_lang:
                hass.async_create_task(async_install_blueprints(hass))

        domain_data["blueprints_lang_listener"] = hass.bus.async_listen(
            EVENT_CORE_CONFIG_UPDATE,
            _handle_core_config_update,
        )

    lang = resolve_blueprint_language(hass.config.language)
    if not force and domain_data.get("blueprints_installed_language") == lang:
        return

    target_dir = Path(hass.config.path("blueprints", "automation", DOMAIN))
    try:
        written = await hass.async_add_executor_job(
            _sync_blueprints_dir,
            target_dir,
            lang,
        )
    except OSError as exception:
        LOGGER.warning(
            "Unable to install Brandweerrooster blueprints to %s: %s",
            target_dir,
            exception,
        )
        return

    domain_data["blueprints_installed"] = True
    domain_data["blueprints_installed_language"] = lang
    if written:
        await _async_reset_automation_blueprint_cache(hass)
        LOGGER.debug(
            "Installed/updated %s Brandweerrooster automation blueprint(s) (%s) in %s",
            written,
            lang,
            target_dir,
        )
