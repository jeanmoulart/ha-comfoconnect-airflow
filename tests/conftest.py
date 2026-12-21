"""Fixtures: the ComfoConnect integration with a fake unit, and this integration set up on top of it."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntry, ConfigFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from custom_components.comfoconnect_airflow import coordinator
from custom_components.comfoconnect_airflow.const import CONF_BRIDGE_UUID, DOMAIN, PARENT_DOMAIN

from .common import (
    BRIDGE_UUID,
    FakeUnit,
    MockConfigEntry,
    MockModule,
    mock_config_flow,
    mock_integration,
    mock_platform,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the integration from custom_components; the older test package needs it asked for."""


@pytest.fixture(autouse=True)
def no_read_back_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read back at once after a write."""
    monkeypatch.setattr(coordinator, "READ_BACK_DELAYS", (0, 0, 0))


@pytest.fixture
def sessions() -> dict[str, Any]:
    """The session the ComfoConnect integration keeps for each bridge, by bridge UUID."""
    return {BRIDGE_UUID: FakeUnit()}


@pytest.fixture
def unit(sessions: dict[str, Any]) -> FakeUnit:
    """The unit behind the first bridge."""
    return sessions[BRIDGE_UUID]


class ComfoConnectFlow(ConfigFlow):
    """The ComfoConnect integration's config flow, which Home Assistant needs to load its entries."""

    VERSION = 1


@pytest.fixture(autouse=True)
def comfoconnect_integration(hass: HomeAssistant, sessions: dict[str, Any]) -> Generator[None]:
    """Stand in for the ComfoConnect integration: its entries keep the session and own the unit's device."""

    async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
        entry.runtime_data = sessions[entry.unique_id]
        dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(PARENT_DOMAIN, entry.unique_id)},
            name="ComfoAirQ",
            manufacturer="Zehnder",
            model="ComfoAir Q600",
        )
        return True

    async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
        return True

    # A custom integration, like the real one.
    mock_integration(
        hass,
        MockModule(PARENT_DOMAIN, async_setup_entry=async_setup_entry, async_unload_entry=async_unload_entry),
        built_in=False,
    )
    mock_platform(hass, f"{PARENT_DOMAIN}.config_flow", None)
    with mock_config_flow(PARENT_DOMAIN, ComfoConnectFlow):
        yield


async def add_comfoconnect_entry(hass: HomeAssistant, uuid: str, title: str) -> MockConfigEntry:
    """Set up a ComfoConnect entry, titled with the bridge's address as that integration does."""
    entry = MockConfigEntry(domain=PARENT_DOMAIN, title=title, unique_id=uuid)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def comfoconnect_entry(hass: HomeAssistant, unit: FakeUnit) -> MockConfigEntry:
    """The ComfoConnect entry of the first bridge, loaded."""
    return await add_comfoconnect_entry(hass, BRIDGE_UUID, "192.0.2.10")


@pytest.fixture
async def airflow_entry(hass: HomeAssistant, comfoconnect_entry: MockConfigEntry) -> MockConfigEntry:
    """This integration's entry for the first bridge, loaded."""
    entry = MockConfigEntry(
        domain=DOMAIN, title=comfoconnect_entry.title, unique_id=BRIDGE_UUID, data={CONF_BRIDGE_UUID: BRIDGE_UUID}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
