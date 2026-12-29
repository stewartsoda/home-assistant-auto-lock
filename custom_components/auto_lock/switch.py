"""Enable/disable switch per Auto Lock instance."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .controller import AutoLockController


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([AutoLockSwitch(hass.data[DOMAIN][entry.entry_id], entry)])


class AutoLockSwitch(RestoreEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_icon = "mdi:lock-clock"

    def __init__(self, controller: AutoLockController, entry: ConfigEntry) -> None:
        self._controller = controller
        self._attr_name = entry.title
        self._attr_unique_id = f"{entry.entry_id}_enabled"

    @property
    def is_on(self) -> bool:
        return self._controller.enabled

    @property
    def extra_state_attributes(self) -> dict:
        nxt = self._controller.next_action
        return {
            "lock_entity": self._controller.lock_id,
            "door_sensor": self._controller.door_id,
            "next_lock_at": nxt.isoformat() if nxt else None,
        }

    async def async_added_to_hass(self) -> None:
        last = await self.async_get_last_state()
        if last is not None and last.state == "off":
            self._controller.async_set_enabled(False)
        self._controller.async_add_listener(self.async_write_ha_state)

    async def async_turn_on(self, **kwargs) -> None:
        self._controller.async_set_enabled(True)

    async def async_turn_off(self, **kwargs) -> None:
        self._controller.async_set_enabled(False)
