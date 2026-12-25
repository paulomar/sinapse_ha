"""Number platform for Sinapse Home Spa writable numeric parameters."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SinapseCoordinator
from .entity import SinapseEntity

_SKIP_DEVICE_TYPES = {"esp.device.thermostat", "esp.device.light"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Sinapse number entities for writable numeric parameters."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseNumber] = []

    for dev in coordinator.device_config.get("devices", []):
        if dev.get("type") in _SKIP_DEVICE_TYPES:
            continue
        dev_name = str(dev.get("name", ""))
        for param in dev.get("params", []):
            props = param.get("properties", [])
            if param.get("data_type") in ("int", "float") and "write" in props:
                param_name = str(param.get("name", ""))
                bounds = param.get("bounds", {})
                if dev_name and param_name:
                    entities.append(
                        SinapseNumber(
                            coordinator=coordinator,
                            device_name=dev_name,
                            param_name=param_name,
                            min_value=float(bounds.get("min", 0)),
                            max_value=float(bounds.get("max", 1000)),
                            step=float(bounds.get("step", 1)),
                            is_int=param.get("data_type") == "int",
                        )
                    )

    async_add_entities(entities)


class SinapseNumber(SinapseEntity, NumberEntity):
    """Represents a writable numeric spa parameter (e.g., Enchimento Tempo(min))."""

    def __init__(
        self,
        coordinator: SinapseCoordinator,
        device_name: str,
        param_name: str,
        min_value: float,
        max_value: float,
        step: float,
        is_int: bool,
    ) -> None:
        super().__init__(coordinator, device_name, f"number_{device_name}_{param_name}")
        self._param_name = param_name
        self._is_int = is_int
        self._attr_name = f"{device_name} {param_name}"
        self._attr_native_min_value = min_value
        self._attr_native_max_value = max_value
        self._attr_native_step = step

    @property
    def native_value(self) -> float | None:
        """Return the current numeric value."""
        val = self._device_params.get(self._param_name)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Write updated numeric value to the ESP32."""
        payload = int(round(value)) if self._is_int else float(value)
        await self.coordinator.async_set_param(self._device_name, self._param_name, payload)
