"""Tests for setting up and unloading the integration."""

from __future__ import annotations

from datetime import timedelta

from aiocomfoconnect.const import ConnectionState
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.comfoconnect_airflow.const import CONF_BRIDGE_UUID, DOMAIN

from .common import BRIDGE_UUID, FakeUnit, poll


async def test_unload(hass: HomeAssistant, airflow_entry: MockConfigEntry, comfoconnect_entry: MockConfigEntry) -> None:
    """Unloading leaves the ComfoConnect integration and its session alone."""
    assert airflow_entry.state is ConfigEntryState.LOADED

    assert await hass.config_entries.async_unload(airflow_entry.entry_id)
    await hass.async_block_till_done()

    assert airflow_entry.state is ConfigEntryState.NOT_LOADED
    assert comfoconnect_entry.state is ConfigEntryState.LOADED


async def test_retry_until_the_session_is_up(
    hass: HomeAssistant, comfoconnect_entry: MockConfigEntry, unit: FakeUnit, freezer: FrozenDateTimeFactory
) -> None:
    """While the ComfoConnect integration has no session, setup is retried, without a request to the bridge."""
    unit.connection_state = ConnectionState.DISCONNECTED
    entry = MockConfigEntry(domain=DOMAIN, unique_id=BRIDGE_UUID, data={CONF_BRIDGE_UUID: BRIDGE_UUID})
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert unit.requests == []

    unit.connection_state = ConnectionState.CONNECTED
    await poll(hass, freezer, timedelta(minutes=1))
    assert entry.state is ConfigEntryState.LOADED
