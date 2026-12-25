# Design: Home Assistant Sinapse Integration

## Context

See `proposal.md` for motivation. We have already validated both cloud `PoP` extraction and local `esp_local_ctrl` (`Security1`) read/write on real Sinapse hardware (`Sense Light 7`, `esp32s3`) using `sinapse-cli`.

## Goals / Non-Goals

**Goals:**
- Deliver a self-contained, HACS-compatible Home Assistant custom component (`custom_components/sinapse_ha`) with zero external PyPI dependencies beyond Home Assistant's built-in packages (`aiohttp`, `cryptography`, `protobuf`, `zeroconf`).
- Drive entity creation dynamically from the ESP32's `config` property so different Sinapse spa models work without hardcoding device lists.
- Keep `Security1` session management resilient to ESP32 restarts and Wi-Fi drops, with a shared `asyncio.Lock` serializing AES-CTR operations on the single stream cipher.

**Non-Goals:**
- Cloud fallback control when the local network is unreachable (local-only after initial `PoP` retrieval).
- Exposing RainMaker `Schedule` or `Scenes` editing UI in v1 (can be added later).

## Decisions

1. **Self-contained `custom_components/sinapse_ha` vs PyPI library**
   - **Decision**: Bundle the lightweight `cloud`, `local_client`, `security`, and `proto/` modules directly inside `custom_components/sinapse_ha/` (and keep `requirements: []` in `manifest.json`).
   - **Rationale**: Simplifies HACS installation and avoids PyPI release/version-pinning overhead while still allowing shared unit tests.
   - **Alternatives considered**: Publishing `sinapse-client` to PyPI and listing it in `manifest.json` (adds deployment friction for v1).

2. **Shared `asyncio.Lock` around `Security1` AES-CTR stream**
   - **Decision**: Wrap `connect()`, `get_prop_vals()`, and `set_prop_vals()` with an `asyncio.Lock` inside the HA client.
   - **Rationale**: As discovered during hardware testing, `protocomm_security1.c` uses a single AES-CTR counter stream for both directions; concurrent poll + command requests without locking would desynchronize the CTR counter.

3. **Dynamic schema-driven entity discovery**
   - **Decision**: Parse `config.devices` on coordinator initialization and dispatch to `switch`, `climate`, `light`, `number`, `binary_sensor`, and `button` platforms.
   - **Rationale**: Different Sinapse models may have 1 or 2 hydro pumps, or omit `Auxiliar`/`Enchimento`. Schema-driven mapping handles variants automatically.

## Risks / Trade-offs

- **Protobuf version in Home Assistant** → HA Core pins `protobuf`; our `*_pb2.py` modules are standard proto3 descriptors compatible with `protobuf>=4.25,<7`, and `.proto` sources are kept in-repo if regeneration is ever needed.
- **SPA IP address changes via DHCP** → Mitigated by Zeroconf `async_step_zeroconf` discovery matching `node_id` / `unique_id` and updating `ConfigEntry.data["host"]` if needed, plus editable host/port in options.
