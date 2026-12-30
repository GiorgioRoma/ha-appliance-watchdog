"""Status entity for each monitored appliance."""
from homeassistant.components.sensor import SensorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([StatusSensor(entry.runtime_data)])


class StatusSensor(SensorEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:power-plug"

    def __init__(self, watchdog):
        self.watchdog = watchdog
        self._attr_name = f"{watchdog.entry.title} Watchdog"
        self._attr_unique_id = watchdog.entry.entry_id
        self._attr_device_info = {
            "identifiers": {("appliance_watchdog", watchdog.entry.entry_id)},
            "name": watchdog.entry.title,
        }

    async def async_added_to_hass(self):
        self.watchdog.sensor = self

    async def async_will_remove_from_hass(self):
        self.watchdog.sensor = None

    @property
    def native_value(self):
        return self.watchdog.status

    @property
    def extra_state_attributes(self):
        memory = self.watchdog.memory
        return {
            "power_w": self.watchdog.watts,
            "mode": self.watchdog.settings["mode"],
            "power_cycles": memory.cycles,
            "restore_attempts": memory.on_attempts,
            "restore_pending": bool(memory.restore_at),
            "telemetry_alarm": self.watchdog.telemetry_alarm,
        }
