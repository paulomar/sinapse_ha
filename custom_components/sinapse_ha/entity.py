"""Shared base entity for Sinapse Home Spa platforms."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SinapseCoordinator


class SinapseEntity(CoordinatorEntity[SinapseCoordinator]):
    """Base entity grouping all spa sub-devices under a single Home Assistant device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SinapseCoordinator,
        device_name: str,
        unique_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._device_name = device_name
        self._attr_unique_id = f"{coordinator.node_id}_{unique_suffix}"

        info = coordinator.device_config.get("info", {})
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.node_id)},
            name=str(info.get("name") or "Sinapse Spa"),
            manufacturer=str(info.get("type") or "Sinapse"),
            model=str(info.get("model") or info.get("project_name") or "ESP32"),
            sw_version=str(info.get("fw_version") or ""),
        )

    @property
    def _device_params(self) -> dict[str, Any]:
        """Return the current params dictionary for this entity's RainMaker device."""
        return (self.coordinator.data or {}).get(self._device_name, {})
