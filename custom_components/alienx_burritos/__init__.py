"""AlienX Breakfast Burritos: kitchen totals, orders and status buttons."""

from __future__ import annotations

from homeassistant.const import CONF_API_KEY, CONF_URL, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .api import BurritoApi, BurritoApiError, BurritoNotFoundError, BurritoReadOnlyError
from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DROP_OFF_ID,
    ATTR_ORDER_ID,
    ATTR_SHIFT,
    DOMAIN,
    DROP_OFF_STATUS,
    SERVICE_STATUS,
    SHIFTS,
)
from .coordinator import BurritoConfigEntry, BurritoCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SELECT, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ORDER_ID): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)

DROP_OFF_SCHEMA = vol.Schema(
    {
        vol.Exclusive(ATTR_SHIFT, "drop_off"): vol.In(SHIFTS),
        vol.Exclusive(ATTR_DROP_OFF_ID, "drop_off"): vol.All(
            vol.Coerce(int), vol.Range(min=1)
        ),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the order and drop-off status actions."""

    async def handle(call: ServiceCall) -> None:
        coordinator = _coordinator_for(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        await async_set_status(
            coordinator, call.data[ATTR_ORDER_ID], SERVICE_STATUS[call.service]
        )

    for service in SERVICE_STATUS:
        hass.services.async_register(DOMAIN, service, handle, schema=SERVICE_SCHEMA)

    async def handle_drop_off(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator_for(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        try:
            result = await coordinator.api.set_drop_off(
                DROP_OFF_STATUS[call.service],
                call.data.get(ATTR_SHIFT),
                call.data.get(ATTR_DROP_OFF_ID),
            )
        except BurritoReadOnlyError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="read_only"
            ) from err
        except BurritoNotFoundError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="drop_off_unsupported"
            ) from err
        except BurritoApiError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await coordinator.async_request_refresh()
        changed = result.get("changed")
        drop_offs = result.get("drop_offs")
        return {
            "changed": changed if isinstance(changed, int) else 0,
            "drop_offs": [d for d in drop_offs if isinstance(d, str)]
            if isinstance(drop_offs, list)
            else [],
        }

    for service in DROP_OFF_STATUS:
        hass.services.async_register(
            DOMAIN,
            service,
            handle_drop_off,
            schema=DROP_OFF_SCHEMA,
            supports_response=SupportsResponse.OPTIONAL,
        )
    return True


def _coordinator_for(hass: HomeAssistant, entry_id: str | None) -> BurritoCoordinator:
    entries: list[BurritoConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    if entry_id:
        entries = [e for e in entries if e.entry_id == entry_id]
    if len(entries) != 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_found" if not entries else "entry_ambiguous",
        )
    return entries[0].runtime_data


async def async_set_status(
    coordinator: BurritoCoordinator, order_id: int, status: str
) -> None:
    """Change an order's status on the site, then refresh."""
    try:
        await coordinator.api.set_status(order_id, status)
    except BurritoReadOnlyError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="read_only"
        ) from err
    except BurritoNotFoundError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="order_not_found",
            translation_placeholders={"order_id": str(order_id)},
        ) from err
    except BurritoApiError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": str(err)},
        ) from err
    await coordinator.async_request_refresh()


async def async_setup_entry(hass: HomeAssistant, entry: BurritoConfigEntry) -> bool:
    """Set up one ordering site."""
    api = BurritoApi(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_API_KEY]
    )
    coordinator = BurritoCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BurritoConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
