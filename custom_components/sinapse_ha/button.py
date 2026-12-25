"""Button platform for Sinapse Home Spa write-only triggers (e.g., Cromoterapia Efeitos)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up Sinapse button entities for write-only bool params."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseActionButton] = []

    for dev in coordinator.device_config.get("devices", []):
        dev_name = str(dev.get("name", ""))
        for param in dev.get("params", []):
            props = param.get("properties", [])
            if (
                param.get("data_type") == "bool"
                and "write" in props
                and "read" not in props
            ):
                param_name = str(param.get("name", ""))
                if dev_name and param_name:
                    entities.append(SinapseActionButton(coordinator, dev_name, param_name))

    async_add_entities(entities)


class SinapseActionButton(SinapseEntity, ButtonEntity):
    """Represents a write-only trigger button (e.g., advance chromotherapy effect)."""

    def __init__(
        self,
        coordinator: SinapseCoordinator,
        device_name: str,
        param_name: str,
    ) -> None:
        super().__init__(coordinator, device_name, f"button_{device_name}_{param_name}")
        self._param_name = param_name
        self._attr_name = f"{device_name} {param_name}"

    async def async_press(self) -> None:
        """Send trigger pulse (True) to the ESP32."""
        await self.coordinator.async_set_param(self._device_name, self._param_name, True)
