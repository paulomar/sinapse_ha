# Sinapse Home Spa (`sinapse_ha`)

100% local Home Assistant integration (and validation CLI) for **Sinapse Home** (ESP32 / ESP RainMaker) spa controllers.

## Home Assistant Integration (HACS / Custom Component)

### Installation

1. **Via HACS (Custom Repository):**
   - Open HACS → **Integrations** → **⋮** → **Custom repositories**
   - Add `https://github.com/paulomar/sinapse_ha` with category **Integration**
   - Search for **Sinapse Home Spa**, install it, and restart Home Assistant.
2. **Manual:**
   - Copy `custom_components/sinapse_ha` into your Home Assistant `<config>/custom_components/` directory and restart Home Assistant.

### Setup

1. Go to **Settings → Devices & Services → Add Integration → Sinapse Home Spa** (or accept the automatic Zeroconf discovery).
2. Enter your **Sinapse Home** app email and password once.
   - The integration logs in to the Sinapse RainMaker cloud **only once** to retrieve your spa's local `PoP` (Proof of Possession) and never stores your password.
3. All spa controls (`Painel`, `Aquecedor`, `Hidro 1/2`, `Auxiliar`, `Filtro`, `Enchimento`, `Cromoterapia`, sensors) are created automatically and controlled **100% locally** via `esp_local_ctrl` (`Security1`).

---

## Validation CLI (`sinapse-cli`)

Standalone CLI tools to extract `PoP` and test local `esp_local_ctrl` communication from any workstation.

### Installation

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Usage

```bash
# 1. Extract PoP and node schema from Sinapse cloud
sinapse-cli cloud

# 2. Discover spa on local network (mDNS)
sinapse-cli local discover

# 3. Read all exposed ESP32 properties locally
sinapse-cli local read --pop <YOUR_POP> --json

# 4. Write a property locally
sinapse-cli local write --pop <YOUR_POP> --name params --value '{"Cromoterapia":{"Status":false}}'
```

## Regenerating Protobuf Modules

```bash
python -m grpc_tools.protoc -I src --python_out=src \
  src/sinapse_cli/proto/constants.proto \
  src/sinapse_cli/proto/sec1.proto \
  src/sinapse_cli/proto/session.proto \
  src/sinapse_cli/proto/esp_local_ctrl.proto

python -m grpc_tools.protoc -I . --python_out=. \
  custom_components/sinapse_ha/proto/constants.proto \
  custom_components/sinapse_ha/proto/sec1.proto \
  custom_components/sinapse_ha/proto/session.proto \
  custom_components/sinapse_ha/proto/esp_local_ctrl.proto
```

## Running Tests

```bash
pytest
```
