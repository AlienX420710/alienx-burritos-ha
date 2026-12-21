"""Sensors for the next sale day."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import BurritoConfigEntry, BurritoCoordinator, item_lines
from .entity import BurritoEntity

Day = dict[str, Any]


def _date(day: Day) -> date | None:
    return date.fromisoformat(day["date"]) if day.get("date") else None


def _cutoff(day: Day) -> datetime | None:
    return dt_util.parse_datetime(day["cutoff_at"]) if day.get("cutoff_at") else None


def _orders_attrs(day: Day) -> dict[str, Any]:
    return {
        "day": day.get("title"),
        "status_counts": day.get("status_counts", {}),
        "drop_offs": day.get("drop_offs", []),
        "orders": [
            {
                "id": o["id"],
                "customer": o.get("customer"),
                "drop_off": o.get("drop_off"),
                "status": o.get("status"),
                "items": item_lines(o),
                "total": round(o.get("total_cents", 0) / 100, 2),
                "note": o.get("note") or "",
                "reward": o.get("reward"),
            }
            for o in day.get("orders", [])
        ],
    }


def _prep_attrs(day: Day) -> dict[str, Any]:
    return {
        "day": day.get("title"),
        "prep": day.get("prep", []),
        "ingredients": day.get("ingredients", {}),
    }


@dataclass(frozen=True, kw_only=True)
class BurritoSensorDescription(SensorEntityDescription):
    """How to read one value from the next sale day."""

    value: Callable[[Day], Any]
    attrs: Callable[[Day], dict[str, Any]] | None = None


SENSORS: tuple[BurritoSensorDescription, ...] = (
    BurritoSensorDescription(
        key="next_day",
        device_class=SensorDeviceClass.DATE,
        value=_date,
        attrs=lambda d: {
            "title": d.get("title"),
            "discount_percent": d.get("discount_percent", 0),
        },
    ),
    BurritoSensorDescription(
        key="cutoff",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=_cutoff,
    ),
    BurritoSensorDescription(
        key="orders",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.get("order_count", 0),
        attrs=_orders_attrs,
    ),
    BurritoSensorDescription(
        key="items",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.get("item_count", 0),
    ),
    BurritoSensorDescription(
        key="still_to_make",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.get("still_to_make", 0),
        attrs=_prep_attrs,
    ),
    BurritoSensorDescription(
        key="new_orders",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.get("status_counts", {}).get("new", 0),
    ),
    BurritoSensorDescription(
        key="to_deliver",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.get("status_counts", {}).get("made", 0),
    ),
    BurritoSensorDescription(
        key="total",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="USD",
        suggested_display_precision=2,
        value=lambda d: round(d.get("total_cents", 0) / 100, 2),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BurritoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(BurritoSensor(coordinator, d) for d in SENSORS)


class BurritoSensor(BurritoEntity, SensorEntity):
    """A value for the next sale day; unknown when no day is posted."""

    entity_description: BurritoSensorDescription

    def __init__(
        self, coordinator: BurritoCoordinator, description: BurritoSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        day = self.coordinator.next_day
        return self.entity_description.value(day) if day else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        day = self.coordinator.next_day
        if not day or not self.entity_description.attrs:
            return None
        return self.entity_description.attrs(day)
