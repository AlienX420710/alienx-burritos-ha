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
ATTR_SHIFT: Final = "shift"
ATTR_DROP_OFF_ID: Final = "drop_off_id"

SERVICE_MARK_NEW: Final = "mark_new"
SERVICE_MARK_MADE: Final = "mark_made"
SERVICE_MARK_DELIVERED: Final = "mark_delivered"

# Service name -> status the site expects.
SERVICE_STATUS: Final = {
    SERVICE_MARK_NEW: "new",
    SERVICE_MARK_MADE: "made",
    SERVICE_MARK_DELIVERED: "delivered",
}

SERVICE_DROP_OFF_MADE: Final = "mark_drop_off_made"
SERVICE_DROP_OFF_DELIVERED: Final = "mark_drop_off_delivered"

# Drop-off action -> status the site expects. For automations that run as
# the driver leaves (made: customers are told it is on the way) and arrives.
DROP_OFF_STATUS: Final = {
    SERVICE_DROP_OFF_MADE: "made",
    SERVICE_DROP_OFF_DELIVERED: "delivered",
}
SHIFTS: Final = ("morning", "night")
