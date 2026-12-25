# Tasks

## 1. Project & Package Setup

- [x] 1.1 Create Python package structure (`pyproject.toml`, `src/sinapse_cli/`, `tests/`) and install in editable mode (`pip install -e ".[dev]"`); verify `sinapse-cli --help` runs.

## 2. Cloud Auth CLI (`cloud-auth`)

- [x] 2.1 Implement Sinapse RainMaker cloud client (`login` + `user/nodes?node_details=true`) with unit tests mocking HTTP responses; verify `pytest` passes.
- [x] 2.2 Add `sinapse-cli cloud` subcommand to prompt for credentials, print `Node ID`, `POP`, and `Type`, and write `sinapse_nodes.json`; verify with `--help` and unit tests.

## 3. Local Control Protocol & CLI (`local-control`)

- [x] 3.1 Add the 4 `esp_local_ctrl` `.proto` files (`constants.proto`, `sec1.proto`, `session.proto`, `esp_local_ctrl.proto`), configure `grpcio-tools` in `[dev]` dependencies, and generate `*_pb2.py`; verify `pytest` imports and message serialization pass.
- [x] 3.2 Implement `Security1` session handler and `aiohttp` transport; verify unit tests for `Security1` handshake and property serialization pass.
- [x] 3.3 Implement mDNS discovery (`_esp_local_ctrl._tcp.local.`) with `--host`/`--port` override; verify discovery/addressing unit tests pass.
- [x] 3.4 Add `sinapse-cli local read` and `sinapse-cli local write` subcommands to list all properties and test `set_prop_vals`; verify with `--help` and unit tests.
- [x] 3.5 Document CLI usage (including `.proto` regeneration command) in `README.md` and verify all unit tests (`pytest`) pass.
