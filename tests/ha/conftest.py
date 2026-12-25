"""Minimal Home Assistant module stubs so integration unit tests run without HA Core installed."""

from __future__ import annotations

import sys
import types
from enum import StrEnum
from typing import Any


def install_ha_stubs() -> None:
    """Register lightweight stub modules for homeassistant and voluptuous."""
    if "voluptuous" not in sys.modules:
        vol = types.ModuleType("voluptuous")

        class _Marker:
            def __init__(self, key: str, default: Any = None) -> None:
                self.key = key
                self.default = default

        vol.Schema = lambda s: s  # type: ignore[attr-defined]
        vol.Required = lambda k, default=None: _Marker(k, default)  # type: ignore[attr-defined]
        vol.Optional = lambda k, default=None: _Marker(k, default)  # type: ignore[attr-defined]
        vol.In = lambda opts: opts  # type: ignore[attr-defined]
        sys.modules["voluptuous"] = vol

    if "homeassistant" in sys.modules:
        return

    ha = types.ModuleType("homeassistant")
    core = types.ModuleType("homeassistant.core")
    core.callback = lambda fn: fn  # type: ignore[attr-defined]
    core.HomeAssistant = object  # type: ignore[attr-defined]

    const = types.ModuleType("homeassistant.const")
    const.ATTR_TEMPERATURE = "temperature"  # type: ignore[attr-defined]

    class _UnitOfTemperature(StrEnum):
        CELSIUS = "°C"

    const.UnitOfTemperature = _UnitOfTemperature  # type: ignore[attr-defined]

    config_entries = types.ModuleType("homeassistant.config_entries")

    class _ConfigEntry:
        def __init__(self, entry_id: str = "e1", data: dict[str, Any] | None = None) -> None:
            self.entry_id = entry_id
            self.data = data or {}
            self.runtime_data: Any = None

    class _ConfigFlow:
        def __init_subclass__(cls, **kwargs: Any) -> None:
            return None

        def __init__(self) -> None:
            self.hass: Any = None
            self.context: dict[str, Any] = {}
            self._unique_id: str | None = None

        def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "create_entry", **kwargs}

        def async_abort(self, reason: str) -> dict[str, Any]:
            return {"type": "abort", "reason": reason}

        async def async_set_unique_id(self, unique_id: str) -> None:
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self, updates: dict[str, Any] | None = None) -> None:
            return None

        def _async_current_entries(self) -> list[Any]:
            return []

    class _OptionsFlow:
        def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs: Any) -> dict[str, Any]:
            return {"type": "create_entry", **kwargs}

    config_entries.ConfigEntry = _ConfigEntry  # type: ignore[attr-defined]
    config_entries.ConfigFlow = _ConfigFlow  # type: ignore[attr-defined]
    config_entries.OptionsFlow = _OptionsFlow  # type: ignore[attr-defined]

    data_entry_flow = types.ModuleType("homeassistant.data_entry_flow")
    data_entry_flow.FlowResult = dict  # type: ignore[attr-defined]

    helpers = types.ModuleType("homeassistant.helpers")
    aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
    aiohttp_client.async_get_clientsession = lambda hass: None  # type: ignore[attr-defined]

    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = lambda **kwargs: kwargs  # type: ignore[attr-defined]

    entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
    entity_platform.AddEntitiesCallback = Any  # type: ignore[attr-defined]

    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")

    class _UpdateFailed(Exception):
        pass

    class _DataUpdateCoordinator:
        def __class_getitem__(cls, item: Any) -> type[_DataUpdateCoordinator]:
            return cls

        def __init__(self, hass: Any, logger: Any, name: str, update_interval: Any = None) -> None:
            self.hass = hass
            self.name = name
            self.data: Any = None

        def async_set_updated_data(self, data: Any) -> None:
            self.data = data

    class _CoordinatorEntity:
        def __class_getitem__(cls, item: Any) -> type[_CoordinatorEntity]:
            return cls

        def __init__(self, coordinator: Any) -> None:
            self.coordinator = coordinator

    update_coordinator.UpdateFailed = _UpdateFailed  # type: ignore[attr-defined]
    update_coordinator.DataUpdateCoordinator = _DataUpdateCoordinator  # type: ignore[attr-defined]
    update_coordinator.CoordinatorEntity = _CoordinatorEntity  # type: ignore[attr-defined]

    components = types.ModuleType("homeassistant.components")

    class _StubEntity:
        _attr_name: str | None = None
        _attr_min_temp: float | None = None
        _attr_max_temp: float | None = None
        _attr_native_min_value: float | None = None
        _attr_native_max_value: float | None = None

        @property
        def name(self) -> str | None:
            return self._attr_name

        @property
        def min_temp(self) -> float | None:
            return self._attr_min_temp

        @property
        def max_temp(self) -> float | None:
            return self._attr_max_temp

        @property
        def native_min_value(self) -> float | None:
            return self._attr_native_min_value

        @property
        def native_max_value(self) -> float | None:
            return self._attr_native_max_value

    switch_mod = types.ModuleType("homeassistant.components.switch")
    switch_mod.SwitchEntity = type("SwitchEntity", (_StubEntity,), {})  # type: ignore[attr-defined]

    button_mod = types.ModuleType("homeassistant.components.button")
    button_mod.ButtonEntity = type("ButtonEntity", (_StubEntity,), {})  # type: ignore[attr-defined]

    number_mod = types.ModuleType("homeassistant.components.number")
    number_mod.NumberEntity = type("NumberEntity", (_StubEntity,), {})  # type: ignore[attr-defined]

    binary_sensor_mod = types.ModuleType("homeassistant.components.binary_sensor")
    binary_sensor_mod.BinarySensorEntity = type("BinarySensorEntity", (_StubEntity,), {})  # type: ignore[attr-defined]

    climate_mod = types.ModuleType("homeassistant.components.climate")
    climate_mod.ClimateEntity = type("ClimateEntity", (_StubEntity,), {})  # type: ignore[attr-defined]

    class _ClimateEntityFeature:
        TARGET_TEMPERATURE = 1

    class _HVACAction(StrEnum):
        HEATING = "heating"
        IDLE = "idle"

    class _HVACMode(StrEnum):
        HEAT = "heat"

    climate_mod.ClimateEntityFeature = _ClimateEntityFeature  # type: ignore[attr-defined]
    climate_mod.HVACAction = _HVACAction  # type: ignore[attr-defined]
    climate_mod.HVACMode = _HVACMode  # type: ignore[attr-defined]

    light_mod = types.ModuleType("homeassistant.components.light")
    light_mod.LightEntity = type("LightEntity", (_StubEntity,), {})  # type: ignore[attr-defined]
    light_mod.ATTR_BRIGHTNESS = "brightness"  # type: ignore[attr-defined]
    light_mod.ATTR_HS_COLOR = "hs_color"  # type: ignore[attr-defined]

    class _ColorMode(StrEnum):
        HS = "hs"

    light_mod.ColorMode = _ColorMode  # type: ignore[attr-defined]

    for name, mod in [
        ("homeassistant", ha),
        ("homeassistant.core", core),
        ("homeassistant.const", const),
        ("homeassistant.config_entries", config_entries),
        ("homeassistant.data_entry_flow", data_entry_flow),
        ("homeassistant.helpers", helpers),
        ("homeassistant.helpers.aiohttp_client", aiohttp_client),
        ("homeassistant.helpers.device_registry", device_registry),
        ("homeassistant.helpers.entity_platform", entity_platform),
        ("homeassistant.helpers.update_coordinator", update_coordinator),
        ("homeassistant.components", components),
        ("homeassistant.components.switch", switch_mod),
        ("homeassistant.components.button", button_mod),
        ("homeassistant.components.number", number_mod),
        ("homeassistant.components.binary_sensor", binary_sensor_mod),
        ("homeassistant.components.climate", climate_mod),
        ("homeassistant.components.light", light_mod),
    ]:
        sys.modules[name] = mod


install_ha_stubs()
