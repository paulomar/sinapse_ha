# Spec Delta: Local Control

## Purpose

Allows users to discover the Sinapse spa ESP32 on the local network, establish an encrypted `Security1` session, read all exposed properties, and execute test write commands to validate bidirectional local control.

## ADDED Requirements

### Requirement: Local device discovery and addressing
The CLI SHALL support connecting to the ESP32 either by explicit host/IP and port (default `8080`) or by discovering `_esp_local_ctrl._tcp.` services via mDNS on the local network.

#### Scenario: Explicit host provided
- **WHEN** the user specifies `--host <ip>` (and optional `--port`)
- **THEN** the CLI connects directly to `http://<ip>:<port>` without waiting for mDNS discovery

#### Scenario: mDNS discovery
- **WHEN** the user omits `--host` or requests discovery
- **THEN** the CLI browses `_esp_local_ctrl._tcp.` and lists or selects the discovered spa device IP and port

### Requirement: Security1 session handshake
The CLI SHALL perform the `Security1` cryptographic handshake with the ESP32 at `esp_local_ctrl/session` using the provided `PoP`.

#### Scenario: Valid PoP handshake
- **WHEN** the user provides the correct `PoP` for the target ESP32
- **THEN** the `Security1` session handshake completes successfully and encrypts subsequent control requests

#### Scenario: Invalid PoP or unreachable device
- **WHEN** the `PoP` is incorrect or the device is unreachable
- **THEN** the CLI reports a handshake or connection error and exits with a non-zero status code

### Requirement: Read all exposed properties
The CLI SHALL query `get_prop_count` and `get_prop_vals` over `esp_local_ctrl/control` and display every property's index, name, type, flags, and decoded value.

#### Scenario: Successful property read
- **WHEN** the `Security1` session is established and the user runs the read/inspect command
- **THEN** the CLI prints all properties returned by the ESP32 in a human-readable format (and optionally JSON)

### Requirement: Write property values
The CLI SHALL support sending `set_prop_vals` requests over `esp_local_ctrl/control` to update a property by index or name and verify the response status.

#### Scenario: Successful property write
- **WHEN** the user specifies a target property and valid payload (e.g., toggling a switch or setting a parameter)
- **THEN** the CLI sends the encrypted `set_prop_vals` request and reports success along with the updated value
