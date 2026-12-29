# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Frontend Lovelace card registration for Brandweerrooster."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components.frontend import (
    DATA_EXTRA_MODULE_URL,
    add_extra_js_url,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration

from .const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FRONTEND_URL_BASE = f"/{DOMAIN}"
CARD_FILENAME = "brandweerrooster-card.js"
CARD_URL_PATH = f"{FRONTEND_URL_BASE}/{CARD_FILENAME}"
CARD_FILE_PATH = Path(__file__).parent / "frontend" / CARD_FILENAME
_REGISTERED_KEY = "frontend_registered"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Register static path and Lovelace module URL for the Brandweerrooster card."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(_REGISTERED_KEY):
        return

    if hass.http is None or DATA_EXTRA_MODULE_URL not in hass.data:
        return

    if not await hass.async_add_executor_job(CARD_FILE_PATH.is_file):
        LOGGER.warning("Brandweerrooster card file missing at %s", CARD_FILE_PATH)
        return

    version = "1.0.0"
    with suppress(IntegrationNotLoaded, KeyError):
        integration = async_get_loaded_integration(hass, DOMAIN)
        if integration.version:
            version = str(integration.version)

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL_PATH,
                str(CARD_FILE_PATH),
                cache_headers=False,
            )
        ]
    )
    add_extra_js_url(hass, f"{CARD_URL_PATH}?v={version}")
    domain_data[_REGISTERED_KEY] = True
