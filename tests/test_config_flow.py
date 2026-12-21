"""Config flow tests."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.alienx_burritos.const import DEFAULT_URL, DOMAIN

from .conftest import KEY, SUMMARY_URL, URL


async def _start(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_creates_entry(hass: HomeAssistant, aioclient_mock, summary) -> None:
    aioclient_mock.get(SUMMARY_URL, json=summary)
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL + "/kitchen", CONF_API_KEY: f"  {KEY} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "AlienX Breakfast Burritos"
    assert result["data"] == {CONF_URL: URL, CONF_API_KEY: KEY}
    # The key goes only in the Authorization header.
    _, url, _, headers = aioclient_mock.mock_calls[0]
    assert KEY not in str(url)
    assert headers["Authorization"] == f"Bearer {KEY}"


async def test_suggests_the_live_site(hass: HomeAssistant) -> None:
    result = await _start(hass)
    schema = result["data_schema"].schema
    suggested = {str(k): (k.description or {}).get("suggested_value") for k in schema}
    assert suggested[CONF_URL] == DEFAULT_URL


async def test_rejects_http_and_bad_keys(hass: HomeAssistant, aioclient_mock) -> None:
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "http://orders.example.test", CONF_API_KEY: KEY}
    )
    assert result["errors"] == {CONF_URL: "invalid_url"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_KEY: "hunter2"}
    )
    assert result["errors"] == {"base": "invalid_key_format"}
    assert aioclient_mock.call_count == 0


async def test_refused_key_and_unreachable(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(SUMMARY_URL, status=401, json={"error": "unauthorized"})
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_KEY: KEY}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(SUMMARY_URL, status=500)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_KEY: KEY}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_one_entry_per_site(hass: HomeAssistant, aioclient_mock, entry) -> None:
    entry.add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_KEY: KEY}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, aioclient_mock, entry, summary) -> None:
    entry.add_to_hass(hass)
    aioclient_mock.get(SUMMARY_URL, json=summary)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    new_key = "axb_" + "b" * 64
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: new_key}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == new_key
