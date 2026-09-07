"""HTTP client for the TECO TSDAW wifi time switch.

Protocol, sniffed from the device's web UI:
  POST /get_params   names=a;b;c;        -> json object of string values
  POST /set_params   name=value, ...     -> empty; one or more params per call
  GET  /get_manual                       -> "ON,4,0;OFF,0,0"
                                            state,mode,action[,elapsed,duration] per channel
  POST /set_manual   ch, state, temp     -> same reply, taken after the command
  GET  /get_astro?date=YYYY-MM-DD        -> sunrise/sunset json, per relay and raw
  GET  /get_time_programs                -> {"time_programs": [...]}
  GET  /get_program_schedule             -> upcoming program runs
  GET  /get_program_history              -> past program runs
  GET  /get_holidays                     -> {"holidays": [...]}
  POST /save_program   form, see async_save_program -> empty; program_id 0 adds
  POST /delete_program program_id        -> empty; 1-based index in /get_time_programs
  POST /delete_all_programs              -> empty

Gotcha: repeating a /set_manual command the channel is already in cancels
the override and puts the channel back on the astro program.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
import json
from typing import Any

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=10)


class TsdawError(Exception):
    pass


class TsdawConnectionError(TsdawError):
    pass


class TsdawResponseError(TsdawError):
    pass


@dataclass(frozen=True)
class ManualChannel:
    """One channel of the /get_manual reply."""

    state: str  # "ON" / "OFF"
    mode: str  # ACTIVE_MODES index
    action: str
    elapsed: int | None = None  # only while a delayed override runs
    duration: int | None = None


class TsdawClient:
    def __init__(self, host: str, session: aiohttp.ClientSession) -> None:
        self._host = host
        self._session = session
        self._lock = asyncio.Lock()  # firmware handles one request at a time

    @property
    def host(self) -> str:
        return self._host

    async def _request(self, method: str, path: str, data=None, params=None) -> str:
        try:
            async with self._lock:
                resp = await self._session.request(
                    method,
                    f"http://{self._host}{path}",
                    data=data,
                    params=params,
                    timeout=TIMEOUT,
                )
                resp.raise_for_status()
                return await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TsdawConnectionError(f"{path} failed: {err}") from err

    async def _request_json(self, method: str, path: str, **kwargs) -> Any:
        text = await self._request(method, path, **kwargs)
        try:
            return json.loads(text)
        except ValueError as err:
            raise TsdawResponseError(f"bad json from {path}: {text!r}") from err

    async def async_get_params(self, names: list[str]) -> dict[str, str]:
        # trailing semicolon is required
        data = await self._request_json(
            "POST", "/get_params", data={"names": ";".join(names) + ";"}
        )
        if not isinstance(data, dict):
            raise TsdawResponseError(f"unexpected /get_params reply: {data!r}")
        return data

    async def _post_form(self, path: str, fields: Mapping[str, Any]) -> str:
        form = aiohttp.FormData()
        for name, value in fields.items():
            form.add_field(name, str(value))
        return await self._request("POST", path, form)

    async def async_set_params(self, fields: Mapping[str, str]) -> None:
        await self._post_form("/set_params", fields)

    async def async_get_manual(self) -> dict[int, ManualChannel]:
        return self._parse_manual(await self._request("GET", "/get_manual"))

    async def async_get_relay_state(self, relay: int) -> bool:
        channels = await self.async_get_manual()
        if relay not in channels:
            raise TsdawResponseError(f"no channel {relay} in /get_manual reply")
        return channels[relay].state == "ON"

    async def async_set_manual(
        self, relay: int, state_on: bool, *, temporary: bool
    ) -> dict[int, ManualChannel]:
        reply = await self._post_form(
            "/set_manual",
            {
                "ch": relay,
                "state": "true" if state_on else "false",
                "temp": "true" if temporary else "false",
            },
        )
        return self._parse_manual(reply)

    async def async_toggle_relay(self, relay: int, *, permanent: bool = False) -> None:
        await self.async_set_params({f"mode_active_R{relay}": "2" if permanent else "1"})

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
        state = channels[relay].state if relay in channels else None
        if state != ("ON" if target_on else "OFF"):
            raise TsdawError(f"relay {relay} did not switch, device says {state}")

    async def async_get_astro(self, date: str) -> dict[str, Any]:
        return await self._request_json("GET", "/get_astro", params={"date": date})

    async def async_get_time_programs(self) -> list[dict[str, Any]]:
        data = await self._request_json("GET", "/get_time_programs")
        return data.get("time_programs", [])

    async def async_get_program_schedule(self) -> list[dict[str, Any]]:
        data = await self._request_json("GET", "/get_program_schedule")
        return data.get("time_programs", [])

    async def async_get_program_history(self) -> list[dict[str, Any]]:
        data = await self._request_json("GET", "/get_program_history")
        return data.get("time_programs", [])

    async def async_get_holidays(self) -> list[dict[str, Any]]:
        data = await self._request_json("GET", "/get_holidays")
        return data.get("holidays", [])

    async def async_save_program(self, fields: Mapping[str, Any]) -> None:
        """Create (program_id 0) or replace one time program.

        Fields mirror the web UI form: program_id, channel, repeat,
        output-action, pulse, on, off, s_with, s_date, s_time and day-1..day-7.
        """
        await self._post_form("/save_program", fields)

    async def async_delete_program(self, program_id: int) -> None:
        await self._post_form("/delete_program", {"program_id": program_id})

    async def async_delete_all_programs(self) -> None:
        await self._post_form("/delete_all_programs", {})

    def _parse_manual(self, text: str) -> dict[int, ManualChannel]:
        channels: dict[int, ManualChannel] = {}
        for i, chunk in enumerate(filter(None, text.strip().split(";"))):
            fields = chunk.split(",")
            if len(fields) < 2:
                raise TsdawResponseError(f"unexpected manual reply: {text!r}")
            channels[i + 1] = ManualChannel(
                state=fields[0].upper(),
                mode=fields[1],
                action=fields[2] if len(fields) > 2 else "0",
                elapsed=_to_int(fields[3]) if len(fields) > 3 else None,
                duration=_to_int(fields[4]) if len(fields) > 4 else None,
            )
        if not channels:
            raise TsdawResponseError(f"unexpected manual reply: {text!r}")
        return channels


def _to_int(value: str) -> int | None:
    try:
        return int(value)
    except ValueError:
        return None
