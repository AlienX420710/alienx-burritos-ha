"""Fixtures."""

from __future__ import annotations

import copy
from typing import Any

from homeassistant.const import CONF_API_KEY, CONF_URL
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.alienx_burritos.const import DOMAIN

URL = "https://orders.example.test"
KEY = "axb_" + "a" * 64
SUMMARY_URL = f"{URL}/api/ha/v1/summary"

SUMMARY: dict[str, Any] = {
    "api_version": 1,
    "site": "AlienX Breakfast Burritos",
    "generated_at": "2026-12-21T12:00:00.000Z",
    "can_update": True,
    "next_day_id": 3,
    "days": [
        {
            "id": 3,
            "date": "2026-12-24",
            "title": "Thursday, December 24",
            "ordering_open": True,
            "cutoff_at": "2026-12-24T02:00:00.000Z",
            "discount_percent": 20,
            "order_count": 2,
            "item_count": 3,
            "still_to_make": 2,
            "total_cents": 1120,
            "status_counts": {"new": 1, "made": 1, "delivered": 0, "cancelled": 1},
            "drop_offs": [
                {
                    "id": 5,
                    "label": "Morning shift · 7:00 AM",
                    "shift": "morning",
                    "order_count": 2,
                }
            ],
            "prep": [
                {"item": "Bacon burrito", "total": 2, "left": 2},
                {"item": "Iced coffee", "total": 1, "left": 0},
            ],
            "ingredients": {"Meat": [{"name": "Bacon", "total": 2, "left": 2}]},
            "orders": [
                {
                    "id": 11,
                    "customer": "Sam",
                    "drop_off": "Morning shift · 7:00 AM",
                    "status": "new",
                    "status_label": "New",
                    "total_cents": 800,
                    "reward": "Free burrito (punch card)",
                    "items": [{"quantity": 2, "item": "Bacon burrito"}],
                    "note": "",
                    "updated_at": "2026-12-21T11:00:00.000Z",
                },
                {
                    "id": 12,
                    "customer": "Lee",
                    "drop_off": "Morning shift · 7:00 AM",
                    "status": "made",
                    "status_label": "Made",
                    "total_cents": 320,
                    "items": [{"quantity": 1, "item": "Iced coffee"}],
                    "note": "no ice",
                    "updated_at": "2026-12-21T11:05:00.000Z",
                },
                {
                    "id": 13,
                    "customer": "Kim",
                    "drop_off": "Morning shift · 7:00 AM",
                    "status": "cancelled",
                    "status_label": "Cancelled",
                    "total_cents": 0,
                    "items": [],
                    "note": "",
                    "updated_at": "2026-12-21T10:00:00.000Z",
                },
            ],
        }
    ],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture
def summary() -> dict[str, Any]:
    """A fresh copy of the summary response."""
    return copy.deepcopy(SUMMARY)


@pytest.fixture
def entry() -> MockConfigEntry:
    """A config entry for the test site."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="AlienX Breakfast Burritos",
        unique_id=URL,
        data={CONF_URL: URL, CONF_API_KEY: KEY},
    )
