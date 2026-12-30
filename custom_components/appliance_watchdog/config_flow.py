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
            selector.SelectSelectorConfig(options=[
                {"value": "observe", "label": "Solo osservazione"},
                {"value": "restore", "label": "Riaccendi presa spenta"},
                {"value": "cycle", "label": "Riaccendi e riavvia per basso consumo"},
            ])
        )
    }
    for key, maximum in {
        "threshold": 10000, "low_minutes": 1440, "off_minutes": 60,
        "alarm_minutes": 1440, "max_attempts": 10,
    }.items():
        fields[vol.Required(key, default=values[key])] = vol.All(
            vol.Coerce(int), vol.Range(min=1, max=maximum)
        )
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
        if user_input is not None:
            await self.async_set_unique_id(user_input["outlet"])
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=user_input["name"], data=user_input)
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("name"): str,
            vol.Required("outlet"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="switch")
            ),
            vol.Required("power"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            **settings(DEFAULTS),
        }))

    @staticmethod
    def async_get_options_flow(config_entry):
        return WatchdogOptionsFlow()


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
