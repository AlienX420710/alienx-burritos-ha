"""Config flow: the site address and an Admin → Home Assistant key."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any
from urllib.parse import urlsplit

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .api import BurritoApi, BurritoApiError, BurritoAuthError
from .const import DEFAULT_URL, DOMAIN

KEY_RE = re.compile(r"^axb_[0-9a-f]{64}$")


def normalize_url(raw: str) -> str | None:
    """Return https://host[:port] or None if it is not an https address."""
    parts = urlsplit(raw.strip())
    if parts.scheme != "https" or not parts.hostname:
        return None
    host = parts.hostname.lower()
    return f"https://{host}:{parts.port}" if parts.port else f"https://{host}"


class BurritoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup and re-authentication."""

    VERSION = 1

    async def _validate(self, url: str, key: str) -> tuple[str | None, dict[str, Any]]:
        """Return (error key, summary)."""
        if not KEY_RE.match(key):
            return "invalid_key_format", {}
        api = BurritoApi(async_get_clientsession(self.hass), url, key)
        try:
            return None, await api.summary()
        except BurritoAuthError:
            return "invalid_auth", {}
        except BurritoApiError:
            return "cannot_connect", {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = normalize_url(user_input[CONF_URL])
            key = user_input[CONF_API_KEY].strip()
            if url is None:
                errors[CONF_URL] = "invalid_url"
            else:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                error, summary = await self._validate(url, key)
                if error:
                    errors["base"] = error
                else:
                    return self.async_create_entry(
                        title=summary.get("site") or "AlienX Breakfast Burritos",
                        data={CONF_URL: url, CONF_API_KEY: key},
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_URL): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.URL)
                        ),
                        vol.Required(CONF_API_KEY): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.PASSWORD)
                        ),
                    }
                ),
                user_input or {CONF_URL: DEFAULT_URL},
            ),
            description_placeholders={"default_url": DEFAULT_URL},
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error, _ = await self._validate(entry.data[CONF_URL], key)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: key}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )
