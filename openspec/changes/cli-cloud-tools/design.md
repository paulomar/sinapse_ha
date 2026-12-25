# Design: CLI Cloud & Local Validation Tools

## Context

See `proposal.md` for motivation. Previously, local validation relied on copying scripts into a full `esp-idf` checkout (`esp-idf/examples/protocols/esp_local_ctrl/scripts`). To prepare for a standalone Home Assistant custom integration, we need a self-contained Python package that validates both cloud `PoP` extraction and local `esp_local_ctrl` (`Security1`) read/write operations.

## Goals / Non-Goals

**Goals:**
- Provide a clean, installable Python 3.11+ CLI package (`sinapse-cli`) with `cloud` and `local` subcommands.
- Bundle minimal `esp_local_ctrl` Protobuf definitions and `Security1` / HTTP transport logic so no `esp-idf` clone is required.
- Use async-compatible libraries (`aiohttp`, `zeroconf`) where appropriate so patterns transfer cleanly to Home Assistant's `asyncio` event loop later.

**Non-Goals:**
- Building the Home Assistant `custom_components/sinapse_ha` integration itself (that will be a separate change after CLI validation).
- Supporting `Security0` or `Security2` (Sinapse Home uses `Security1`, `Type = 1`).
- Persisting user cloud passwords on disk.

## Decisions

1. **Self-contained `esp_local_ctrl` client module**
   - **Decision**: Vendor the 4 minimal `.proto` definitions (`constants.proto`, `sec1.proto`, `session.proto`, `esp_local_ctrl.proto`, Apache-2.0) and generate the compiled Protobuf modules (`*_pb2.py`) using `grpcio-tools` (declared in `[project.optional-dependencies].dev`), alongside a lightweight `Security1` + `aiohttp` transport inside the package.
   - **Rationale**: Keeps runtime dependencies minimal (`protobuf>=4.25,<6`, no `esp-idf` clone required), while keeping the `.proto` sources available to regenerate `*_pb2.py` if the Home Assistant `protobuf` pin changes later.
   - **Alternatives considered**: Depending on `esp-idf` via `PYTHONPATH` (fragile, huge download) or shipping hand-copied `*_pb2.py` without `.proto` sources (harder to upgrade).

2. **CLI framework: `argparse` (stdlib) vs `typer`/`click`**
   - **Decision**: Use standard library `argparse` (or minimal `click` if needed; `argparse` has zero extra dependencies).
   - **Rationale**: Keeps the dependency footprint tiny and focused on protocol libraries (`aiohttp`, `protobuf`, `cryptography`, `zeroconf`).

3. **mDNS discovery via `zeroconf`**
   - **Decision**: Use `zeroconf` (`AsyncZeroconf` / `ServiceBrowser`) for `_esp_local_ctrl._tcp.local.` discovery, with `--host` override.
   - **Rationale**: Matches Home Assistant's own `zeroconf` dependency and allows zero-config local discovery.

## Risks / Trade-offs

- **Protobuf version compatibility** → Pin/test with `protobuf>=4.25,<6` (or generate with `protoc` / pure-python compatible descriptors) so it works smoothly on Python 3.11+.
- **ESP32 single-session / rate-limit behavior** → The CLI should cleanly close HTTP sessions and support retrying or re-handshaking if the ESP32 resets a session.
