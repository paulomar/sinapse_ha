# sinapse-cli

Standalone CLI tools to extract the `PoP` (Proof of Possession) and node schema from the Sinapse Home (ESP RainMaker) cloud API, and to validate 100% local `esp_local_ctrl` (`Security1`) communication with the ESP32 spa controller.

## Installation

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Usage

### 1. Extract PoP and Node Schema from Sinapse Cloud

```bash
sinapse-cli cloud
```

You can also pass credentials via flags or environment variables (`SINAPSE_EMAIL`, `SINAPSE_PASSWORD`):

```bash
sinapse-cli cloud --email user@example.com --output sinapse_nodes.json
```

This prints `Node ID`, `POP`, and `Type` for each node and saves the full RainMaker node schema to `sinapse_nodes.json`.

### 2. Discover the Spa on the Local Network (mDNS)

```bash
sinapse-cli local discover
```

### 3. Read All Exposed ESP32 Properties Locally

```bash
sinapse-cli local read --pop <YOUR_POP>
# Or specify the ESP32 IP directly:
sinapse-cli local read --host 192.168.1.50 --pop <YOUR_POP> --json
```

### 4. Test Writing a Property Locally

```bash
sinapse-cli local write --host 192.168.1.50 --pop <YOUR_POP> --name params --value '{"SPA":{"Power":true}}'
```

## Regenerating Protobuf Modules

The `esp_local_ctrl` and `protocomm` `.proto` definitions live in `src/sinapse_cli/proto/`. To regenerate `*_pb2.py`:

```bash
python -m grpc_tools.protoc -I src --python_out=src \
  src/sinapse_cli/proto/constants.proto \
  src/sinapse_cli/proto/sec1.proto \
  src/sinapse_cli/proto/session.proto \
  src/sinapse_cli/proto/esp_local_ctrl.proto
```

## Running Tests

```bash
pytest
```
