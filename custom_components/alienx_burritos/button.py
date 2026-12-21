"""Mark the order picked in the Order select as made or delivered."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import async_set_status
from .const import DOMAIN
from .coordinator import BurritoConfigEntry, BurritoCoordinator
from .entity import BurritoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BurritoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if coordinator.can_update:
        async_add_entities(
            [
                StatusButton(coordinator, "mark_made", "made"),
                StatusButton(coordinator, "mark_delivered", "delivered"),
            ]
        )


class StatusButton(BurritoEntity, ButtonEntity):
    """Sets the selected order's status."""

    def __init__(self, coordinator: BurritoCoordinator, key: str, status: str) -> None:
        super().__init__(coordinator, key)
        self._status = status

    async def async_press(self) -> None:
        order_id = self.coordinator.selected_order_id
        if order_id is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="no_order_selected"
            )
        await async_set_status(self.coordinator, order_id, self._status)
