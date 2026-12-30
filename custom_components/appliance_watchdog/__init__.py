"""Home Assistant adapter for the appliance watchdog."""
import asyncio
from dataclasses import asdict, replace
from datetime import timedelta
import logging
from math import isfinite

from homeassistant.components import persistent_notification
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util.dt import utcnow

from .config_flow import DEFAULTS, DOMAIN
from .logic import Memory, RETRY_SECONDS, VERIFY_SECONDS, decide

_LOGGER = logging.getLogger(__name__)


PLATFORMS = [Platform.SENSOR, Platform.SWITCH]


async def async_setup_entry(hass, entry):
    if "outlet" in entry.data:
        watchdogs = [Watchdog(hass, entry, entry.entry_id, entry.title, {**entry.data, **entry.options})]
    else:
        watchdogs = [
            Watchdog(hass, entry, sub.subentry_id, sub.title, sub.data, sub.subentry_id)
            for sub in entry.get_subentries_of_type("appliance")
        ]
        entry.async_on_unload(entry.add_update_listener(reload_manager))
    entry.runtime_data = watchdogs
    for watchdog in watchdogs:
        stored = await watchdog.store.async_load()
        if stored:
            watchdog.memory = Memory(**stored)
            watchdog.saved_memory = replace(watchdog.memory)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    for watchdog in watchdogs:
        entry.async_on_unload(
            async_track_time_interval(hass, watchdog.tick, timedelta(seconds=15))
        )
        entry.async_on_unload(async_track_state_change_event(
            hass, watchdog.settings["power"], watchdog.power_changed
        ))
    return True


async def reload_manager(hass, entry):
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    for watchdog in entry.runtime_data:
        async with watchdog.lock:
            watchdog.stopping = True
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unloaded:
        for watchdog in entry.runtime_data:
            watchdog.stopping = False
    return unloaded


class Watchdog:
    def __init__(self, hass, entry, identity, title, settings, subentry_id=None):
        self.hass = hass
        self.entry = entry
        self.identity = identity
        self.title = title
        self.subentry_id = subentry_id
        self.settings = {**DEFAULTS, **settings}
        self.store = Store(hass, 1, f"{DOMAIN}.{identity}")
        self.memory = Memory()
        self.saved_memory = Memory()
        self.lock = asyncio.Lock()
        self.stopping = False
        self.sensors = set()
        self.status = "starting"
        self.watts = None
        self.power_status = "waiting_for_sample"
        self.low_since = None
        self.bad_since = None
        self.telemetry_alarm = False
        self.reported_status = None

    def read_power(self, now, since=0):
        sample = self.hass.states.get(self.settings["power"])
        if sample is None:
            return None, "source_not_found"
        if sample.state in ("unknown", "unavailable"):
            return None, "source_unavailable"
        reported = sample.last_reported.timestamp()
        if reported < since:
            return None, "waiting_after_power_on"
        if now - reported >= 120:
            return None, "stale_sample"
        try:
            value = float(sample.state)
        except (ValueError, TypeError):
            return None, "invalid_sample"
        unit = sample.attributes.get("unit_of_measurement")
        if unit == "kW":
            value *= 1000
        elif unit != "W":
            return None, "unsupported_unit"
        if not isfinite(value) or value < 0:
            return None, "invalid_sample"
        return value, "valid"

    @callback
    def power_changed(self, event):
        now = utcnow().timestamp()
        power, _ = self.read_power(now)
        if power is None or power > self.settings["threshold"]:
            self.low_since = None

    async def save(self):
        try:
            await self.store.async_save(asdict(self.memory))
        except Exception:
            self.memory = replace(self.saved_memory)
            raise
        self.saved_memory = replace(self.memory)

    async def notice(self, key, message):
        persistent_notification.async_create(
            self.hass, message, title=self.title,
            notification_id=f"{DOMAIN}_{self.identity}_{key}",
        )
        targets = self.settings.get("notify")
        if targets:
            try:
                async with asyncio.timeout(10):
                    await self.hass.services.async_call(
                        "notify", "send_message", {"title": self.title, "message": message},
                        target={"entity_id": targets}, blocking=True,
                    )
            except Exception:
                _LOGGER.warning("Unable to deliver watchdog notification for %s", self.title, exc_info=True)

    async def command(self, action):
        try:
            async with asyncio.timeout(10):
                await self.hass.services.async_call(
                    "switch", action, {"entity_id": self.settings["outlet"]}, blocking=True
                )
        except Exception:
            _LOGGER.warning("Outlet command %s failed for %s", action, self.title, exc_info=True)

    async def tick(self, _time):
        if self.stopping or self.lock.locked():
            return
        async with self.lock:
            try:
                await self.check()
            finally:
                for sensor in self.sensors:
                    sensor.async_write_ha_state()

    async def check(self):
        now = utcnow().timestamp()
        settings = self.settings
        memory = self.memory
        state = self.hass.states.get(settings["outlet"])
        outlet = state.state if state else "unknown"
        off_for = now - state.last_changed.timestamp() if outlet == "off" else 0
        self.watts, self.power_status = self.read_power(
            now, state.last_changed.timestamp() if outlet == "on" else 0
        )
        maintenance_id = settings.get("maintenance")
        maintenance = memory.paused or bool(
            maintenance_id and not self.hass.states.is_state(maintenance_id, "off")
        )
        active_power = self.watts is not None and self.watts > settings["threshold"]
        if outlet != "on" or self.watts is None or active_power or maintenance:
            self.low_since = None
        elif self.low_since is None:
            self.low_since = now

        if self.watts is not None or maintenance:
            self.bad_since = None
            self.telemetry_alarm = False
        elif self.bad_since is None:
            self.bad_since = now
        elif not self.telemetry_alarm and now - self.bad_since >= settings["alarm_minutes"] * 60:
            self.telemetry_alarm = True
            await self.notice("telemetry", "Telemetria di potenza assente o non valida.")

        if memory.verify_until and now >= memory.verify_until:
            memory.verify_until = 0
            self.low_since = None
            await self.save()
            await self.notice("recovery", "Presa accesa in precedenza. Ripartenza non confermata entro 20 minuti.")
        if outlet == "on" and active_power and (memory.verify_until or memory.cycles):
            verified = bool(memory.verify_until)
            memory.verify_until = 0
            memory.cycles = 0
            await self.save()
            if verified:
                await self.notice("recovery", "Funzionamento rilevato da una lettura recente della potenza.")

        status = decide(
            memory, now=now, outlet=outlet, low_for=now - self.low_since if self.low_since else 0,
            off_for=off_for, mode=settings["mode"], maintenance=maintenance,
            off_seconds=settings["off_minutes"] * 60, low_seconds=settings["low_minutes"] * 60,
            limit=settings["max_attempts"],
        )
        self.status = status
        if status in ("turn_off", "schedule_restore"):
            memory.restore_at = now + settings["off_minutes"] * 60 if status == "turn_off" else now
            memory.on_attempts = 0
            memory.retry_at = 0
            if status == "turn_off":
                memory.cycles += 1
            await self.save()
            if status == "turn_off":
                await self.command("turn_off")
        elif status == "turn_on":
            memory.on_attempts += 1
            memory.retry_at = now + RETRY_SECONDS
            await self.save()
            await self.command("turn_on")
        elif status == "outlet_restored":
            sent_command = memory.on_attempts > 0
            memory.restore_at = memory.retry_at = 0
            memory.on_attempts = 0
            memory.verify_until = now + VERIFY_SECONDS
            await self.save()
            if sent_command:
                await self.notice("outlet", "Presa accesa. In attesa di conferma dall’assorbimento.")
        elif status != self.reported_status:
            warnings = {
                "restore_failed": "Presa ancora spenta. Tentativi di riaccensione esauriti.",
                "cycle_limit": "Basso consumo persistente. Limite dei riavvii automatici raggiunto.",
            }
            if memory.restore_at:
                warnings["outlet_unavailable"] = "Presa irraggiungibile durante il ripristino."
            if status in warnings:
                await self.notice("fault", warnings[status])
        self.reported_status = status
