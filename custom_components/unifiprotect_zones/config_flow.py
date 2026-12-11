"""Config flow for UniFi Protect Zone Tracking."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from uiprotect import ProtectApiClient
from uiprotect.data import Bootstrap
from uiprotect.exceptions import ClientError, NotAuthorized
import voluptuous as vol

from .const import (
    CONF_AUTO_OFF_SECONDS,
    CONF_VERIFY_SSL,
    DEFAULT_AUTO_OFF_SECONDS,
    DEFAULT_PORT,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_AUTO_OFF_SECONDS,
    MIN_AUTO_OFF_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): bool,
    }
)

# Reconfiguring keeps the stored password unless a new one is typed in, so
# moving the NVR to another address does not mean digging the password out.
STEP_RECONFIGURE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
        vol.Required(CONF_USERNAME): str,
        vol.Optional(CONF_PASSWORD): str,
        vol.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): bool,
    }
)

STEP_REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_AUTO_OFF_SECONDS, default=DEFAULT_AUTO_OFF_SECONDS): vol.All(
            vol.Coerce(int),
            vol.Range(min=MIN_AUTO_OFF_SECONDS, max=MAX_AUTO_OFF_SECONDS),
        )
    }
)


class UnifiProtectZonesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for UniFi Protect Zone Tracking."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlowWithReload:
        return UnifiProtectZonesOptionsFlow()

    async def _async_validate(
        self, data: dict[str, Any]
    ) -> tuple[Bootstrap | None, dict[str, str]]:
        """Log in to the NVR with ``data``; return its bootstrap or the errors."""
        errors: dict[str, str] = {}
        # A throwaway session for this one check. Home Assistant owns its
        # sessions and warns when one is closed, so it is detached instead.
        session = async_create_clientsession(
            self.hass, verify_ssl=data[CONF_VERIFY_SSL], auto_cleanup=False
        )
        api = ProtectApiClient(
            host=data[CONF_HOST],
            port=data[CONF_PORT],
            username=data[CONF_USERNAME],
            password=data[CONF_PASSWORD],
            verify_ssl=data[CONF_VERIFY_SSL],
            session=session,
        )
        try:
            return await api.update(), errors
        except NotAuthorized:
            errors["base"] = "invalid_auth"
        except ClientError:
            errors["base"] = "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error validating Protect connection")
            errors["base"] = "unknown"
        finally:
            session.detach()
        return None, errors

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = {**user_input, CONF_HOST: user_input[CONF_HOST].strip()}
            bootstrap, errors = await self._async_validate(user_input)
            if bootstrap is not None:
                await self.async_set_unique_id(bootstrap.nvr.mac)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=bootstrap.nvr.name or user_input[CONF_HOST],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change how an existing entry reaches its NVR (new IP, port, login)."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {
                **entry.data,
                **user_input,
                CONF_HOST: user_input[CONF_HOST].strip(),
            }
            bootstrap, errors = await self._async_validate(data)
            if bootstrap is not None:
                # Every entity's unique id hangs off this entry, so pointing it
                # at a different NVR would attach them to the wrong cameras.
                await self.async_set_unique_id(bootstrap.nvr.mac)
                self._abort_if_unique_id_mismatch(reason="wrong_nvr")
                return self.async_update_reload_and_abort(entry, data=data)

        suggested = {
            key: value
            for key, value in (user_input or entry.data).items()
            if key != CONF_PASSWORD
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_RECONFIGURE_SCHEMA, suggested
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The NVR rejected the stored credentials during setup."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {**entry.data, **user_input}
            bootstrap, errors = await self._async_validate(data)
            if bootstrap is not None:
                await self.async_set_unique_id(bootstrap.nvr.mac)
                self._abort_if_unique_id_mismatch(reason="wrong_nvr")
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                STEP_REAUTH_SCHEMA,
                {CONF_USERNAME: (user_input or entry.data)[CONF_USERNAME]},
            ),
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )


class UnifiProtectZonesOptionsFlow(OptionsFlowWithReload):
    """Let the user tune how long the per-zone binary sensors stay on.

    Reloads the entry on a change, which is how the entities pick up the new
    delay. An update listener would do the same, but it would also fire - and
    reload a second time - when the reconfigure or reauth flow saves the entry.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
