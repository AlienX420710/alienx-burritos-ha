"""Whether people can still order for the next sale day."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BurritoConfigEntry
from .entity import BurritoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BurritoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([OrderingOpen(entry.runtime_data, "ordering_open")])


class OrderingOpen(BurritoEntity, BinarySensorEntity):
    """On while the next sale day is open and before its cutoff."""

    @property
    def is_on(self) -> bool:
        day = self.coordinator.next_day
        return bool(day and day.get("ordering_open"))
