"""DataUpdateCoordinator for Sinapse Home Spa local control."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import LocalControlError, SinapseLocalClient
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class SinapseCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls ESP32 params locally and exposes config metadata."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: SinapseLocalClient,
        node_id: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{node_id}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self.node_id = node_id
        self.device_config: dict[str, Any] = {}

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch config (on first run) and latest params from the ESP32."""
        try:
            if not self.device_config:
                cfg, params = await self.client.async_read_all()
                self.device_config = cfg
                return params
            return await self.client.async_get_params()
        except LocalControlError as err:
            raise UpdateFailed(f"Error communicating with Sinapse spa: {err}") from err

    async def async_set_param(self, device_name: str, param_name: str, value: Any) -> None:
        """Write a single parameter update and optimistically update coordinator data."""
        await self.async_set_params(device_name, {param_name: value})

    async def async_set_params(self, device_name: str, updates: dict[str, Any]) -> None:
        """Write multiple parameter updates for a device and refresh state."""
        await self.client.async_set_params({device_name: updates})
        current = dict(self.data or {})
        dev_state = dict(current.get(device_name, {}))
        dev_state.update(updates)
        current[device_name] = dev_state
        self.async_set_updated_data(current)
