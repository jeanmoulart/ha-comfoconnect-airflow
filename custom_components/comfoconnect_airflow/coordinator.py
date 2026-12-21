"""Read and write the airflow of each fan speed through the ComfoConnect integration's session."""

from __future__ import annotations

import asyncio
import dataclasses
import logging

from aiocomfoconnect import ComfoConnect
from aiocomfoconnect.exceptions import AioComfoConnectError, ComfoConnectRmiError
from aiocomfoconnect.properties import PropertyConstraints
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import AIRFLOW_PROPERTIES, CONF_BRIDGE_UUID, DOMAIN, PARENT_DOMAIN, UPDATE_INTERVAL

# Right after a write, the unit refuses requests for a moment (RMI error 52): wait this long before each read back.
READ_BACK_DELAYS = (1, 2, 4)

_LOGGER = logging.getLogger(__name__)


def loaded_bridges(hass: HomeAssistant) -> dict[str, ConfigEntry]:
    """Return the loaded ComfoConnect entries by bridge UUID, for those that share an aiocomfoconnect session."""
    return {
        entry.runtime_data.uuid: entry
        for entry in hass.config_entries.async_entries(PARENT_DOMAIN)
        if entry.state is ConfigEntryState.LOADED and isinstance(getattr(entry, "runtime_data", None), ComfoConnect)
    }


class BridgeUnavailable(HomeAssistantError):
    """The ComfoConnect integration has no session with the bridge."""


class AirflowCoordinator(DataUpdateCoordinator[dict[str, PropertyConstraints]]):
    """Poll the four airflows in one request; read their limits again when something may have changed them."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator for the bridge of this entry."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.bridge_uuid: str = entry.data[CONF_BRIDGE_UUID]
        self._limits_stale = True

    def _bridge(self) -> ComfoConnect:
        """Return the session of the ComfoConnect integration, looked up each time since a reload replaces it."""
        entry = loaded_bridges(self.hass).get(self.bridge_uuid)
        # The ComfoConnect integration tells whether its session is up; without that, a request would only time out.
        if entry is None or not getattr(entry.runtime_data, "is_available", True):
            raise BridgeUnavailable(translation_domain=DOMAIN, translation_key="bridge_unavailable")
        return entry.runtime_data

    async def _async_update_data(self) -> dict[str, PropertyConstraints]:
        """Read the four values; read their limits too on the first poll, after a write or when a value changed."""
        try:
            bridge = self._bridge()
            if self.data is not None and not self._limits_stale:
                values = await bridge.get_properties(list(AIRFLOW_PROPERTIES.values()))
                if all(self.data[key].value == value for key, value in zip(AIRFLOW_PROPERTIES, values, strict=True)):
                    return self.data
                # Changed on the unit or in the app. The limits of one speed may depend on the others.
            data = await self._read_all(bridge)
        except (AioComfoConnectError, BridgeUnavailable, ValueError) as err:
            self._limits_stale = True
            raise UpdateFailed(f"Could not read the airflows: {err}") from err
        self._limits_stale = False
        return data

    @staticmethod
    async def _read_all(bridge: ComfoConnect) -> dict[str, PropertyConstraints]:
        """Read the four airflows with their limits, one request each."""
        return {key: await bridge.get_property_constraints(prop) for key, prop in AIRFLOW_PROPERTIES.items()}

    async def async_set_airflow(self, key: str, value: int) -> None:
        """Write the airflow of one speed, show it, then read all four back with their limits."""
        bridge = self._bridge()
        try:
            await bridge.set_property(AIRFLOW_PROPERTIES[key], value)
        except (AioComfoConnectError, ValueError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="write_failed", translation_placeholders={"error": str(err)}
            ) from err
        finally:
            self._limits_stale = True
        # Show the value the unit accepted; this also moves the next poll after the read back.
        self.async_set_updated_data({**self.data, key: dataclasses.replace(self.data[key], value=value)})
        for delay in READ_BACK_DELAYS:
            await asyncio.sleep(delay)
            try:
                data = await self._read_all(bridge)
            except ComfoConnectRmiError:
                continue
            except (AioComfoConnectError, ValueError) as err:
                _LOGGER.debug("Could not read the airflows back: %s", err)
                return
            self._limits_stale = False
            self.async_set_updated_data(data)
            return
        # Still refused: the next poll reads them, with their limits.
