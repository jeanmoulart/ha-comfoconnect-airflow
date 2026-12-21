"""Config flow for the ComfoConnect airflow integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_BRIDGE_UUID, DOMAIN
from .coordinator import loaded_bridges


class AirflowConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the airflows of a bridge that the ComfoConnect integration is connected to."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the bridge, or take the only one."""
        configured = {entry.unique_id for entry in self._async_current_entries(include_ignore=False)}
        bridges = {uuid: entry.title for uuid, entry in loaded_bridges(self.hass).items() if uuid not in configured}
        if not bridges:
            return self.async_abort(reason="already_configured" if configured else "no_bridges")

        if user_input is None and len(bridges) > 1:
            return self.async_show_form(
                step_id="user", data_schema=vol.Schema({vol.Required(CONF_BRIDGE_UUID): vol.In(bridges)})
            )

        uuid = user_input[CONF_BRIDGE_UUID] if user_input else next(iter(bridges))
        await self.async_set_unique_id(uuid)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=bridges[uuid], data={CONF_BRIDGE_UUID: uuid})
