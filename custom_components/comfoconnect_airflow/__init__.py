"""The airflow of each fan speed of a Zehnder ComfoAir Q, through the ComfoConnect integration's session."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import AirflowCoordinator

PLATFORMS: list[Platform] = [Platform.NUMBER]

type AirflowConfigEntry = ConfigEntry[AirflowCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: AirflowConfigEntry) -> bool:
    """Set up the airflows; retried later while the ComfoConnect integration has no session.

    Returns a boolean: Home Assistant before 2026.11 requires one, and later versions still accept it from custom
    integrations.
    """
    coordinator = AirflowCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AirflowConfigEntry) -> bool:
    """Unload the airflows. The session belongs to the ComfoConnect integration and stays open."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
