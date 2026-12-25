# Spec Delta: HA Config Flow

## Purpose

Provides a Home Assistant UI configuration and Zeroconf discovery flow that authenticates once with the Sinapse Home cloud API to retrieve the spa's `PoP`, validates local `Security1` connectivity, and stores connection metadata securely in a `ConfigEntry`.

## ADDED Requirements

### Requirement: One-time cloud credential setup
The config flow SHALL prompt the user for their Sinapse Home email and password, authenticate with the RainMaker API to retrieve the node list and `PoP`, and SHALL NOT persist the user's password in the `ConfigEntry`.

#### Scenario: Single node found and verified locally
- **WHEN** the user submits valid Sinapse Home credentials and the spa is reachable on the local network (via mDNS or user-entered host)
- **THEN** the integration verifies the `Security1` handshake using the extracted `PoP` and creates a `ConfigEntry` storing `node_id`, `pop`, `host`, and `port`

#### Scenario: Invalid cloud credentials
- **WHEN** the cloud login fails
- **THEN** the config flow displays an `invalid_auth` error on the form without creating an entry

#### Scenario: Multiple nodes on account
- **WHEN** the RainMaker account contains more than one node with `Local Control`
- **THEN** the config flow prompts the user to select which spa node to add

### Requirement: Zeroconf discovery and manual host fallback
The integration SHALL declare `_esp_local_ctrl._tcp.local.` Zeroconf discovery in its manifest and allow the user to either pick a discovered host or enter the spa IP/port manually.

#### Scenario: Zeroconf discovery triggers setup
- **WHEN** Home Assistant discovers an `_esp_local_ctrl._tcp.local.` service on the LAN
- **THEN** the integration offers a discovery flow pre-populated with the discovered `host` and `port`

#### Scenario: Local connection fails during setup
- **WHEN** the `Security1` handshake or local connection fails during setup
- **THEN** the config flow displays a `cannot_connect` error and allows retrying with a different host or port

### Requirement: Reauthentication and host update
The integration SHALL support updating the `host`, `port`, or `pop` via reauthentication or options flow without losing entity IDs or history.

#### Scenario: Spa IP changes or PoP is reset
- **WHEN** the user triggers reauthentication or updates host/port in options
- **THEN** the `ConfigEntry` is updated in place using `node_id` as `unique_id` and reloads cleanly
