"""Pick which of the next day's open orders the buttons act on."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BurritoConfigEntry, BurritoCoordinator
from .entity import BurritoEntity

NO_ORDERS = "No open orders"


def order_label(order: dict[str, Any]) -> str:
    """'#12 Sam · 2 items · New' — unique because of the order number."""
    count = sum(line.get("quantity", 0) for line in order.get("items", []))
    noun = "item" if count == 1 else "items"
    return (
        f"#{order['id']} {order.get('customer') or 'Customer'}"
        f" · {count} {noun} · {order.get('status_label') or order.get('status')}"
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BurritoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if coordinator.can_update:
        async_add_entities([OrderSelect(coordinator, "order")])


class OrderSelect(BurritoEntity, SelectEntity):
    """Open orders (new or made) for the next sale day."""

    def __init__(self, coordinator: BurritoCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._sync()

    def _labels(self) -> dict[str, int]:
        return {order_label(o): o["id"] for o in self.coordinator.open_orders()}

    def _sync(self) -> None:
        labels = self._labels()
        ids = list(labels.values())
        # Keep the chosen order while it is still open, else take the first.
        if self.coordinator.selected_order_id not in ids:
            self.coordinator.selected_order_id = ids[0] if ids else None
        self._attr_options = list(labels) or [NO_ORDERS]
        chosen = self.coordinator.selected_order_id
        self._attr_current_option = next(
            (label for label, oid in labels.items() if oid == chosen), NO_ORDERS
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync()
        super()._handle_coordinator_update()

    async def async_select_option(self, option: str) -> None:
        self.coordinator.selected_order_id = self._labels().get(option)
        self._sync()
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"order_id": self.coordinator.selected_order_id}
