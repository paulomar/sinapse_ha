"""Constants for the Sinapse Home Spa integration."""

from __future__ import annotations

DOMAIN = "sinapse_ha"

CONF_NODE_ID = "node_id"
CONF_POP = "pop"
CONF_HOST = "host"
CONF_PORT = "port"

DEFAULT_PORT = 8080
DEFAULT_SCAN_INTERVAL = 10

SINAPSE_BASE_URL = "https://90h350n1tc.execute-api.sa-east-1.amazonaws.com/dev/v1"

PLATFORMS = [
    "switch",
    "climate",
    "light",
    "number",
    "binary_sensor",
    "button",
]
