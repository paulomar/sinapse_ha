"""Sinapse Home (ESP RainMaker) cloud API client for one-time PoP and schema extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiohttp

SINAPSE_BASE_URL = "https://90h350n1tc.execute-api.sa-east-1.amazonaws.com/dev/v1"


class CloudAuthError(Exception):
    """Raised when Sinapse RainMaker cloud authentication or node retrieval fails."""


@dataclass(frozen=True, slots=True)
class LocalControlInfo:
    """Local control parameters extracted from a RainMaker node."""

    node_id: str
    pop: str | None
    sec_type: int | None


def extract_local_control(nodes_data: dict[str, Any]) -> list[LocalControlInfo]:
    """Extract Local Control (POP and Type) metadata from all nodes in the API payload."""
    results: list[LocalControlInfo] = []
    for node in nodes_data.get("node_details", []):
        node_id = str(node.get("id", ""))
        local_ctrl = node.get("params", {}).get("Local Control")
        if isinstance(local_ctrl, dict):
            pop = local_ctrl.get("POP")
            sec_type = local_ctrl.get("Type")
            results.append(
                LocalControlInfo(
                    node_id=node_id,
                    pop=str(pop) if pop is not None else None,
                    sec_type=int(sec_type) if sec_type is not None else None,
                )
            )
        else:
            results.append(LocalControlInfo(node_id=node_id, pop=None, sec_type=None))
    return results


class SinapseCloudClient:
    """Async client for the Sinapse Home ESP RainMaker cloud API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str = SINAPSE_BASE_URL,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")

    async def login(self, email: str, password: str) -> str:
        """Authenticate with email and password and return the access token."""
        url = f"{self._base_url}/login"
        payload = {"user_name": email, "password": password}
        try:
            async with self._session.post(url, json=payload) as resp:
                data = await resp.json(content_type=None)
                if resp.status >= 400:
                    msg = data.get("description") or data.get("error") or f"HTTP {resp.status}"
                    raise CloudAuthError(f"Login failed: {msg}")
        except aiohttp.ClientError as err:
            raise CloudAuthError(f"Network error during login: {err}") from err
        except ValueError as err:
            raise CloudAuthError(f"Invalid JSON response from login endpoint: {err}") from err

        token = data.get("accesstoken") or data.get("access_token")
        if not token:
            raise CloudAuthError("Access token not found in login response.")
        return str(token)

    async def get_nodes(self, token: str) -> dict[str, Any]:
        """Fetch full node details using the RainMaker access token."""
        url = f"{self._base_url}/user/nodes?node_details=true"
        headers = {"Authorization": token}
        try:
            async with self._session.get(url, headers=headers) as resp:
                data = await resp.json(content_type=None)
                if resp.status >= 400:
                    msg = data.get("description") or data.get("error") or f"HTTP {resp.status}"
                    raise CloudAuthError(f"Failed to fetch nodes: {msg}")
        except aiohttp.ClientError as err:
            raise CloudAuthError(f"Network error fetching nodes: {err}") from err
        except ValueError as err:
            raise CloudAuthError(f"Invalid JSON response from nodes endpoint: {err}") from err

        if not isinstance(data, dict):
            raise CloudAuthError("Unexpected response format from nodes endpoint.")
        return data
