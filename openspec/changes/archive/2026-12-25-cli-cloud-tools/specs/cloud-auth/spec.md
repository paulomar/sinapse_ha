# Spec Delta: Cloud Auth

## Purpose

Allows users to authenticate with the Sinapse Home (ESP RainMaker) cloud API once to extract their spa's local control Proof of Possession (`PoP`), security type, and full device schema.

## ADDED Requirements

### Requirement: Cloud login and token retrieval
The CLI SHALL authenticate with the Sinapse RainMaker login endpoint using the user's email and password (prompted interactively without echoing the password, or provided via CLI options/environment variables) and obtain an access token.

#### Scenario: Successful authentication
- **WHEN** the user provides valid Sinapse Home credentials
- **THEN** the CLI obtains an access token and proceeds to query node details

#### Scenario: Invalid credentials or missing token
- **WHEN** the login request fails or the response does not contain an access token
- **THEN** the CLI exits with a non-zero status code and displays a clear error message without writing partial output

### Requirement: Node details and PoP extraction
The CLI SHALL query the RainMaker `user/nodes?node_details=true` endpoint using the access token, extract `Local Control` (`POP` and `Type`) for each node, and save the full JSON response to disk.

#### Scenario: Node with Local Control enabled
- **WHEN** the API returns one or more nodes containing `params["Local Control"]`
- **THEN** the CLI prints the `Node ID`, `POP`, and `Type` for each node and writes the full node details JSON to the specified output file (default `sinapse_nodes.json`)

#### Scenario: Node without Local Control
- **WHEN** a node in the response does not contain `Local Control` parameters
- **THEN** the CLI still saves the full node details JSON and warns the user that no `Local Control` parameters were found for that node
