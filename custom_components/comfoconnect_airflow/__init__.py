"""The airflow of each fan speed of a Zehnder ComfoAir Q, through the ComfoConnect integration's session."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import AirflowCoordinator

PLATFORMS: list[Platform] = [Platform.NUMBER]

type AirflowConfigEntry = ConfigEntry[AirflowCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: AirflowConfigEntry) -> None:
    """Set up the airflows; retried later while the ComfoConnect integration has no session."""
    coordinator = AirflowCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: AirflowConfigEntry) -> None:
    """Unload the airflows. The session belongs to the ComfoConnect integration and stays open."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
