"""Shared entity base."""

from __future__ import annotations

from homeassistant.const import CONF_URL
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BurritoCoordinator


class BurritoEntity(CoordinatorEntity[BurritoCoordinator]):
    """One device per ordering site."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: BurritoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="AlienX",
            model="Ordering site",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"{entry.data[CONF_URL]}/kitchen",
        )
