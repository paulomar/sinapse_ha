# Spec Delta: HA Local Entities

## Purpose

Provides a local `DataUpdateCoordinator` over `esp_local_ctrl` (`Security1`) and dynamically exposes all Sinapse spa devices and parameters as native Home Assistant entities grouped under a single Spa device.

## ADDED Requirements

### Requirement: Resilient local polling coordinator
The integration SHALL connect to the ESP32 locally using `esp_local_ctrl` (`Security1`), read `config` on startup and poll `params` periodically, and automatically re-perform the `Security1` handshake if the ESP32 resets the session.

#### Scenario: Periodic state refresh
- **WHEN** the coordinator polls `esp_local_ctrl/control`
- **THEN** it decodes `params` and updates all entities with the latest device state

#### Scenario: ESP32 session reset or temporary disconnect
- **WHEN** a control request fails due to an invalid session or connection drop
- **THEN** the client clears its session state, re-runs the `Security1` handshake on the next attempt, and marks entities unavailable only while offline

### Requirement: Dynamic device and entity mapping
The integration SHALL inspect the ESP32 `config.devices` schema and expose Home Assistant entities grouped under a single `DeviceInfo` identified by `node_id` and `info` metadata (`name`, `model`, `fw_version`).

#### Scenario: Switch devices
- **WHEN** `config.devices` contains `esp.device.switch` devices (e.g., `Painel`, `Hidro 1`, `Hidro 2`, `Auxiliar`, `Filtro`, `Enchimento`) with a writable `Status` (`esp.param.power`) parameter
- **THEN** each is exposed as a Home Assistant `switch` entity that toggles `{"<Device>": {"Status": <bool>}}`

#### Scenario: Thermostat device
- **WHEN** `config.devices` contains an `esp.device.thermostat` device (`Aquecedor`)
- **THEN** it is exposed as a Home Assistant `climate` entity supporting `HVACMode.HEAT`, target temperature within `bounds` (`min`/`max`/`step`), current temperature (`Temperatura`), and `HVACAction.HEATING`/`IDLE` from heater `Status`

#### Scenario: Chromotherapy light and effects
- **WHEN** `config.devices` contains an `esp.device.light` device (`Cromoterapia`)
- **THEN** it is exposed as a Home Assistant `light` entity supporting on/off (`Status`), brightness (`Brilho` 0–100 scaled to 0–255), and HS color (`Cor` 0–360, `Saturação` 0–100), plus a `button` entity for write-only effect advance (`Efeitos` / `parametro_avanca_cromo`)

#### Scenario: Auxiliary numbers and binary sensors
- **WHEN** a device has writable numeric parameters (e.g., `Enchimento` `Tempo(min)`) or read-only boolean parameters (e.g., `Nível`, `Refrigerando`)
- **THEN** they are exposed as `number` and `binary_sensor` entities respectively
