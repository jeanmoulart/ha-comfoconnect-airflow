"""Tests for the airflow numbers: reading, polling and writing."""

from __future__ import annotations

import pytest
from aiocomfoconnect.const import ConnectionState
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.number import ATTR_VALUE, SERVICE_SET_VALUE
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.comfoconnect_airflow.const import UPDATE_INTERVAL

from .common import BRIDGE_UUID, FakeUnit, poll

AWAY = "number.comfoairq_airflow_away"
LOW = "number.comfoairq_airflow_low"
MEDIUM = "number.comfoairq_airflow_medium"
HIGH = "number.comfoairq_airflow_high"
ALL_LIMITS = ["limits 3", "limits 4", "limits 5", "limits 6"]


async def set_airflow(hass: HomeAssistant, entity_id: str, value: int) -> None:
    """Set an airflow as the frontend does."""
    await hass.services.async_call(
        NUMBER_DOMAIN, SERVICE_SET_VALUE, {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: value}, blocking=True
    )


@pytest.mark.usefixtures("airflow_entry")
async def test_numbers(hass: HomeAssistant, entity_registry: er.EntityRegistry) -> None:
    """Each fan speed has a configuration number in m³/h, in a box, within the limits the unit reports."""
    expected = {AWAY: ("90", 60, 260), LOW: ("260", 60, 280), MEDIUM: ("280", 60, 585), HIGH: ("335", 280, 585)}
    for entity_id, (value, minimum, maximum) in expected.items():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.state == value
        assert state.attributes["min"] == minimum
        assert state.attributes["max"] == maximum
        assert state.attributes["step"] == 5
        assert state.attributes["mode"] == "box"
        assert state.attributes["unit_of_measurement"] == "m³/h"
        assert state.attributes["device_class"] == "volume_flow_rate"
        assert entity_registry.async_get(entity_id).entity_category is EntityCategory.CONFIG

    assert entity_registry.async_get(LOW).unique_id == f"{BRIDGE_UUID}-airflow_low"


@pytest.mark.usefixtures("airflow_entry")
async def test_device_named_like_the_unit(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, device_registry: dr.DeviceRegistry
) -> None:
    """The numbers' device takes the name, maker and model of the ComfoConnect integration's device."""
    device = device_registry.async_get(entity_registry.async_get(LOW).device_id)

    assert device.name == "ComfoAirQ"
    assert device.manufacturer == "Zehnder"
    assert device.model == "ComfoAir Q600"
    assert ("comfoconnect", BRIDGE_UUID) in device.identifiers


@pytest.mark.usefixtures("airflow_entry")
async def test_unchanged_poll(hass: HomeAssistant, unit: FakeUnit, freezer: FrozenDateTimeFactory) -> None:
    """A poll that finds nothing changed makes one request and doesn't write the states again."""
    reported = hass.states.get(LOW).last_reported
    unit.requests.clear()

    await poll(hass, freezer, UPDATE_INTERVAL)

    assert unit.requests == ["values"]
    assert hass.states.get(LOW).last_reported == reported


@pytest.mark.usefixtures("airflow_entry")
async def test_changed_on_the_unit(hass: HomeAssistant, unit: FakeUnit, freezer: FrozenDateTimeFactory) -> None:
    """A value changed on the unit is read with all the limits, since they depend on one another."""
    unit.settings[0x04] = [250, 60, 280]
    unit.settings[0x03][2] = 250
    unit.requests.clear()

    await poll(hass, freezer, UPDATE_INTERVAL)

    assert unit.requests == ["values", *ALL_LIMITS]
    assert hass.states.get(LOW).state == "250"
    assert hass.states.get(AWAY).attributes["max"] == 250


@pytest.mark.usefixtures("airflow_entry")
async def test_set_airflow(hass: HomeAssistant, unit: FakeUnit) -> None:
    """Setting an airflow writes it to the unit, then reads all four back with their limits."""
    unit.requests.clear()

    await set_airflow(hass, LOW, 250)

    assert unit.requests == ["write 4=250", *ALL_LIMITS]
    assert unit.settings[0x04][0] == 250
    assert hass.states.get(LOW).state == "250"


@pytest.mark.usefixtures("airflow_entry")
async def test_unit_busy_after_a_write(hass: HomeAssistant, unit: FakeUnit) -> None:
    """When the unit refuses the first read back, the next one gets the values, and the number stays available."""
    unit.busy_after_write = 1
    unit.requests.clear()

    await set_airflow(hass, LOW, 250)

    assert unit.requests == ["write 4=250", "limits 3", *ALL_LIMITS]
    assert hass.states.get(LOW).state == "250"


@pytest.mark.usefixtures("airflow_entry")
async def test_unit_busy_until_the_next_poll(
    hass: HomeAssistant, unit: FakeUnit, freezer: FrozenDateTimeFactory
) -> None:
    """When the unit refuses every read back, the written value shows, and the next poll reads the limits."""
    unit.busy_after_write = 3
    unit.requests.clear()

    await set_airflow(hass, LOW, 250)

    assert unit.requests == ["write 4=250", "limits 3", "limits 3", "limits 3"]
    assert hass.states.get(LOW).state == "250"

    unit.requests.clear()
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert unit.requests == ALL_LIMITS
    assert hass.states.get(LOW).state == "250"


@pytest.mark.usefixtures("airflow_entry")
async def test_write_refused(hass: HomeAssistant, unit: FakeUnit) -> None:
    """A write the unit refuses raises an error and changes nothing."""
    unit.refuse_writes = True

    with pytest.raises(HomeAssistantError) as err:
        await set_airflow(hass, LOW, 250)

    assert err.value.translation_key == "write_failed"
    assert hass.states.get(LOW).state == "260"


@pytest.mark.usefixtures("airflow_entry")
async def test_session_down(hass: HomeAssistant, unit: FakeUnit, freezer: FrozenDateTimeFactory) -> None:
    """Without a session, nothing is sent: a write fails, the numbers become unavailable, then come back."""
    unit.connection_state = ConnectionState.DISCONNECTED
    unit.requests.clear()

    with pytest.raises(HomeAssistantError) as err:
        await set_airflow(hass, LOW, 250)
    assert err.value.translation_key == "bridge_unavailable"

    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == STATE_UNAVAILABLE
    assert unit.requests == []

    unit.connection_state = ConnectionState.CONNECTED
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == "260"
    assert unit.requests == ALL_LIMITS


@pytest.mark.usefixtures("airflow_entry")
async def test_bridge_silent(hass: HomeAssistant, unit: FakeUnit, freezer: FrozenDateTimeFactory) -> None:
    """When the bridge stops answering, the numbers become unavailable, then come back with their limits."""
    unit.silent = True
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == STATE_UNAVAILABLE

    unit.silent = False
    unit.requests.clear()
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == "260"
    assert unit.requests == ALL_LIMITS


@pytest.mark.usefixtures("airflow_entry")
async def test_comfoconnect_reloaded(
    hass: HomeAssistant, comfoconnect_entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """The session is looked up on every poll: the numbers follow the ComfoConnect entry being unloaded and set up."""
    assert await hass.config_entries.async_unload(comfoconnect_entry.entry_id)
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == STATE_UNAVAILABLE

    assert await hass.config_entries.async_setup(comfoconnect_entry.entry_id)
    assert comfoconnect_entry.state is ConfigEntryState.LOADED
    await poll(hass, freezer, UPDATE_INTERVAL)
    assert hass.states.get(LOW).state == "260"
