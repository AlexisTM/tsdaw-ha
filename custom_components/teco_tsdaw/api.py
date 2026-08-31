"""HTTP client for the TECO TSDAW wifi time switch.

Protocol, sniffed from the device's web UI:
  POST /get_params   names=a;b;c;        -> json object of string values
  GET  /get_manual                       -> "ON,1,0;OFF,0,0" (state,mode per channel)
  POST /set_manual   ch, state, temp     -> same reply, taken after the command
  POST /set_params   mode_active_Rn=1|2  -> toggles manual override (1=temp, 2=perm)

Gotcha: repeating a /set_manual command the channel is already in cancels
the override and puts the channel back on the astro program.
"""

from __future__ import annotations

import asyncio
import json

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=10)


class TsdawError(Exception):
    pass


class TsdawConnectionError(TsdawError):
    pass


class TsdawResponseError(TsdawError):
    pass


class TsdawClient:
    def __init__(self, host: str, session: aiohttp.ClientSession) -> None:
        self._host = host
        self._session = session
        self._lock = asyncio.Lock()  # firmware handles one request at a time

    @property
    def host(self) -> str:
        return self._host

    async def _request(self, method: str, path: str, data=None) -> str:
        try:
            async with self._lock:
                resp = await self._session.request(
                    method,
                    f"http://{self._host}{path}",
                    data=data,
                    timeout=TIMEOUT,
                )
                resp.raise_for_status()
                return await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TsdawConnectionError(f"{path} failed: {err}") from err

    async def async_get_params(self, names: list[str]) -> dict[str, str]:
        # trailing semicolon is required
        text = await self._request(
            "POST", "/get_params", {"names": ";".join(names) + ";"}
        )
        try:
            return json.loads(text)
        except ValueError as err:
            raise TsdawResponseError(f"bad json from /get_params: {text!r}") from err

    async def async_get_manual(self) -> dict[int, dict[str, str]]:
        return self._parse_manual(await self._request("GET", "/get_manual"))

    async def async_get_relay_state(self, relay: int) -> bool:
        channels = await self.async_get_manual()
        if relay not in channels:
            raise TsdawResponseError(f"no channel {relay} in /get_manual reply")
        return channels[relay]["state"] == "ON"

    async def async_set_manual(
        self, relay: int, state_on: bool, *, temporary: bool
    ) -> dict[int, dict[str, str]]:
        form = aiohttp.FormData()
        form.add_field("ch", str(relay))
        form.add_field("state", "true" if state_on else "false")
        form.add_field("temp", "true" if temporary else "false")
        return self._parse_manual(await self._request("POST", "/set_manual", form))

    async def async_toggle_relay(self, relay: int, *, permanent: bool = False) -> None:
        form = aiohttp.FormData()
        form.add_field(f"mode_active_R{relay}", "2" if permanent else "1")
        await self._request("POST", "/set_params", form)

    async def async_set_relay(
        self, relay: int, target_on: bool, *, permanent: bool = False
    ) -> None:
        # re-sending the state the channel is already in would flip it back
        # to auto, so read first and only send when needed
        if await self.async_get_relay_state(relay) == target_on:
            return
        channels = await self.async_set_manual(
            relay, target_on, temporary=not permanent
        )
        state = channels.get(relay, {}).get("state")
        if state != ("ON" if target_on else "OFF"):
            raise TsdawError(f"relay {relay} did not switch, device says {state}")

    def _parse_manual(self, text: str) -> dict[int, dict[str, str]]:
        channels: dict[int, dict[str, str]] = {}
        for i, chunk in enumerate(filter(None, text.strip().split(";"))):
            fields = chunk.split(",")
            if len(fields) < 2:
                raise TsdawResponseError(f"unexpected manual reply: {text!r}")
            channels[i + 1] = {"state": fields[0].upper(), "mode": fields[1]}
        if not channels:
            raise TsdawResponseError(f"unexpected manual reply: {text!r}")
        return channels
