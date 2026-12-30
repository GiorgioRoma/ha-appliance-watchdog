"""Configure one watchdog per controlled outlet."""
from homeassistant import config_entries
from homeassistant.helpers import selector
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
    async def async_step_user(self, user_input=None):
        if user_input is not None:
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
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("outlet"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="switch")
            ),
            **appliance_fields(DEFAULTS),
        }))

    async def async_step_reconfigure(self, user_input=None):
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            data = {**subentry.data, "notify": [], **user_input}
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=data["name"], data=data
            )
        return self.async_show_form(step_id="reconfigure", data_schema=vol.Schema(
            appliance_fields({**DEFAULTS, **subentry.data})
        ))


def appliance_fields(values):
    return {
        vol.Required("name", description={"suggested_value": values.get("name")}): str,
        vol.Required("power", description={"suggested_value": values.get("power")}): (
            selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", device_class="power"))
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
