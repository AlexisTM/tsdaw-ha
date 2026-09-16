"""Config flow and settings dialog for the TECO TSDAW integration."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, DEGREE, UnitOfTime
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    Selector,
    TextSelector,
    TimeSelector,
)

from .api import TsdawClient, TsdawError
from .const import (
    ASTRO_ACTIONS,
    ASTRO_OUTPUTS,
    CONF_OVERRIDE_MODE,
    CYCLE_STARTS,
    DEFAULT_OVERRIDE_MODE,
    DOMAIN,
    FIRST_DAYS,
    LANGUAGES,
    LOCATION_SOURCES,
    LOCKED_STATES,
    OVERRIDE_PERMANENT,
    OVERRIDE_TEMPORARY,
    RELAYS,
    SUMMER_TIME,
    TIME_FORMATS,
    TIMEZONE_REGIONS,
    WEEKDAYS,
)
from .coordinator import TsdawConfigEntry

USER_SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})

INTEGRATION_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_OVERRIDE_MODE, default=DEFAULT_OVERRIDE_MODE): SelectSelector(
            SelectSelectorConfig(
                options=[OVERRIDE_TEMPORARY, OVERRIDE_PERMANENT],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=CONF_OVERRIDE_MODE,
            )
        )
    }
)


@dataclass(frozen=True, kw_only=True)
class Field:
    """A dialog field backed by one or more get_params names, `{r}` = relay."""

    key: str
    selector: Selector
    params: tuple[str, ...]
    decode: Callable[[list[str | None]], Any]
    encode: Callable[[Any], list[str]]

    def names(self, relay: int | None) -> list[str]:
        return [p.format(r=relay) for p in self.params]

    def current(self, params: Mapping[str, str], relay: int | None) -> Any:
        return self.decode([params.get(n) for n in self.names(relay)])

    def changes(self, value: Any, relay: int | None) -> dict[str, str]:
        return dict(zip(self.names(relay), self.encode(value), strict=True))


@dataclass(frozen=True, kw_only=True)
class Group:
    """Fields shown together; with a key they become a collapsible section."""

    fields: tuple[Field, ...]
    key: str | None = None
    collapsed: bool = False


type Form = tuple[Group, ...]


def _enum(
    key: str, param: str, options: dict[str, str], *, translation_key: str | None = None
) -> Field:
    return Field(
        key=key,
        params=(param,),
        selector=SelectSelector(
            SelectSelectorConfig(
                options=list(options.values()),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=translation_key or key,
            )
        ),
        decode=lambda raw: options.get(raw[0] or ""),
        encode=lambda value: [next(k for k, v in options.items() if v == value)],
    )


def _number(
    key: str,
    param: str,
    minimum: float,
    maximum: float,
    *,
    step: float = 1,
    unit: str | None = None,
) -> Field:
    integer = float(step).is_integer()
    config = NumberSelectorConfig(
        min=minimum, max=maximum, step=step, mode=NumberSelectorMode.BOX
    )
    if unit is not None:
        config["unit_of_measurement"] = unit
    return Field(
        key=key,
        params=(param,),
        selector=NumberSelector(config),
        decode=lambda raw: _to_number(raw[0]),
        encode=lambda value: [str(int(round(value))) if integer else f"{value:g}"],
    )


def _text(key: str, param: str) -> Field:
    return Field(
        key=key,
        params=(param,),
        selector=TextSelector(),
        decode=lambda raw: raw[0],
        encode=lambda value: [value],
    )


def _time(key: str, param: str) -> Field:
    # device stores HH:MM, the time selector speaks HH:MM:SS
    return Field(
        key=key,
        params=(param,),
        selector=TimeSelector(),
        decode=lambda raw: f"{raw[0]}:00" if raw[0] else None,
        encode=lambda value: [value[:5]],
    )


def _bool(key: str, param: str) -> Field:
    return Field(
        key=key,
        params=(param,),
        selector=BooleanSelector(),
        decode=lambda raw: (raw[0] or "").lower() == "true",
        encode=lambda value: ["true" if value else "false"],
    )


def _weekdays(key: str, param: str) -> Field:
    """Seven day<d> booleans of the device as one weekday multi-select."""
    return Field(
        key=key,
        params=tuple(param.format(d=d, r="{r}") for d in range(1, 8)),
        selector=SelectSelector(
            SelectSelectorConfig(
                options=list(WEEKDAYS),
                multiple=True,
                mode=SelectSelectorMode.LIST,
                translation_key="weekday",
            )
        ),
        decode=lambda raw: [
            day for day, v in zip(WEEKDAYS, raw, strict=True) if (v or "").lower() == "true"
        ],
        encode=lambda value: ["true" if day in value else "false" for day in WEEKDAYS],
    )


def _to_number(raw: str | None) -> int | float | None:
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except ValueError:
        try:
            return float(raw)
        except ValueError:
            return None


# ranges are the limits of the device web UI
DEVICE_FORM: Form = (
    Group(fields=(_enum("language", "language", LANGUAGES),)),
    Group(
        key="location",
        fields=(
            _enum("location_source", "location", LOCATION_SOURCES),
            _number("latitude", "latitude", -90, 90, step=0.01, unit=DEGREE),
            _number("longitude", "longitude", -180, 180, step=0.01, unit=DEGREE),
        ),
    ),
    Group(
        key="clock",
        fields=(
            _enum("time_format", "time_form", TIME_FORMATS),
            _enum("first_day_of_week", "first_day_of_week", FIRST_DAYS, translation_key="weekday"),
            _enum("summer_time", "summer_time", SUMMER_TIME),
            _enum("timezone_region", "timezone_region", TIMEZONE_REGIONS),
            _number("time_correction", "time_correction", -20, 20),
        ),
    ),
    Group(
        key="ntp",
        collapsed=True,
        fields=(
            _text("ntp_server", "ntp_server"),
            _number("ntp_update_interval", "ntp_time_update", 2, 2880, unit=UnitOfTime.MINUTES),
        ),
    ),
)

RELAY_FORM: Form = (
    Group(
        fields=(
            _text("name", "label_R{r}"),
            _enum("locked_state", "mode_manual_R{r}", LOCKED_STATES),
        ),
    ),
    Group(
        key="astro",
        fields=(
            _enum("sunset_action", "astro_set_mode_R{r}", ASTRO_ACTIONS, translation_key="astro_action"),
            _weekdays("sunset_days", "astro_set_day{d}_R{r}"),
            _number("sunset_offset", "sunset_offset_R{r}", -359, 359, unit=UnitOfTime.MINUTES),
            _enum("sunrise_action", "astro_rise_mode_R{r}", ASTRO_ACTIONS, translation_key="astro_action"),
            _weekdays("sunrise_days", "astro_rise_day{d}_R{r}"),
            _number("sunrise_offset", "sunrise_offset_R{r}", -359, 359, unit=UnitOfTime.MINUTES),
        ),
    ),
    Group(
        key="output",
        collapsed=True,
        fields=(
            _enum("astro_output", "astro_output_R{r}", ASTRO_OUTPUTS),
            _number("astro_pulse", "astro_pulse_R{r}", 1, 432000, unit=UnitOfTime.SECONDS),
            _number("astro_cycle_on", "astro_cycle_on_R{r}", 1, 120),
            _number("astro_cycle_off", "astro_cycle_off_R{r}", 1, 120),
            _enum("astro_cycle_start", "astro_cycle_start_R{r}", CYCLE_STARTS, translation_key="cycle_start"),
        ),
    ),
    Group(
        key="night",
        collapsed=True,
        fields=(
            _bool("night_interruption", "astro_intr_R{r}"),
            _time("off_time", "astro_intr_toff_R{r}"),
            _number("off_duration", "astro_intr_doff_R{r}", 5, 60),
            _time("on_time", "astro_intr_ton_R{r}"),
            _number("on_duration", "astro_intr_don_R{r}", 5, 60),
        ),
    ),
)


def form_schema(form: Form) -> vol.Schema:
    schema: dict[Any, Any] = {}
    for group in form:
        fields = {vol.Optional(f.key): f.selector for f in group.fields}
        if group.key is None:
            schema.update(fields)
        else:
            schema[vol.Required(group.key)] = section(
                vol.Schema(fields), {"collapsed": group.collapsed}
            )
    return vol.Schema(schema)


def form_param_names(form: Form, relay: int | None) -> list[str]:
    return [n for g in form for f in g.fields for n in f.names(relay)]


def form_values(form: Form, params: Mapping[str, str], relay: int | None) -> dict[str, Any]:
    """Current device values shaped like the dialog input, unknowns left out."""
    values: dict[str, Any] = {}
    for group in form:
        found = {
            f.key: v for f in group.fields if (v := f.current(params, relay)) is not None
        }
        if group.key is None:
            values.update(found)
        else:
            values[group.key] = found
    return values


def form_changes(form: Form, user_input: Mapping[str, Any], relay: int | None) -> dict[str, str]:
    """Dialog input back to get_params name -> raw value."""
    changes: dict[str, str] = {}
    for group in form:
        values = user_input if group.key is None else user_input.get(group.key, {})
        for f in group.fields:
            if f.key in values:
                changes.update(f.changes(values[f.key], relay))
    return changes


class TsdawConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            self._async_abort_entries_match({CONF_HOST: host})
            client = TsdawClient(host, async_get_clientsession(self.hass))
            try:
                params = await client.async_get_params(["fw_version"])
            except TsdawError:
                errors["base"] = "cannot_connect"
            else:
                if "fw_version" not in params:
                    errors["base"] = "not_tsdaw"
                else:
                    return self.async_create_entry(
                        title=f"TECO TSDAW ({host})",
                        data={CONF_HOST: host},
                    )
        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: TsdawConfigEntry) -> TsdawOptionsFlow:
        return TsdawOptionsFlow()


class TsdawOptionsFlow(OptionsFlowWithReload):
    """The Configure dialog: a menu, then one form per topic.

    Only the integration step stores Home Assistant options. The device and
    relay steps edit the switch's own settings: read fresh when the form opens,
    written back in a single /set_params call, nothing kept on the entry.
    """

    def __init__(self) -> None:
        self._relay: int | None = None
        self._current: dict[str, str] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["integration", "device", "relay_1", "relay_2"],
            description_placeholders=self._relay_names(),
        )

    async def async_step_integration(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={**self.config_entry.options, **user_input}
            )
        return self.async_show_form(
            step_id="integration",
            data_schema=self.add_suggested_values_to_schema(
                INTEGRATION_SCHEMA, self.config_entry.options
            ),
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_settings_form("device", DEVICE_FORM, None, user_input)

    async def async_step_relay_1(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._relay = 1
        return await self.async_step_relay()

    async def async_step_relay_2(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._relay = 2
        return await self.async_step_relay()

    async def async_step_relay(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_settings_form(
            "relay",
            RELAY_FORM,
            self._relay,
            user_input,
            {"relay": self._relay_names()[f"relay_{self._relay}"]},
        )

    async def _async_settings_form(
        self,
        step_id: str,
        form: Form,
        relay: int | None,
        user_input: dict[str, Any] | None,
        placeholders: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            changes = {
                name: value
                for name, value in form_changes(form, user_input, relay).items()
                if self._current.get(name) != value
            }
            try:
                if changes:
                    await self._client().async_set_params(changes)
            except TsdawError:
                errors["base"] = "cannot_connect"
            else:
                await self._async_refresh()
                return self.async_create_entry(data=self.config_entry.options)
            suggested: Mapping[str, Any] = user_input
        else:
            try:
                self._current = await self._client().async_get_params(
                    form_param_names(form, relay)
                )
            except TsdawError:
                return self.async_abort(reason="cannot_connect")
            suggested = form_values(form, self._current, relay)
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(form_schema(form), suggested),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _loaded(self) -> bool:
        return self.config_entry.state is ConfigEntryState.LOADED

    def _client(self) -> TsdawClient:
        if self._loaded():
            return self.config_entry.runtime_data.client
        return TsdawClient(
            self.config_entry.data[CONF_HOST], async_get_clientsession(self.hass)
        )

    async def _async_refresh(self) -> None:
        if self._loaded():
            await self.config_entry.runtime_data.async_request_refresh()

    def _relay_names(self) -> dict[str, str]:
        if self._loaded():
            coordinator = self.config_entry.runtime_data
            return {f"relay_{r}": coordinator.relay_label(r) for r in RELAYS}
        return {f"relay_{r}": f"Relay {r}" for r in RELAYS}
