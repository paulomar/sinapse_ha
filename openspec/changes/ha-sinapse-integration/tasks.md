# Tasks

## 1. Integration Scaffold & Transport

- [x] 1.1 Create `custom_components/sinapse_ha/` (`manifest.json`, `const.py`, `__init__.py`, `strings.json`, `translations/en.json`, `hacs.json`) with `_esp_local_ctrl._tcp.local.` Zeroconf declaration; verify JSON files parse cleanly.
- [x] 1.2 Bundle `cloud.py`, `security.py`, `client.py`, and `proto/` inside `custom_components/sinapse_ha/` with an `asyncio.Lock` around `Security1` operations and auto-rehandshake; verify unit tests for concurrent lock serialization and session recovery pass.

## 2. Config Flow & Discovery (`ha-config-flow`)

- [x] 2.1 Implement `config_flow.py` supporting user cloud login, multi-node selection, Zeroconf discovery, manual host fallback, and reauth/options flow without storing the password; verify unit tests with mocked HA ConfigFlow pass.

## 3. Coordinator & Entity Platforms (`ha-local-entities`)

- [x] 3.1 Implement `coordinator.py` (`SinapseCoordinator`) to read `config` on setup, poll `params`, and expose helper `async_set_param(device, param, value)`; verify coordinator unit tests pass.
- [x] 3.2 Implement `switch.py` and `button.py` platforms for `esp.device.switch` devices and write-only effect buttons (`parametro_avanca_cromo`); verify entity mapping and state/command tests pass.
- [x] 3.3 Implement `climate.py` and `light.py` platforms for `esp.device.thermostat` (`Aquecedor`) and `esp.device.light` (`Cromoterapia` on/off, brightness, HS color); verify unit tests for temperature bounds and color/brightness scaling pass.
- [x] 3.4 Implement `number.py` and `binary_sensor.py` platforms for writable numeric params (`Tempo(min)`) and read-only boolean params (`Nível`, `Refrigerando`); verify unit tests pass.
- [x] 3.5 Update `README.md` with Home Assistant / HACS installation and setup instructions and verify full `pytest` suite passes.
