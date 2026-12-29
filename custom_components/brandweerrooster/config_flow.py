# Copyright (c) 2026 Brandweerrooster
# SPDX-License-Identifier: MIT

"""Config flow for Brandweerrooster."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    BrandweerroosterApiClient,
    BrandweerroosterApiClientAuthenticationError,
    BrandweerroosterApiClientCommunicationError,
    BrandweerroosterApiClientError,
)
from .const import (
    ALERT_FILTER_OPTIONS,
    CONF_ALERT_FILTER,
    CONF_GROUP_ID,
    CONF_MEMBERSHIP_ID,
    CONF_STATION_NAME,
    CONF_USER_ID,
    DEFAULT_ALERT_FILTER,
    DEFAULT_HOST,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DOMAIN,
    HOST_BRANDWEERROOSTER,
    HOST_FIRESERVICEROTA,
    LOGGER,
    MAX_SCAN_INTERVAL_MINUTES,
    MIN_SCAN_INTERVAL_MINUTES,
    normalize_host,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


def _parse_user_id(user_data: dict[str, Any]) -> int | None:
    """Extract and validate the integer user ID from the profile response."""
    raw_user_id = user_data.get("id")
    if raw_user_id is None:
        LOGGER.error("User profile response did not contain an 'id' field")
        return None
    try:
        return int(raw_user_id)
    except TypeError, ValueError:
        LOGGER.error("Invalid user ID in profile response: %r", raw_user_id)
        return None


def _parse_iso_datetime(raw: Any) -> datetime | None:
    """Parse an ISO-8601 date or datetime string into a timezone-aware UTC datetime."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _is_active_membership(membership: dict[str, Any], now: datetime) -> bool:
    """Return True if the membership is currently active."""
    if str(membership.get("status", "")).lower() != "active":
        return False

    active_until_raw = membership.get("active_until")
    if active_until_raw:
        active_until = _parse_iso_datetime(active_until_raw)
        if active_until is None or active_until <= now:
            return False

    active_from_raw = membership.get("active_from")
    if active_from_raw:
        active_from = _parse_iso_datetime(active_from_raw)
        if active_from is not None and active_from > now:
            return False

    return True


def _format_station_label(group: dict[str, Any] | None, group_id: int) -> str:
    """Build a human-readable station label using only the station name."""
    if not group:
        return f"Station {group_id}"
    raw_name = group.get("name")
    name = str(raw_name).strip() if raw_name is not None else ""
    return name or f"Station {group_id}"


def _build_station_options(
    memberships: list[dict[str, Any]],
    groups: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Resolve currently active station and team memberships to unique stations."""
    now = datetime.now(UTC)
    groups_by_id: dict[int, dict[str, Any]] = {}
    for group in groups:
        raw_id = group.get("id")
        if raw_id is None:
            continue
        try:
            groups_by_id[int(raw_id)] = group
        except TypeError, ValueError:
            continue

    stations_by_id: dict[int, dict[str, Any]] = {}

    for membership in memberships:
        if not isinstance(membership, dict) or not _is_active_membership(
            membership, now
        ):
            continue

        try:
            membership_id = int(membership["id"])
            group_id = int(membership["group_id"])
        except KeyError, TypeError, ValueError:
            continue

        member_group = groups_by_id.get(group_id)
        is_team = bool(member_group and member_group.get("type") == "team")
        station_group: dict[str, Any] | None

        if is_team and member_group is not None:
            parent_id_raw = member_group.get("parent_group_id")
            try:
                station_id = (
                    int(parent_id_raw) if parent_id_raw is not None else group_id
                )
            except TypeError, ValueError:
                station_id = group_id
            station_group = groups_by_id.get(station_id, member_group)
            is_direct_station = False
        else:
            station_id = group_id
            station_group = member_group
            is_direct_station = True

        existing = stations_by_id.get(station_id)
        if existing is None or (is_direct_station and not existing["is_direct"]):
            stations_by_id[station_id] = {
                "membership_id": membership_id,
                "group_id": station_id,
                "label": _format_station_label(station_group, station_id),
                "is_direct": is_direct_station,
            }

    valid_stations = sorted(
        stations_by_id.values(),
        key=lambda item: str(item["label"]).lower(),
    )
    return {
        str(entry["group_id"]): {
            "membership_id": entry["membership_id"],
            "group_id": entry["group_id"],
            "label": entry["label"],
        }
        for entry in valid_stations
    }


def _build_unique_id(host: str, user_id: int, group_id: int) -> str:
    """Build a config entry unique ID, preserving legacy Brandweerrooster IDs."""
    normalized = normalize_host(host)
    if normalized == DEFAULT_HOST:
        return f"{user_id}_{group_id}"
    return f"{normalized}_{user_id}_{group_id}"


def _credentials_schema(
    default_username: str | None = None,
    default_host: str = DEFAULT_HOST,
    *,
    include_host: bool = True,
) -> vol.Schema:
    """Build the service host and username/password form schema."""
    username_default: Any = (
        default_username if default_username is not None else vol.UNDEFINED
    )
    fields: dict[Any, Any] = {}
    if include_host:
        fields[vol.Required(CONF_HOST, default=normalize_host(default_host))] = (
            selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(
                            value=HOST_BRANDWEERROOSTER,
                            label=f"Brandweerrooster ({HOST_BRANDWEERROOSTER})",
                        ),
                        selector.SelectOptionDict(
                            value=HOST_FIRESERVICEROTA,
                            label=f"FireServiceRota ({HOST_FIRESERVICEROTA})",
                        ),
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                ),
            )
        )
    fields[vol.Required(CONF_USERNAME, default=username_default)] = (
        selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.EMAIL,
            ),
        )
    )
    fields[vol.Required(CONF_PASSWORD)] = selector.TextSelector(
        selector.TextSelectorConfig(
            type=selector.TextSelectorType.PASSWORD,
        ),
    )
    return vol.Schema(fields)


def _station_schema(
    stations: dict[str, dict[str, Any]],
    default_group_id: str | None = None,
) -> vol.Schema:
    """Build the station selection form schema."""
    options = [
        selector.SelectOptionDict(
            value=group_key,
            label=details["label"],
        )
        for group_key, details in stations.items()
    ]
    key_default: Any = (
        default_group_id
        if default_group_id is not None and default_group_id in stations
        else vol.UNDEFINED
    )
    return vol.Schema(
        {
            vol.Required(
                CONF_GROUP_ID,
                default=key_default,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=options,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                ),
            ),
        },
    )


class BrandweerroosterFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Brandweerrooster."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,  # noqa: ARG004
    ) -> BrandweerroosterOptionsFlowHandler:
        """Return the options flow handler."""
        return BrandweerroosterOptionsFlowHandler()

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._host: str = DEFAULT_HOST
        self._username: str = ""
        self._password: str = ""
        self._user_id: int = 0
        self._stations: dict[str, dict[str, Any]] = {}

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial credentials step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = normalize_host(user_input.get(CONF_HOST, DEFAULT_HOST))
            username = user_input[CONF_USERNAME].strip()
            password = user_input[CONF_PASSWORD]
            errors = await self._async_authenticate_and_load_stations(
                username=username,
                password=password,
                host=host,
            )
            if not errors:
                if len(self._stations) == 1:
                    only_station = next(iter(self._stations.values()))
                    return await self._async_create_station_entry(only_station)
                return await self.async_step_select_membership()

        default_username = (
            user_input.get(CONF_USERNAME) if user_input is not None else None
        )
        default_host = (
            normalize_host(user_input.get(CONF_HOST, DEFAULT_HOST))
            if user_input is not None
            else DEFAULT_HOST
        )
        return self.async_show_form(
            step_id="user",
            data_schema=_credentials_schema(  # type: ignore[arg-type]
                default_username,
                default_host=default_host,
            ),
            errors=errors,
        )

    async def async_step_select_membership(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Let the user choose which active station to configure."""
        if user_input is not None:
            selected_key = str(user_input[CONF_GROUP_ID])
            selected = self._stations[selected_key]
            return await self._async_create_station_entry(selected)

        return self.async_show_form(
            step_id="select_membership",
            data_schema=_station_schema(self._stations),  # type: ignore[arg-type]
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, Any],  # noqa: ARG002
    ) -> config_entries.ConfigFlowResult:
        """Handle re-authentication when credentials are no longer valid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Confirm updated credentials during re-authentication."""
        reauth_entry = self._get_reauth_entry()
        entry_host = normalize_host(reauth_entry.data.get(CONF_HOST))
        errors: dict[str, str] = {}

        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            password = user_input[CONF_PASSWORD]
            errors = await self._async_authenticate_and_load_stations(
                username=username,
                password=password,
                host=entry_host,
            )
            if not errors:
                configured_group_id = int(reauth_entry.data[CONF_GROUP_ID])
                expected_unique_id = _build_unique_id(
                    entry_host,
                    self._user_id,
                    configured_group_id,
                )
                await self.async_set_unique_id(expected_unique_id)
                self._abort_if_unique_id_mismatch(reason="wrong_account")

                station = self._stations.get(str(configured_group_id))
                if station is None:
                    errors["base"] = "no_memberships"
                else:
                    return self.async_update_reload_and_abort(
                        reauth_entry,
                        title=str(station["label"]),
                        data_updates=self._build_entry_data(station),
                    )

        default_username = (
            user_input[CONF_USERNAME]
            if user_input is not None
            else reauth_entry.data.get(CONF_USERNAME)
        )
        station_name = str(
            reauth_entry.data.get(CONF_STATION_NAME) or reauth_entry.title
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            description_placeholders={"station_name": station_name},
            data_schema=_credentials_schema(  # type: ignore[arg-type]
                default_username,
                default_host=entry_host,
                include_host=False,
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle reconfiguration of credentials and/or station."""
        reconfigure_entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = normalize_host(
                user_input.get(CONF_HOST, reconfigure_entry.data.get(CONF_HOST))
            )
            username = user_input[CONF_USERNAME].strip()
            password = user_input[CONF_PASSWORD]
            errors = await self._async_authenticate_and_load_stations(
                username=username,
                password=password,
                host=host,
            )
            if not errors:
                if len(self._stations) == 1:
                    only_station = next(iter(self._stations.values()))
                    return await self._async_update_reconfigure_entry(
                        reconfigure_entry,
                        only_station,
                    )
                return await self.async_step_reconfigure_membership()

        default_username = (
            user_input[CONF_USERNAME]
            if user_input is not None
            else reconfigure_entry.data.get(CONF_USERNAME)
        )
        default_host = (
            normalize_host(user_input.get(CONF_HOST))
            if user_input is not None and user_input.get(CONF_HOST)
            else normalize_host(reconfigure_entry.data.get(CONF_HOST))
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_credentials_schema(  # type: ignore[arg-type]
                default_username,
                default_host=default_host,
                include_host=True,
            ),
            errors=errors,
        )

    async def async_step_reconfigure_membership(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Let the user choose a station during reconfiguration."""
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            selected_key = str(user_input[CONF_GROUP_ID])
            selected = self._stations[selected_key]
            return await self._async_update_reconfigure_entry(
                reconfigure_entry,
                selected,
            )

        current_group_id = str(reconfigure_entry.data.get(CONF_GROUP_ID, ""))
        return self.async_show_form(
            step_id="reconfigure_membership",
            data_schema=_station_schema(  # type: ignore[arg-type]
                self._stations,
                default_group_id=current_group_id,
            ),
        )

    async def _async_authenticate_and_load_stations(
        self,
        username: str,
        password: str,
        host: str = DEFAULT_HOST,
    ) -> dict[str, str]:
        """Validate credentials and populate active stations, returning any errors."""
        normalized_host = normalize_host(host)
        try:
            user_data, groups = await self._fetch_account_details(
                username=username,
                password=password,
                host=normalized_host,
            )
        except BrandweerroosterApiClientAuthenticationError as exception:
            LOGGER.warning("Authentication failed: %s", exception)
            return {"base": "invalid_auth"}
        except BrandweerroosterApiClientCommunicationError as exception:
            LOGGER.error("Connection error: %s", exception)
            return {"base": "cannot_connect"}
        except BrandweerroosterApiClientError as exception:
            LOGGER.exception("Unexpected API error: %s", exception)
            return {"base": "unknown"}

        user_id = _parse_user_id(user_data)
        if user_id is None:
            return {"base": "unknown"}

        memberships = user_data.get("memberships", [])
        if not isinstance(memberships, list):
            memberships = []

        stations = _build_station_options(memberships, groups)
        if not stations:
            return {"base": "no_memberships"}

        self._host = normalized_host
        self._username = username
        self._password = password
        self._user_id = user_id
        self._stations = stations
        return {}

    def _build_entry_data(self, station: dict[str, Any]) -> dict[str, Any]:
        """Build the config entry data payload for a chosen station."""
        return {
            CONF_HOST: self._host,
            CONF_USERNAME: self._username,
            CONF_PASSWORD: self._password,
            CONF_USER_ID: self._user_id,
            CONF_MEMBERSHIP_ID: int(station["membership_id"]),
            CONF_GROUP_ID: int(station["group_id"]),
            CONF_STATION_NAME: str(station["label"]),
        }

    async def _async_create_station_entry(
        self,
        station: dict[str, Any],
    ) -> config_entries.ConfigFlowResult:
        """Create the config entry for the chosen station."""
        unique_id = _build_unique_id(
            self._host,
            self._user_id,
            int(station["group_id"]),
        )
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=str(station["label"]),
            data=self._build_entry_data(station),
        )

    async def _async_update_reconfigure_entry(
        self,
        reconfigure_entry: config_entries.ConfigEntry,
        station: dict[str, Any],
    ) -> config_entries.ConfigFlowResult:
        """Update and reload an existing entry after reconfiguration."""
        new_unique_id = _build_unique_id(
            self._host,
            self._user_id,
            int(station["group_id"]),
        )
        if new_unique_id != reconfigure_entry.unique_id:
            await self.async_set_unique_id(new_unique_id)
            self._abort_if_unique_id_configured()

        return self.async_update_reload_and_abort(
            reconfigure_entry,
            unique_id=new_unique_id,
            title=str(station["label"]),
            data_updates=self._build_entry_data(station),
        )

    async def _fetch_account_details(
        self,
        username: str,
        password: str,
        host: str = DEFAULT_HOST,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Validate credentials and fetch current user and groups."""
        client = BrandweerroosterApiClient(
            username=username,
            password=password,
            session=async_get_clientsession(self.hass),
            host=host,
        )
        user_data = await client.async_get_current_user()
        groups = await client.async_get_groups()
        return user_data, groups


def _resolve_scan_interval_minutes(raw_value: Any) -> int:
    """Parse and clamp a stored scan interval option into whole minutes."""
    if raw_value is None or isinstance(raw_value, bool):
        return DEFAULT_SCAN_INTERVAL_MINUTES
    try:
        minutes = int(raw_value)
    except TypeError, ValueError:
        return DEFAULT_SCAN_INTERVAL_MINUTES
    return max(
        MIN_SCAN_INTERVAL_MINUTES,
        min(MAX_SCAN_INTERVAL_MINUTES, minutes),
    )


class BrandweerroosterOptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Handle Brandweerrooster options."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Manage the Brandweerrooster options."""
        if user_input is not None:
            normalized_input = {
                **user_input,
                CONF_SCAN_INTERVAL: _resolve_scan_interval_minutes(
                    user_input.get(CONF_SCAN_INTERVAL)
                ),
            }
            return self.async_create_entry(data=normalized_input)

        current_filter = self.config_entry.options.get(
            CONF_ALERT_FILTER, DEFAULT_ALERT_FILTER
        )
        if current_filter not in ALERT_FILTER_OPTIONS:
            current_filter = DEFAULT_ALERT_FILTER

        current_scan_interval = _resolve_scan_interval_minutes(
            self.config_entry.options.get(
                CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MINUTES
            )
        )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ALERT_FILTER,
                    default=current_filter,
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=list(ALERT_FILTER_OPTIONS),
                        mode=selector.SelectSelectorMode.LIST,
                        translation_key="alert_filter",
                    ),
                ),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current_scan_interval,
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_MINUTES,
                        max=MAX_SCAN_INTERVAL_MINUTES,
                        step=1,
                        unit_of_measurement="min",
                        mode=selector.NumberSelectorMode.BOX,
                    ),
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,  # type: ignore[arg-type]
        )
