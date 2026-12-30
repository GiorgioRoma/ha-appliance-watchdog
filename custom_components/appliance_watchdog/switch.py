"""A built-in maintenance pause for each monitored appliance."""
from homeassistant.components.switch import SwitchEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MaintenanceSwitch(entry.runtime_data)])


class MaintenanceSwitch(SwitchEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:tools"
    _attr_has_entity_name = True
    _attr_translation_key = "maintenance"

    def __init__(self, watchdog):
        self.watchdog = watchdog
        entry = watchdog.entry
        self._attr_unique_id = f"{entry.entry_id}_maintenance"
        self._attr_device_info = {
            "identifiers": {("appliance_watchdog", entry.entry_id)},
            "name": entry.title,
        }

    @property
    def is_on(self):
        return self.watchdog.memory.paused

    async def async_turn_on(self, **kwargs):
        await self._set_pause(True)

    async def async_turn_off(self, **kwargs):
        await self._set_pause(False)

    async def _set_pause(self, paused):
        async with self.watchdog.lock:
            self.watchdog.memory.paused = paused
            await self.watchdog.save()
        self.async_write_ha_state()
