"""Climate platform for Sinapse Home Spa (esp.device.thermostat)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SinapseCoordinator
from .entity import SinapseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Sinapse climate entities from RainMaker config.devices."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseClimate] = []

    for dev in coordinator.device_config.get("devices", []):
        if dev.get("type") != "esp.device.thermostat":
            continue
        dev_name = str(dev.get("name", ""))
        if not dev_name:
            continue
        setpoint_param = next(
            (p for p in dev.get("params", []) if p.get("type") == "esp.param.setpoint-temperature"),
            {},
        )
        bounds = setpoint_param.get("bounds", {})
        entities.append(
            SinapseClimate(
                coordinator=coordinator,
                device_name=dev_name,
                min_temp=float(bounds.get("min", 20)),
                max_temp=float(bounds.get("max", 40)),
                temp_step=float(bounds.get("step", 1)),
            )
        )

    async_add_entities(entities)


class SinapseClimate(SinapseEntity, ClimateEntity):
    """Represents the Sinapse spa thermostat (Aquecedor)."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    def __init__(
        self,
        coordinator: SinapseCoordinator,
        device_name: str,
        min_temp: float,
        max_temp: float,
        temp_step: float,
    ) -> None:
        super().__init__(coordinator, device_name, f"climate_{device_name}")
        self._attr_name = device_name
        self._attr_min_temp = min_temp
        self._attr_max_temp = max_temp
        self._attr_target_temperature_step = temp_step

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode (always heat for Sinapse spa)."""
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return HEATING when heater Status is True, otherwise IDLE."""
        status = self._device_params.get("Status")
        if status is None:
            return None
        return HVACAction.HEATING if status else HVACAction.IDLE

    @property
    def current_temperature(self) -> float | None:
        """Return current water temperature."""
        val = self._device_params.get("Temperatura")
        return float(val) if val is not None else None

    @property
    def target_temperature(self) -> float | None:
        """Return target water temperature."""
        val = self._device_params.get("Temperatura programada")
        return float(val) if val is not None else None

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode (only heat is supported)."""
        if hvac_mode == HVACMode.HEAT:
            await self.coordinator.async_set_param(self._device_name, "Modo", "heat")

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set target temperature."""
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is not None:
            await self.coordinator.async_set_param(
                self._device_name,
                "Temperatura programada",
                int(round(float(temp))),
            )
