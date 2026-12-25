"""Switch platform for Sinapse Home Spa (esp.device.switch)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    """Set up Sinapse switch entities from RainMaker config.devices."""
    coordinator: SinapseCoordinator = entry.runtime_data
    entities: list[SinapseSwitch] = []

    for dev in coordinator.device_config.get("devices", []):
        if dev.get("type") != "esp.device.switch":
            continue
        dev_name = str(dev.get("name", ""))
        has_power = any(
            p.get("name") == "Status" and "write" in p.get("properties", [])
            for p in dev.get("params", [])
        )
        if dev_name and has_power:
            entities.append(SinapseSwitch(coordinator, dev_name))

    async_add_entities(entities)


class SinapseSwitch(SinapseEntity, SwitchEntity):
    """Represents a Sinapse spa switch (Painel, Hidro 1, Hidro 2, Auxiliar, Filtro, Enchimento)."""

    def __init__(self, coordinator: SinapseCoordinator, device_name: str) -> None:
        super().__init__(coordinator, device_name, f"switch_{device_name}")
        self._attr_name = device_name

    @property
    def is_on(self) -> bool | None:
        """Return True if the switch is on."""
        val = self._device_params.get("Status")
        return bool(val) if val is not None else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the switch."""
        await self.coordinator.async_set_param(self._device_name, "Status", True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the switch."""
        await self.coordinator.async_set_param(self._device_name, "Status", False)
