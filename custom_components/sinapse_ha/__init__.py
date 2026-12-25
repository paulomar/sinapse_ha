"""Sinapse Home Spa Home Assistant integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import SinapseLocalClient
from .const import CONF_HOST, CONF_NODE_ID, CONF_POP, CONF_PORT, DEFAULT_PORT, PLATFORMS
from .coordinator import SinapseCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Sinapse Home Spa from a config entry."""
    session = async_get_clientsession(hass)
    client = SinapseLocalClient(
        session=session,
        host=str(entry.data[CONF_HOST]),
        port=int(entry.data.get(CONF_PORT, DEFAULT_PORT)),
        pop=str(entry.data[CONF_POP]),
    )
    coordinator = SinapseCoordinator(
        hass=hass,
        client=client,
        node_id=str(entry.data[CONF_NODE_ID]),
    )
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Sinapse Home Spa config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options/host/port are updated."""
    await hass.config_entries.async_reload(entry.entry_id)
