"""Configure one watchdog per controlled outlet."""
from homeassistant import config_entries
from homeassistant.helpers import entity_registry as er, selector
import voluptuous as vol

DOMAIN = "appliance_watchdog"

DEFAULTS = {
    "mode": "observe", "threshold": 10, "low_minutes": 50,
    "off_minutes": 5, "alarm_minutes": 80, "max_attempts": 2,
}


def settings(values, *, external_maintenance=False):
    fields = {
        vol.Required("mode", default=values["mode"]): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["observe", "restore", "cycle"],
                translation_key="operating_mode",
                mode=selector.SelectSelectorMode.LIST,
            )
        )
    }
    for key, maximum in {
        "threshold": 10000, "low_minutes": 1440, "off_minutes": 60,
        "alarm_minutes": 1440, "max_attempts": 10,
    }.items():
        config = selector.NumberSelectorConfig(
            min=1, max=maximum, step=1,
            mode=selector.NumberSelectorMode.BOX,
        )
        if key != "max_attempts":
            config["unit_of_measurement"] = "W" if key == "threshold" else "min"
        fields[vol.Required(key, default=values[key])] = selector.NumberSelector(config)
    if external_maintenance:
        fields[vol.Optional(
            "maintenance", description={"suggested_value": values["maintenance"]}
        )] = selector.EntitySelector(selector.EntitySelectorConfig(domain="input_boolean"))
    fields[vol.Optional("notify", description={"suggested_value": values.get("notify", [])})] = (
        selector.EntitySelector(selector.EntitySelectorConfig(domain="notify", multiple=True))
    )
    return fields


class WatchdogConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id("manager")
        if any(entry.unique_id == "manager" for entry in self._async_current_entries()):
            return self.async_abort(reason="manager_exists")
        if user_input is not None:
            return self.async_create_entry(title="Appliance Watchdog", data={})
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))

    @classmethod
    def async_get_supported_subentry_types(cls, config_entry):
        return {} if "outlet" in config_entry.data else {"appliance": ApplianceFlow}

    @staticmethod
    def async_get_options_flow(config_entry):
        return WatchdogOptionsFlow()

    @staticmethod
    def async_supports_options_flow(config_entry):
        return "outlet" in config_entry.data


class ApplianceFlow(config_entries.ConfigSubentryFlow):
    def _generated_power_entities(self):
        registry = er.async_get(self.hass)
        return [
            entity.entity_id
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            if entity.translation_key == "monitored_power"
        ]

    async def async_step_user(self, user_input=None):
        excluded = self._generated_power_entities()
        errors = {}
        if user_input is not None and user_input["power"] in excluded:
            errors["power"] = "generated_power"
        elif user_input is not None:
            outlet = user_input["outlet"]
            if any(
                entry.data.get("outlet") == outlet
                or any(sub.data.get("outlet") == outlet for sub in entry.subentries.values())
                for entry in self.hass.config_entries.async_entries(DOMAIN)
            ):
                return self.async_abort(reason="already_configured")
            return self.async_create_entry(
                title=user_input["name"], data=user_input, unique_id=outlet
            )
        values = {**DEFAULTS, **(user_input or {})}
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("outlet", description={"suggested_value": values.get("outlet")}): (
                selector.EntitySelector(selector.EntitySelectorConfig(domain="switch"))
            ),
            **appliance_fields(values, excluded),
        }))

    async def async_step_reconfigure(self, user_input=None):
        subentry = self._get_reconfigure_subentry()
        excluded = self._generated_power_entities()
        errors = {}
        if user_input is not None and user_input["power"] in excluded:
            errors["power"] = "generated_power"
        elif user_input is not None:
            data = {**subentry.data, "notify": [], **user_input}
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=data["name"], data=data
            )
        values = {**DEFAULTS, **subentry.data, **(user_input or {})}
        return self.async_show_form(step_id="reconfigure", errors=errors, data_schema=vol.Schema(
            appliance_fields(values, excluded)
        ))


def appliance_fields(values, excluded):
    power = values.get("power")
    return {
        vol.Required("name", description={"suggested_value": values.get("name")}): str,
        vol.Required("power", description={"suggested_value": None if power in excluded else power}): (
            selector.EntitySelector(selector.EntitySelectorConfig(
                domain="sensor", device_class="power", exclude_entities=excluded
            ))
        ),
        **settings(values),
    }


class WatchdogOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data={
                "maintenance": "", "notify": [], **user_input,
            })
        values = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=vol.Schema(
            settings(values, external_maintenance=bool(values.get("maintenance")))
        ))
