"""A ComfoAir Q behind its LAN C bridge, without a network, and the test helpers of both test packages."""

from __future__ import annotations

from datetime import timedelta

from aiocomfoconnect import ComfoConnect
from aiocomfoconnect.const import ConnectionState
from aiocomfoconnect.exceptions import AioComfoConnectTimeout, ComfoConnectRmiError
from aiocomfoconnect.properties import Property, PropertyConstraints
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant

try:
    from pytest_homeassistant.common import (
        MockConfigEntry,
        MockModule,
        async_fire_time_changed,
        mock_config_flow,
        mock_integration,
        mock_platform,
    )
except ImportError:  # Before Home Assistant 2026.11 there is only the community test package.
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        MockModule,
        async_fire_time_changed,
        mock_config_flow,
        mock_integration,
        mock_platform,
    )

__all__ = ["MockConfigEntry", "MockModule", "mock_config_flow", "mock_integration", "mock_platform"]

BRIDGE_UUID = "00000000000000000000000000000001"
OTHER_BRIDGE_UUID = "00000000000000000000000000000002"

# The airflow of each fan speed with its limits, by property ID, as a ComfoAir Q600 reports them.
UNIT_SETTINGS = {
    0x03: (90, 60, 260),  # away
    0x04: (260, 60, 280),  # low
    0x05: (280, 60, 585),  # medium
    0x06: (335, 280, 585),  # high
}
STEP = 5


class FakeUnit(ComfoConnect):
    """Answer like the unit: values in one request, limits one property at a time, busy for a moment after a write."""

    # A property in the library; a plain attribute here, so that a test can drop the session.
    connection_state = ConnectionState.CONNECTED

    def __init__(self, uuid: str = BRIDGE_UUID) -> None:
        """Start with the unit's settings. Nothing connects: the parent class isn't initialized."""
        self.uuid = uuid
        self.settings = {prop_id: list(setting) for prop_id, setting in UNIT_SETTINGS.items()}
        self.requests: list[str] = []
        self.silent = False
        self.refuse_writes = False
        self.busy_after_write = 0
        self._busy = 0

    def _answer(self) -> None:
        if self.silent:
            raise AioComfoConnectTimeout("Timeout while waiting for response from bridge")
        if self._busy:
            self._busy -= 1
            raise ComfoConnectRmiError("RMI_ERROR 52")

    async def get_properties(self, props: list[Property], node_id: int | None = None) -> list[int]:
        """Return the values of the properties, in one request."""
        self.requests.append("values")
        self._answer()
        return [self.settings[prop.property_id][0] for prop in props]

    async def get_property_constraints(self, prop: Property, node_id: int | None = None) -> PropertyConstraints:
        """Return the value of one property with its limits."""
        self.requests.append(f"limits {prop.property_id}")
        self._answer()
        value, minimum, maximum = self.settings[prop.property_id]
        return PropertyConstraints(value=value, minimum=minimum, maximum=maximum, step=STEP)

    async def set_property(self, prop: Property, value: int, node_id: int | None = None) -> None:
        """Write one property; the unit then refuses the next requests for a moment."""
        self.requests.append(f"write {prop.property_id}={value}")
        self._answer()
        if self.refuse_writes:
            raise ComfoConnectRmiError("RMI_ERROR 33")
        self.settings[prop.property_id][0] = value
        self._busy = self.busy_after_write


async def poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory, interval: timedelta) -> None:
    """Move the clock forward and let the update run."""
    freezer.tick(interval)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
