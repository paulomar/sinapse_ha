# Proposal: Home Assistant Sinapse Integration

## Why

With cloud `PoP` extraction and 100% local `esp_local_ctrl` (`Security1`) read/write validated on real Sinapse hardware via `sinapse-cli`, we are ready to build a native, HACS-installable Home Assistant custom integration (`custom_components/sinapse_ha`). Users should be able to enter their Sinapse Home credentials once in the Home Assistant UI, let the integration securely store the `PoP`, and control all spa devices locally without cloud dependency.

## What Changes

- Create a native Home Assistant custom integration under `custom_components/sinapse_ha/` (and `hacs.json` for HACS compatibility).
- Implement a UI `ConfigFlow` (with optional Zeroconf discovery) that authenticates once with the Sinapse RainMaker API, fetches `PoP` and node metadata, verifies local `Security1` connectivity, and stores `node_id`, `pop`, and `host`/`port` in the `ConfigEntry` (never persisting the cloud password).
- Implement a self-contained async `esp_local_ctrl` (`Security1`) client and `DataUpdateCoordinator` with automatic session re-handshake and reconnection.
- Dynamically map RainMaker `config` devices and parameters into Home Assistant entities (`switch`, `climate`, `light`, `number`, `binary_sensor`, `button`) grouped under a single Spa `DeviceInfo`.

## Capabilities

### New Capabilities

- `ha-config-flow`: Home Assistant UI setup and Zeroconf discovery flow that performs one-time Sinapse cloud login to extract `PoP`, validates local `Security1` connection, and stores `ConfigEntry` data securely.
- `ha-local-entities`: Local polling coordinator and dynamic entity mapping (`switch`, `climate`, `light`, `number`, `binary_sensor`, `button`) driven by the ESP32 RainMaker `config` and `params` properties.

### Modified Capabilities

<!-- None -->

## Impact

- **New files**: `custom_components/sinapse_ha/` (`manifest.json`, `__init__.py`, `config_flow.py`, `coordinator.py`, `client.py`, `security.py`, `proto/`, `switch.py`, `climate.py`, `light.py`, `number.py`, `binary_sensor.py`, `button.py`, `strings.json`, `translations/en.json`), `hacs.json`, and unit tests under `tests/ha/`.
- **Dependencies**: Home Assistant Core runtime (`aiohttp`, `cryptography`, `protobuf`, `zeroconf` — all standard HA dependencies, zero external PyPI packages required).
- **Reused protocol**: `Security1` and `esp_local_ctrl` Protobuf definitions validated in `cli-cloud-tools`.
