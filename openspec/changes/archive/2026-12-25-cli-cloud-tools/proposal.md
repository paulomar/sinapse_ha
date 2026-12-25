# Proposal: CLI Cloud & Local Validation Tools

## Why

Before building a full Home Assistant custom integration for Sinapse Home (ESP32 / ESP RainMaker) spas, we need standalone command-line tools to reliably extract the `PoP` (Proof of Possession) and device schema from the Sinapse cloud API, and to validate 100% local bidirectional communication (discovery, `Security1` handshake, property reading, and property writing) with the ESP32 without depending on a full `esp-idf` repository clone.

## What Changes

- Introduce a standalone Python CLI package (`sinapse-cli` or `tools/`) with two primary commands:
  - **Cloud tool**: Authenticates with the Sinapse RainMaker API (`sa-east-1`), retrieves node details, extracts `PoP` and `Type`, and saves the full node schema to JSON.
  - **Local tool**: Discovers the SPA controller via mDNS (`_esp_local_ctrl._tcp.`) or accepts an explicit IP/port, performs the `Security1` handshake, lists and decodes all exposed properties, and supports test write operations (`set_prop_vals`) to verify control.
- Bundle only the minimal `esp_local_ctrl` Protobuf/Security1/HTTP transport dependencies needed, removing the need to clone `esp-idf`.

## Capabilities

### New Capabilities

- `cloud-auth`: Authenticate with the Sinapse Home RainMaker cloud API using user credentials, retrieve node details, and extract `PoP`, security type, and device schema.
- `local-control`: Discover the SPA ESP32 locally (mDNS or host), establish a `Security1` session over `esp_local_ctrl`, read all properties, and execute write commands to validate local control.

### Modified Capabilities

<!-- None -->

## Impact

- **New files**: Python CLI package structure (`pyproject.toml`, CLI modules, minimal `esp_local_ctrl` protobuf/security1 helpers).
- **External APIs**: Sinapse RainMaker cloud API (`https://90h350n1tc.execute-api.sa-east-1.amazonaws.com/dev/v1`) for one-time `PoP` and schema retrieval; local ESP32 `esp_local_ctrl` HTTP/Protobuf endpoints (`esp_local_ctrl/session`, `esp_local_ctrl/control`).
- **Dependencies**: Python 3.11+, `aiohttp` (or `httpx`), `protobuf`, `cryptography`, `zeroconf`, `typer` or `argparse`.
