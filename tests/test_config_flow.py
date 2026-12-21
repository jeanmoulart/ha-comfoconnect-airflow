"""Tests for the config flow."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.comfoconnect_airflow.const import CONF_BRIDGE_UUID, DOMAIN

from .common import BRIDGE_UUID, OTHER_BRIDGE_UUID, FakeUnit
from .conftest import add_comfoconnect_entry


async def test_takes_the_only_bridge(hass: HomeAssistant, comfoconnect_entry: MockConfigEntry) -> None:
    """With one connected bridge there is nothing to choose."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "192.0.2.10"
    assert result["data"] == {CONF_BRIDGE_UUID: BRIDGE_UUID}
    assert result["result"].unique_id == BRIDGE_UUID


async def test_asks_which_bridge(hass: HomeAssistant, sessions: dict[str, Any]) -> None:
    """With several connected bridges, the user picks one."""
    sessions[OTHER_BRIDGE_UUID] = FakeUnit(OTHER_BRIDGE_UUID)
    await add_comfoconnect_entry(hass, BRIDGE_UUID, "192.0.2.10")
    await add_comfoconnect_entry(hass, OTHER_BRIDGE_UUID, "192.0.2.11")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_BRIDGE_UUID: OTHER_BRIDGE_UUID})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "192.0.2.11"
    assert result["data"] == {CONF_BRIDGE_UUID: OTHER_BRIDGE_UUID}


async def test_no_bridge(hass: HomeAssistant) -> None:
    """Without a connected ComfoConnect entry there is nothing to add."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_bridges"


async def test_session_of_another_kind(hass: HomeAssistant, sessions: dict[str, Any]) -> None:
    """An entry that doesn't keep an aiocomfoconnect session doesn't count as a bridge."""
    sessions[BRIDGE_UUID] = object()
    await add_comfoconnect_entry(hass, BRIDGE_UUID, "192.0.2.10")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_bridges"


async def test_already_configured(hass: HomeAssistant, airflow_entry: MockConfigEntry) -> None:
    """Every connected bridge already has its airflows."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
