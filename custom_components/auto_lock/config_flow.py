"""Config and options flow for Auto Lock."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import (
    CONF_DAYS,
    CONF_DELAY,
    CONF_DOOR_CLOSED_DELAY,
    CONF_DOOR_SENSOR,
    CONF_END_TIME,
    CONF_LOCK,
    CONF_REQUIRE_DOOR_CLOSED,
    CONF_RETRIES,
    CONF_RETRY_INTERVAL,
    CONF_START_TIME,
    DEFAULT_DELAY,
    DEFAULT_DOOR_CLOSED_DELAY,
    DEFAULT_END,
    DEFAULT_RETRIES,
    DEFAULT_RETRY_INTERVAL,
    DEFAULT_START,
    DOMAIN,
    WEEKDAYS,
)


def _seconds(max_value: int, min_value: int = 0) -> sel.NumberSelector:
    return sel.NumberSelector(
        sel.NumberSelectorConfig(
            min=min_value,
            max=max_value,
            step=1,
            mode=sel.NumberSelectorMode.BOX,
            unit_of_measurement="s",
        )
    )


def _schema(d: dict[str, Any], with_lock: bool) -> vol.Schema:
    fields: dict = {}
    if with_lock:
        fields[vol.Required(CONF_LOCK, default=d.get(CONF_LOCK))] = sel.EntitySelector(
            sel.EntitySelectorConfig(domain="lock")
        )
    door = d.get(CONF_DOOR_SENSOR)
    fields[
        vol.Optional(CONF_DOOR_SENSOR, **({"description": {"suggested_value": door}}))
    ] = sel.EntitySelector(sel.EntitySelectorConfig(domain="binary_sensor"))
    fields.update(
        {
            vol.Required(CONF_DELAY, default=d.get(CONF_DELAY, DEFAULT_DELAY)): _seconds(
                86400
            ),
            vol.Required(
                CONF_REQUIRE_DOOR_CLOSED, default=d.get(CONF_REQUIRE_DOOR_CLOSED, True)
            ): sel.BooleanSelector(),
            vol.Required(
                CONF_DOOR_CLOSED_DELAY,
                default=d.get(CONF_DOOR_CLOSED_DELAY, DEFAULT_DOOR_CLOSED_DELAY),
            ): _seconds(3600),
            vol.Required(
                CONF_START_TIME, default=d.get(CONF_START_TIME, DEFAULT_START)
            ): sel.TimeSelector(),
            vol.Required(
                CONF_END_TIME, default=d.get(CONF_END_TIME, DEFAULT_END)
            ): sel.TimeSelector(),
            vol.Required(CONF_DAYS, default=d.get(CONF_DAYS, WEEKDAYS)): sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=WEEKDAYS,
                    multiple=True,
                    translation_key="days",
                    mode=sel.SelectSelectorMode.LIST,
                )
            ),
            vol.Required(
                CONF_RETRIES, default=d.get(CONF_RETRIES, DEFAULT_RETRIES)
            ): _seconds(20),
            vol.Required(
                CONF_RETRY_INTERVAL,
                default=d.get(CONF_RETRY_INTERVAL, DEFAULT_RETRY_INTERVAL),
            ): _seconds(3600, 5),
        }
    )
    return vol.Schema(fields)


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    for key in (CONF_DELAY, CONF_DOOR_CLOSED_DELAY, CONF_RETRIES, CONF_RETRY_INTERVAL):
        user_input[key] = int(user_input[key])
    return user_input


class AutoLockConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_LOCK])
            self._abort_if_unique_id_configured()
            if not user_input.get(CONF_DAYS):
                errors[CONF_DAYS] = "no_days"
            else:
                state = self.hass.states.get(user_input[CONF_LOCK])
                title = state.name if state else user_input[CONF_LOCK]
                return self.async_create_entry(
                    title=f"Auto lock {title}", data=_clean(user_input)
                )
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}, with_lock=True),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AutoLockOptionsFlow()


class AutoLockOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            if not user_input.get(CONF_DAYS):
                errors[CONF_DAYS] = "no_days"
            else:
                user_input.setdefault(CONF_DOOR_SENSOR, None)
                return self.async_create_entry(data=_clean(user_input))
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(user_input or current, with_lock=False),
            errors=errors,
        )
