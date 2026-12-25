"""Unit tests for SinapseCoordinator and all Home Assistant entity platforms."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_HS_COLOR
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE

from custom_components.sinapse_ha.binary_sensor import async_setup_entry as setup_binary_sensor
from custom_components.sinapse_ha.button import async_setup_entry as setup_button
from custom_components.sinapse_ha.climate import async_setup_entry as setup_climate
from custom_components.sinapse_ha.coordinator import SinapseCoordinator
from custom_components.sinapse_ha.light import async_setup_entry as setup_light
from custom_components.sinapse_ha.number import async_setup_entry as setup_number
from custom_components.sinapse_ha.switch import async_setup_entry as setup_switch

SAMPLE_CONFIG: dict[str, Any] = {
    "node_id": "ZAWkRUAcECdaGydVtgSQ5L",
    "info": {"name": "Sense Light 7", "fw_version": "3.5", "type": "Aqualax", "model": "Painel_SenseLight7"},
    "devices": [
        {
            "name": "Painel",
            "type": "esp.device.switch",
            "params": [{"name": "Status", "data_type": "bool", "properties": ["read", "write"]}],
        },
        {
            "name": "Aquecedor",
            "type": "esp.device.thermostat",
            "params": [
                {"name": "Temperatura programada", "type": "esp.param.setpoint-temperature", "data_type": "int", "properties": ["read", "write"], "bounds": {"min": 20, "max": 40, "step": 1}},
                {"name": "Temperatura", "type": "esp.param.temperature", "data_type": "float", "properties": ["read"]},
                {"name": "Status", "data_type": "bool", "properties": ["read"]},
                {"name": "Nível", "data_type": "bool", "properties": ["read"]},
                {"name": "Refrigerando", "data_type": "bool", "properties": ["read"]},
            ],
        },
        {
            "name": "Enchimento",
            "type": "esp.device.switch",
            "params": [
                {"name": "Status", "data_type": "bool", "properties": ["read", "write"]},
                {"name": "Tempo(min)", "data_type": "int", "properties": ["read", "write"], "bounds": {"min": 1, "max": 300, "step": 1}},
                {"name": "Nível", "data_type": "bool", "properties": ["read"]},
            ],
        },
        {
            "name": "Cromoterapia",
            "type": "esp.device.light",
            "params": [
                {"name": "Status", "data_type": "bool", "properties": ["read", "write"]},
                {"name": "Brilho", "data_type": "int", "properties": ["read", "write"], "bounds": {"min": 0, "max": 100}},
                {"name": "Saturação", "data_type": "int", "properties": ["read", "write"], "bounds": {"min": 0, "max": 100}},
                {"name": "Cor", "data_type": "int", "properties": ["read", "write"], "bounds": {"min": 0, "max": 360}},
                {"name": "Efeitos", "data_type": "bool", "properties": ["write"]},
            ],
        },
    ],
}

SAMPLE_PARAMS: dict[str, Any] = {
    "Painel": {"Status": True},
    "Aquecedor": {"Modo": "heat", "Temperatura programada": 36, "Temperatura": 34.5, "Status": True, "Nível": True, "Refrigerando": False},
    "Enchimento": {"Status": False, "Tempo(min)": 120, "Nível": True},
    "Cromoterapia": {"Status": True, "Brilho": 100, "Saturação": 100, "Cor": 180, "Efeitos": True},
}


class _FakeLocalClient:
    def __init__(self) -> None:
        self.writes: list[dict[str, Any]] = []

    async def async_read_all(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return SAMPLE_CONFIG, dict(SAMPLE_PARAMS)

    async def async_get_params(self) -> dict[str, Any]:
        return dict(SAMPLE_PARAMS)

    async def async_set_params(self, payload: dict[str, Any]) -> None:
        self.writes.append(payload)


async def _make_coordinator() -> tuple[SinapseCoordinator, _FakeLocalClient, ConfigEntry]:
    client = _FakeLocalClient()
    coord = SinapseCoordinator(hass=None, client=client, node_id="ZAWkRUAcECdaGydVtgSQ5L")  # type: ignore[arg-type]
    coord.data = await coord._async_update_data()
    entry = ConfigEntry(entry_id="e1", data={})
    entry.runtime_data = coord
    return coord, client, entry


async def test_switch_and_button_platforms() -> None:
    """Switches and write-only buttons map and send updates."""
    _, client, entry = await _make_coordinator()

    switches: list[Any] = []
    await setup_switch(None, entry, switches.extend)  # type: ignore[arg-type]
    assert [s.name for s in switches] == ["Painel", "Enchimento"]
    assert switches[0].is_on is True
    await switches[1].async_turn_on()
    assert client.writes[-1] == {"Enchimento": {"Status": True}}

    buttons: list[Any] = []
    await setup_button(None, entry, buttons.extend)  # type: ignore[arg-type]
    assert len(buttons) == 1
    assert buttons[0].name == "Cromoterapia Efeitos"
    await buttons[0].async_press()
    assert client.writes[-1] == {"Cromoterapia": {"Efeitos": True}}


async def test_climate_and_light_platforms() -> None:
    """Climate bounds/temps and Light brightness/HS scaling work properly."""
    _, client, entry = await _make_coordinator()

    climates: list[Any] = []
    await setup_climate(None, entry, climates.extend)  # type: ignore[arg-type]
    assert len(climates) == 1
    c = climates[0]
    assert c.min_temp == 20.0
    assert c.max_temp == 40.0
    assert c.current_temperature == 34.5
    assert c.target_temperature == 36.0
    assert c.hvac_mode == HVACMode.HEAT
    assert c.hvac_action == HVACAction.HEATING
    await c.async_set_temperature(**{ATTR_TEMPERATURE: 38})
    assert client.writes[-1] == {"Aquecedor": {"Temperatura programada": 38}}

    lights: list[Any] = []
    await setup_light(None, entry, lights.extend)  # type: ignore[arg-type]
    assert len(lights) == 1
    light = lights[0]
    assert light.is_on is True
    assert light.brightness == 255
    assert light.hs_color == (180.0, 100.0)
    await light.async_turn_on(**{ATTR_BRIGHTNESS: 128, ATTR_HS_COLOR: (240.0, 80.0)})
    assert client.writes[-1] == {
        "Cromoterapia": {"Status": True, "Brilho": 50, "Cor": 240, "Saturação": 80}
    }


async def test_number_and_binary_sensor_platforms() -> None:
    """Writable numbers and read-only binary sensors map properly."""
    _, client, entry = await _make_coordinator()

    numbers: list[Any] = []
    await setup_number(None, entry, numbers.extend)  # type: ignore[arg-type]
    assert len(numbers) == 1
    num = numbers[0]
    assert num.native_value == 120.0
    assert num.native_min_value == 1.0
    assert num.native_max_value == 300.0
    await num.async_set_native_value(90.0)
    assert client.writes[-1] == {"Enchimento": {"Tempo(min)": 90}}

    bins: list[Any] = []
    await setup_binary_sensor(None, entry, bins.extend)  # type: ignore[arg-type]
    names = {b.name: b.is_on for b in bins}
    assert names == {
        "Aquecedor Status": True,
        "Aquecedor Nível": True,
        "Aquecedor Refrigerando": False,
        "Enchimento Nível": True,
    }
