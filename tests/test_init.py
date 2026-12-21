"""Setup, entities, events, buttons and actions."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)
import voluptuous as vol

from custom_components.alienx_burritos.const import DOMAIN, EVENT_ORDER

from .conftest import KEY, SUMMARY_URL, URL

STATUS_URL = f"{URL}/api/ha/v1/orders/{{}}/status"
DROP_OFF_URL = f"{URL}/api/ha/v1/drop-offs/status"


async def _setup(hass, entry, aioclient_mock, summary):
    aioclient_mock.get(SUMMARY_URL, json=summary)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _state(hass, entity_id):
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


async def test_sensors(hass: HomeAssistant, aioclient_mock, entry, summary) -> None:
    await _setup(hass, entry, aioclient_mock, summary)
    assert entry.state is ConfigEntryState.LOADED
    p = "alienx_breakfast_burritos"
    assert _state(hass, f"sensor.{p}_next_sale_day").state == "2026-12-24"
    assert _state(hass, f"sensor.{p}_order_cutoff").state == "2026-12-24T02:00:00+00:00"
    orders = _state(hass, f"sensor.{p}_orders")
    assert orders.state == "2"
    assert [o["customer"] for o in orders.attributes["orders"]] == ["Sam", "Lee", "Kim"]
    assert orders.attributes["orders"][0]["items"] == ["2 × Bacon burrito"]
    # The free burrito label; None for no reward or an older ordering site.
    assert orders.attributes["orders"][0]["reward"] == "Free burrito (punch card)"
    assert orders.attributes["orders"][1]["reward"] is None
    assert orders.attributes["drop_offs"][0]["shift"] == "morning"
    assert _state(hass, f"sensor.{p}_items_ordered").state == "3"
    still = _state(hass, f"sensor.{p}_still_to_make")
    assert still.state == "2"
    assert still.attributes["prep"][0] == {
        "item": "Bacon burrito",
        "total": 2,
        "left": 2,
    }
    assert _state(hass, f"sensor.{p}_waiting_to_be_made").state == "1"
    assert _state(hass, f"sensor.{p}_made_not_delivered").state == "1"
    assert float(_state(hass, f"sensor.{p}_order_total").state) == 11.2
    assert _state(hass, f"binary_sensor.{p}_ordering_open").state == "on"
    select = _state(hass, f"select.{p}_order")
    assert select.attributes["options"] == [
        "#11 Sam · 2 items · New",
        "#12 Lee · 1 item · Made",
    ]
    assert select.state == "#11 Sam · 2 items · New"


async def test_no_day_posted(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    summary.update(next_day_id=None, days=[])
    await _setup(hass, entry, aioclient_mock, summary)
    p = "alienx_breakfast_burritos"
    assert _state(hass, f"sensor.{p}_orders").state == "unknown"
    assert _state(hass, f"binary_sensor.{p}_ordering_open").state == "off"
    assert _state(hass, f"select.{p}_order").state == "No open orders"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "button", "press", {"entity_id": f"button.{p}_mark_made"}, blocking=True
        )


async def test_read_only_key_has_no_buttons(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    summary["can_update"] = False
    await _setup(hass, entry, aioclient_mock, summary)
    assert hass.states.get("button.alienx_breakfast_burritos_mark_made") is None
    assert hass.states.get("select.alienx_breakfast_burritos_order") is None
    aioclient_mock.post(
        STATUS_URL.format(11), status=403, json={"error": "read_only_key"}
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "mark_made", {"order_id": 11}, blocking=True
        )
    assert err.value.translation_key == "read_only"


async def test_buttons_mark_selected_order(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    await _setup(hass, entry, aioclient_mock, summary)
    p = "alienx_breakfast_burritos"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{p}_order", "option": "#12 Lee · 1 item · Made"},
        blocking=True,
    )
    aioclient_mock.post(STATUS_URL.format(12), json={"id": 12, "status": "delivered"})
    await hass.services.async_call(
        "button", "press", {"entity_id": f"button.{p}_mark_delivered"}, blocking=True
    )
    posts = [c for c in aioclient_mock.mock_calls if c[0] == "POST"]
    assert len(posts) == 1
    _method, url, body, headers = posts[0]
    assert str(url) == STATUS_URL.format(12)
    assert body == {"status": "delivered"}
    assert headers["Authorization"] == f"Bearer {KEY}"

    aioclient_mock.post(STATUS_URL.format(11), json={"id": 11, "status": "made"})
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{p}_order", "option": "#11 Sam · 2 items · New"},
        blocking=True,
    )
    await hass.services.async_call(
        "button", "press", {"entity_id": f"button.{p}_mark_made"}, blocking=True
    )
    posts = [c for c in aioclient_mock.mock_calls if c[0] == "POST"]
    assert posts[-1][2] == {"status": "made"}


async def test_actions(hass: HomeAssistant, aioclient_mock, entry, summary) -> None:
    await _setup(hass, entry, aioclient_mock, summary)
    for service, status in (
        ("mark_made", "made"),
        ("mark_delivered", "delivered"),
        ("mark_new", "new"),
    ):
        aioclient_mock.clear_requests()
        aioclient_mock.get(SUMMARY_URL, json=summary)
        aioclient_mock.post(STATUS_URL.format(11), json={"id": 11, "status": status})
        await hass.services.async_call(DOMAIN, service, {"order_id": 11}, blocking=True)
        post = next(c for c in aioclient_mock.mock_calls if c[0] == "POST")
        assert post[2] == {"status": status}

    aioclient_mock.clear_requests()
    aioclient_mock.post(STATUS_URL.format(13), status=404, json={"error": "not_found"})
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "mark_made", {"order_id": 13}, blocking=True
        )
    assert err.value.translation_key == "order_not_found"

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "mark_made",
            {"order_id": 11, "config_entry_id": "nope"},
            blocking=True,
        )


async def test_order_events(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    events = async_capture_events(hass, EVENT_ORDER)
    await _setup(hass, entry, aioclient_mock, summary)
    assert events == []  # Nothing is "new" on the first poll.

    day = summary["days"][0]
    day["orders"][0]["status"] = "made"  # Sam: made
    day["orders"][1]["status"] = "cancelled"  # Lee: cancelled
    day["orders"].append(
        {
            "id": 14,
            "customer": "Ari",
            "drop_off": "Night & mid shift · 9:30 AM",
            "status": "new",
            "status_label": "New",
            "total_cents": 500,
            "items": [{"quantity": 1, "item": "Sausage burrito"}],
            "note": "",
            "updated_at": "2026-12-21T12:30:00.000Z",
        }
    )
    aioclient_mock.clear_requests()
    aioclient_mock.get(SUMMARY_URL, json=summary)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()

    by_id = {e.data["order_id"]: e.data for e in events}
    assert by_id[11]["change"] == "status_changed"
    assert by_id[11]["previous_status"] == "new"
    assert by_id[12]["change"] == "cancelled"
    assert by_id[14]["change"] == "placed"
    assert by_id[14]["customer"] == "Ari"
    assert by_id[14]["items"] == ["1 × Sausage burrito"]
    assert by_id[14]["total"] == 5.0
    assert by_id[11]["reward"] == "Free burrito (punch card)"
    assert by_id[14]["reward"] is None
    assert set(by_id) == {11, 12, 14}


async def test_refused_key_starts_reauth(
    hass: HomeAssistant, aioclient_mock, entry
) -> None:
    aioclient_mock.get(SUMMARY_URL, status=401, json={"error": "unauthorized"})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_unreachable_retries(hass: HomeAssistant, aioclient_mock, entry) -> None:
    aioclient_mock.get(SUMMARY_URL, status=502)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_diagnostics_redact(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    from custom_components.alienx_burritos.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await _setup(hass, entry, aioclient_mock, summary)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = str(diag)
    assert KEY not in text
    assert "Sam" not in text and "no ice" not in text


async def test_unload(hass: HomeAssistant, aioclient_mock, entry, summary) -> None:
    await _setup(hass, entry, aioclient_mock, summary)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_drop_off_actions(
    hass: HomeAssistant, aioclient_mock, entry, summary
) -> None:
    """Leaving and arriving: one drop-off at a time, with what changed."""
    await _setup(hass, entry, aioclient_mock, summary)
    for service, data, sent in (
        (
            "mark_drop_off_made",
            {"shift": "morning"},
            {"status": "made", "shift": "morning"},
        ),
        (
            "mark_drop_off_delivered",
            {"shift": "night"},
            {"status": "delivered", "shift": "night"},
        ),
        (
            "mark_drop_off_delivered",
            {"drop_off_id": 5},
            {"status": "delivered", "drop_off_id": 5},
        ),
        ("mark_drop_off_made", {}, {"status": "made"}),
    ):
        aioclient_mock.clear_requests()
        aioclient_mock.get(SUMMARY_URL, json=summary)
        aioclient_mock.post(
            DROP_OFF_URL,
            json={
                "day_id": 3,
                "status": sent["status"],
                "changed": 2,
                "drop_offs": ["Morning shift · 7:00 AM"],
            },
        )
        response = await hass.services.async_call(
            DOMAIN, service, data, blocking=True, return_response=True
        )
        post = next(c for c in aioclient_mock.mock_calls if c[0] == "POST")
        assert post[2] == sent
        assert response == {"changed": 2, "drop_offs": ["Morning shift · 7:00 AM"]}

    # Shift and drop-off number can't both be given; shifts are fixed.
    for bad in ({"shift": "morning", "drop_off_id": 5}, {"shift": "evening"}):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN, "mark_drop_off_made", bad, blocking=True
            )

    # An ordering site from before drop-off actions answers 404.
    aioclient_mock.clear_requests()
    aioclient_mock.post(DROP_OFF_URL, status=404, json={"error": "not_found"})
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "mark_drop_off_made", {"shift": "night"}, blocking=True
        )
    assert err.value.translation_key == "drop_off_unsupported"

    aioclient_mock.clear_requests()
    aioclient_mock.post(DROP_OFF_URL, status=403, json={"error": "read_only_key"})
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "mark_drop_off_delivered", {}, blocking=True
        )
    assert err.value.translation_key == "read_only"
