"""The airflow of each fan speed, as numbers."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory, UnitOfVolumeFlowRate
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import AirflowConfigEntry
from .const import AIRFLOW_PROPERTIES, PARENT_DOMAIN
from .coordinator import AirflowCoordinator, loaded_bridges

# Writes one at a time: the bridge handles requests one by one.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AirflowConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up a number for the airflow of each fan speed."""
    coordinator = entry.runtime_data
    device_info = _device_info(hass, coordinator.bridge_uuid)
    async_add_entities(
        AirflowNumber(coordinator, NumberEntityDescription(key=key, translation_key=key), device_info)
        for key in AIRFLOW_PROPERTIES
    )


def _device_info(hass: HomeAssistant, bridge_uuid: str) -> DeviceInfo:
    """Describe the ventilation unit like the device of the ComfoConnect integration.

    Since Home Assistant 2026.12, identifiers are unique per config entry: the two integrations each get a device, which
    Home Assistant links. Without a name, ours would be named after this entry. Before, there is one shared device, and
    the ComfoConnect integration, its primary entry, keeps its own name.
    """
    identifier = (PARENT_DOMAIN, bridge_uuid)
    fields: dict = {"identifiers": {identifier}}
    if (parent_entry := loaded_bridges(hass).get(bridge_uuid)) is not None:
        registry = dr.async_get(hass)
        if hasattr(registry, "async_get_device_by_identifier"):
            parent = registry.async_get_device_by_identifier(identifier, parent_entry.entry_id)
        else:
            parent = registry.async_get_device(identifiers={identifier})
        if parent is not None:
            fields |= {"name": parent.name_by_user or parent.name, "manufacturer": parent.manufacturer}
            fields |= {"model": parent.model}
    return DeviceInfo(**fields)


class AirflowNumber(CoordinatorEntity[AirflowCoordinator], NumberEntity):
    """The airflow of one fan speed, within the limits the unit reports.

    A box rather than a slider: each change is written to the unit's settings, so it should be deliberate.
    """

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.VOLUME_FLOW_RATE
    _attr_native_unit_of_measurement = UnitOfVolumeFlowRate.CUBIC_METERS_PER_HOUR
    _attr_mode = NumberMode.BOX

    def __init__(
        self, coordinator: AirflowCoordinator, description: NumberEntityDescription, device_info: DeviceInfo
    ) -> None:
        """Initialize the number on the ventilation unit's device."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.bridge_uuid}-{description.key}"
        self._attr_device_info = device_info

    @property
    def native_value(self) -> float:
        """Return the airflow."""
        return self.coordinator.data[self.entity_description.key].value

    @property
    def native_min_value(self) -> float:
        """Return the lowest airflow the unit accepts for this speed."""
        return self.coordinator.data[self.entity_description.key].minimum

    @property
    def native_max_value(self) -> float:
        """Return the highest airflow the unit accepts for this speed."""
        return self.coordinator.data[self.entity_description.key].maximum

    @property
    def native_step(self) -> float:
        """Return the step the unit accepts."""
        return self.coordinator.data[self.entity_description.key].step

    async def async_set_native_value(self, value: float) -> None:
        """Write the airflow to the unit."""
        await self.coordinator.async_set_airflow(self.entity_description.key, round(value))
