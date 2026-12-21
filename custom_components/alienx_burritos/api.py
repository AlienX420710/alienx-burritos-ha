"""Small client for the ordering site's Home Assistant API."""

from __future__ import annotations

from typing import Any

import aiohttp

from .const import API_PATH

TIMEOUT = aiohttp.ClientTimeout(total=20)


class BurritoApiError(Exception):
    """The site could not be reached or answered with an error."""


class BurritoAuthError(BurritoApiError):
    """The key is missing, wrong or revoked."""


class BurritoReadOnlyError(BurritoApiError):
    """The key may read but not change order status."""


class BurritoNotFoundError(BurritoApiError):
    """No such order, or it was cancelled."""


class BurritoApi:
    """Talks to https://<site>/api/ha/v1 with a Bearer key.

    The key only ever travels in the Authorization header.
    """

    def __init__(self, session: aiohttp.ClientSession, url: str, key: str) -> None:
        self._session = session
        self._base = url.rstrip("/") + API_PATH
        self._headers = {
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
        }

    async def _request(
        self, method: str, path: str, json: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            async with self._session.request(
                method,
                self._base + path,
                headers=self._headers,
                json=json,
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as resp:
                if resp.status == 401:
                    raise BurritoAuthError("unauthorized")
                if resp.status == 403:
                    raise BurritoReadOnlyError("read_only_key")
                if resp.status == 404:
                    raise BurritoNotFoundError("not_found")
                if resp.status != 200:
                    raise BurritoApiError(f"HTTP {resp.status}")
                data = await resp.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            raise BurritoApiError(str(err) or type(err).__name__) from err
        if not isinstance(data, dict):
            raise BurritoApiError("unexpected response")
        return data

    async def summary(self) -> dict[str, Any]:
        """Return sale days from today, with totals, prep list and orders."""
        data = await self._request("GET", "/summary")
        if data.get("api_version") != 1 or not isinstance(data.get("days"), list):
            raise BurritoApiError("unsupported API version")
        return data

    async def set_status(self, order_id: int, status: str) -> dict[str, Any]:
        """Mark an order new, made or delivered."""
        return await self._request(
            "POST", f"/orders/{int(order_id)}/status", {"status": status}
        )

    async def set_drop_off(
        self, status: str, shift: str | None = None, drop_off_id: int | None = None
    ) -> dict[str, Any]:
        """Mark one of today's drop-offs made or delivered.

        Name it by shift ("morning" or "night") or by id; with neither, the
        site picks the next drop-off (made) or everything made (delivered).
        """
        body: dict[str, Any] = {"status": status}
        if shift is not None:
            body["shift"] = shift
        if drop_off_id is not None:
            body["drop_off_id"] = int(drop_off_id)
        return await self._request("POST", "/drop-offs/status", body)
