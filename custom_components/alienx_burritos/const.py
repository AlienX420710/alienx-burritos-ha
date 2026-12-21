"""Constants for the AlienX Breakfast Burritos integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "alienx_burritos"
DEFAULT_URL: Final = "https://orders.alienxsmarthome.com"
API_PATH: Final = "/api/ha/v1"
SCAN_INTERVAL: Final = timedelta(seconds=60)

EVENT_ORDER: Final = "alienx_burritos_order"

ATTR_ORDER_ID: Final = "order_id"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"

SERVICE_MARK_NEW: Final = "mark_new"
SERVICE_MARK_MADE: Final = "mark_made"
SERVICE_MARK_DELIVERED: Final = "mark_delivered"

# Service name -> status the site expects.
SERVICE_STATUS: Final = {
    SERVICE_MARK_NEW: "new",
    SERVICE_MARK_MADE: "made",
    SERVICE_MARK_DELIVERED: "delivered",
}
