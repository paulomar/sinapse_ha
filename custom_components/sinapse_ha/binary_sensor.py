"""Binary sensor platform for Sinapse Home Spa read-only boolean parameters."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SinapseCoordinator
from .entity import SinapseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Sinapse binary_sensor entities for read-only bool params."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseBinarySensor] = []

    for dev in coordinator.device_config.get("devices", []):
        dev_name = str(dev.get("name", ""))
        for param in dev.get("params", []):
            props = param.get("properties", [])
            if param.get("data_type") == "bool" and props == ["read"]:
                param_name = str(param.get("name", ""))
                if dev_name and param_name:
                    entities.append(SinapseBinarySensor(coordinator, dev_name, param_name))

    async_add_entities(entities)


class SinapseBinarySensor(SinapseEntity, BinarySensorEntity):
    """Represents a read-only boolean spa indicator (e.g., Nível, Refrigerando)."""

    def __init__(
        self,
        coordinator: SinapseCoordinator,
        device_name: str,
        param_name: str,
    ) -> None:
        super().__init__(coordinator, device_name, f"binary_{device_name}_{param_name}")
        self._param_name = param_name
        self._attr_name = f"{device_name} {param_name}"

    @property
    def is_on(self) -> bool | None:
        """Return True if the boolean parameter is True."""
        val = self._device_params.get(self._param_name)
        return bool(val) if val is not None else None
