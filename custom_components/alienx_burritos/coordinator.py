"""Polls the ordering site and fires an event when an order changes."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BurritoApi, BurritoApiError, BurritoAuthError
from .const import DOMAIN, EVENT_ORDER, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type BurritoConfigEntry = ConfigEntry[BurritoCoordinator]


@dataclass(frozen=True, slots=True)
class OrderRef:
    """An order and the sale day it belongs to."""

    day: dict[str, Any]
    order: dict[str, Any]


def item_lines(order: dict[str, Any]) -> list[str]:
    """Order items as short lines such as "2 × Bacon burrito"."""
    return [f"{line['quantity']} × {line['item']}" for line in order.get("items", [])]


class BurritoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetches /summary every minute."""

    config_entry: BurritoConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: BurritoConfigEntry, api: BurritoApi
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        self.selected_order_id: int | None = None
        self._seen: dict[int, tuple[str, str]] | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.api.summary()
        except BurritoAuthError as err:
            raise ConfigEntryAuthFailed("The API key was refused") from err
        except BurritoApiError as err:
            raise UpdateFailed(f"Could not reach the ordering site: {err}") from err
        self._fire_changes(data)
        return data

    # --- helpers for entities -------------------------------------------

    @property
    def next_day(self) -> dict[str, Any] | None:
        """The first sale day from today, if one is posted."""
        if not self.data:
            return None
        wanted = self.data.get("next_day_id")
        for day in self.data.get("days", []):
            if day.get("id") == wanted:
                return day
        return None

    @property
    def can_update(self) -> bool:
        """Whether the key may change order status."""
        return bool(self.data and self.data.get("can_update"))

    def all_orders(self) -> dict[int, OrderRef]:
        """Every order in the summary, by id."""
        found: dict[int, OrderRef] = {}
        for day in (self.data or {}).get("days", []):
            for order in day.get("orders", []):
                found[order["id"]] = OrderRef(day, order)
        return found

    def open_orders(self) -> list[dict[str, Any]]:
        """Next day's orders that still need making or delivering."""
        day = self.next_day
        if not day:
            return []
        return [o for o in day.get("orders", []) if o.get("status") in ("new", "made")]

    # --- events -----------------------------------------------------------

    def _fire_changes(self, data: dict[str, Any]) -> None:
        current: dict[int, tuple[str, str]] = {}
        refs: dict[int, OrderRef] = {}
        for day in data.get("days", []):
            for order in day.get("orders", []):
                current[order["id"]] = (
                    order.get("status", ""),
                    order.get("updated_at", ""),
                )
                refs[order["id"]] = OrderRef(day, order)
        previous, self._seen = self._seen, current
        if previous is None:
            return  # First poll: everything is already known, nothing is new.
        for order_id, (status, updated) in current.items():
            before = previous.get(order_id)
            if before is None:
                change = "placed"
            elif before[0] != status:
                change = "cancelled" if status == "cancelled" else "status_changed"
            elif before[1] != updated:
                change = "updated"
            else:
                continue
            ref = refs[order_id]
            self.hass.bus.async_fire(
                EVENT_ORDER,
                {
                    "config_entry_id": self.config_entry.entry_id,
                    "change": change,
                    "order_id": order_id,
                    "day_id": ref.day.get("id"),
                    "date": ref.day.get("date"),
                    "day": ref.day.get("title"),
                    "customer": ref.order.get("customer"),
                    "drop_off": ref.order.get("drop_off"),
                    "status": status,
                    "previous_status": before[0] if before else None,
                    "items": item_lines(ref.order),
                    "total": round(ref.order.get("total_cents", 0) / 100, 2),
                    "note": ref.order.get("note") or "",
                    "reward": ref.order.get("reward"),
                },
            )
