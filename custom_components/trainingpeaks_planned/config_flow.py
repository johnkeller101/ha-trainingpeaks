"""Set up and re-authentication."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    TrainingPeaksAuthError,
    TrainingPeaksClient,
    TrainingPeaksError,
    clean_cookie,
)
from .const import (
    CONF_COOKIE,
    CONF_SCAN_MINUTES,
    DEFAULT_SCAN_MINUTES,
    DOMAIN,
    MAX_SCAN_MINUTES,
    MIN_SCAN_MINUTES,
)

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_COOKIE): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


class TrainingPeaksConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the TrainingPeaks web sign-in cookie."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TrainingPeaksOptionsFlow:
        return TrainingPeaksOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            cookie = clean_cookie(user_input[CONF_COOKIE])
            session = async_create_clientsession(
                self.hass, cookie_jar=aiohttp.DummyCookieJar()
            )
            try:
                athlete = await TrainingPeaksClient(session, cookie).athlete_id()
            except TrainingPeaksAuthError:
                errors["base"] = "invalid_auth"
            except TrainingPeaksError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(str(athlete))
                if self.source == "reauth":
                    self._abort_if_unique_id_mismatch()
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data={CONF_COOKIE: cookie}
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="TrainingPeaks", data={CONF_COOKIE: cookie}
                )
        return self.async_show_form(
            step_id="reauth_confirm" if self.source == "reauth" else "user",
            data_schema=SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_user(user_input)


class TrainingPeaksOptionsFlow(OptionsFlowWithReload):
    """Change how often TrainingPeaks is checked."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_MINUTES: int(user_input[CONF_SCAN_MINUTES])}
            )
        current = self.config_entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_MINUTES, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_MINUTES,
                            max=MAX_SCAN_MINUTES,
                            step=1,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    )
                }
            ),
        )
