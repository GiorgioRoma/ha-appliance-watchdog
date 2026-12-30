"""Status and power entities for each monitored appliance."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfPower


async def async_setup_entry(hass, entry, async_add_entities):
    for watchdog in entry.runtime_data:
        async_add_entities(
            [StatusSensor(watchdog), MonitoredPowerSensor(watchdog)],
            config_subentry_id=watchdog.subentry_id,
        )


class WatchdogSensor(SensorEntity):
    _attr_should_poll = False

    def __init__(self, watchdog):
        self.watchdog = watchdog
        self._attr_device_info = {
            "identifiers": {("appliance_watchdog", watchdog.identity)},
            "name": watchdog.title,
        }

    async def async_added_to_hass(self):
        self.watchdog.sensors.add(self)

    async def async_will_remove_from_hass(self):
        self.watchdog.sensors.discard(self)


class StatusSensor(WatchdogSensor):
    _attr_icon = "mdi:power-plug"
    _attr_translation_key = "watchdog_status"

    def __init__(self, watchdog):
        super().__init__(watchdog)
        self._attr_name = f"{watchdog.title} Watchdog"
        self._attr_unique_id = watchdog.identity

    @property
    def native_value(self):
        return self.watchdog.status

    @property
    def extra_state_attributes(self):
        memory = self.watchdog.memory
        return {
            "power_w": self.watchdog.watts,
            "source_entity": self.watchdog.settings["power"],
            "power_status": self.watchdog.power_status,
            "mode": self.watchdog.settings["mode"],
            "power_cycles": memory.cycles,
            "restore_attempts": memory.on_attempts,
            "restore_pending": bool(memory.restore_at),
            "telemetry_alarm": self.watchdog.telemetry_alarm,
        }


class MonitoredPowerSensor(WatchdogSensor):
    _attr_has_entity_name = True
    _attr_translation_key = "monitored_power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT

    def __init__(self, watchdog):
        super().__init__(watchdog)
        self._attr_unique_id = f"{watchdog.identity}_monitored_power"

    @property
    def available(self):
        return self.watchdog.watts is not None

    @property
    def native_value(self):
        return self.watchdog.watts

    @property
    def extra_state_attributes(self):
        return {"source_entity": self.watchdog.settings["power"]}
