"""Light platform for Sinapse Home Spa (esp.device.light / Cromoterapia)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
)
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
    """Set up Sinapse light entities from RainMaker config.devices."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseLight] = []

    for dev in coordinator.device_config.get("devices", []):
        if dev.get("type") != "esp.device.light":
            continue
        dev_name = str(dev.get("name", ""))
        if dev_name:
            entities.append(SinapseLight(coordinator, dev_name))

    async_add_entities(entities)


class SinapseLight(SinapseEntity, LightEntity):
    """Represents the Sinapse spa chromotherapy light (Cromoterapia)."""

    _attr_supported_color_modes = {ColorMode.HS}
    _attr_color_mode = ColorMode.HS

    def __init__(self, coordinator: SinapseCoordinator, device_name: str) -> None:
        super().__init__(coordinator, device_name, f"light_{device_name}")
        self._attr_name = device_name

    @property
    def is_on(self) -> bool | None:
        """Return True if the light is on."""
        val = self._device_params.get("Status")
        return bool(val) if val is not None else None

    @property
    def brightness(self) -> int | None:
        """Return brightness scaled from 0-100 to 0-255."""
        val = self._device_params.get("Brilho")
        if val is None:
            return None
        return max(0, min(255, round(float(val) * 255 / 100)))

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """Return (hue 0-360, saturation 0-100)."""
        hue = self._device_params.get("Cor")
        sat = self._device_params.get("Saturação")
        if hue is None or sat is None:
            return None
        return (float(hue), float(sat))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light and optionally update brightness / HS color."""
        updates: dict[str, Any] = {"Status": True}
        if ATTR_BRIGHTNESS in kwargs:
            bri_pct = max(0, min(100, round(int(kwargs[ATTR_BRIGHTNESS]) * 100 / 255)))
            updates["Brilho"] = bri_pct
        if ATTR_HS_COLOR in kwargs:
            hue, sat = kwargs[ATTR_HS_COLOR]
            updates["Cor"] = max(0, min(360, round(float(hue))))
            updates["Saturação"] = max(0, min(100, round(float(sat))))
        await self.coordinator.async_set_params(self._device_name, updates)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self.coordinator.async_set_param(self._device_name, "Status", False)
