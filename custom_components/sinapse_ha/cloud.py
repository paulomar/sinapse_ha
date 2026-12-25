"""Sinapse Home (ESP RainMaker) cloud API client for one-time PoP extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import SINAPSE_BASE_URL


class CloudAuthError(Exception):
    """Raised when Sinapse RainMaker cloud authentication fails."""


class CloudConnectionError(Exception):
    """Raised when Sinapse RainMaker cloud cannot be reached."""


@dataclass(frozen=True, slots=True)
class SpaNodeInfo:
    """Node metadata extracted from the RainMaker cloud API."""

    node_id: str
    name: str
    pop: str
    sec_type: int


def extract_spa_nodes(nodes_data: dict[str, Any]) -> list[SpaNodeInfo]:
    """Extract all nodes that have Local Control (POP) enabled."""
    results: list[SpaNodeInfo] = []
    for node in nodes_data.get("node_details", []):
        node_id = str(node.get("id", ""))
        local_ctrl = node.get("params", {}).get("Local Control")
        if not isinstance(local_ctrl, dict):
            continue
        pop = local_ctrl.get("POP")
        sec_type = local_ctrl.get("Type", 1)
        if not pop:
            continue
        info = node.get("config", {}).get("info", {})
        name = str(info.get("name") or node_id)
        results.append(
            SpaNodeInfo(
                node_id=node_id,
                name=name,
                pop=str(pop),
                sec_type=int(sec_type),
            )
        )
    return results


class SinapseCloudClient:
    """Async client for one-time Sinapse Home RainMaker PoP extraction."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str = SINAPSE_BASE_URL,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")

    async def login_and_get_nodes(self, email: str, password: str) -> list[SpaNodeInfo]:
        """Authenticate and return all Spa nodes with Local Control POP."""
        token = await self._login(email, password)
        nodes_data = await self._get_nodes(token)
        return extract_spa_nodes(nodes_data)

    async def _login(self, email: str, password: str) -> str:
        url = f"{self._base_url}/login"
        payload = {"user_name": email, "password": password}
        try:
            async with self._session.post(url, json=payload) as resp:
                data = await resp.json(content_type=None)
                if resp.status in (400, 401, 403):
                    msg = data.get("description") or data.get("error") or "Invalid credentials"
                    raise CloudAuthError(msg)
                if resp.status >= 400:
                    raise CloudConnectionError(f"HTTP {resp.status}")
        except aiohttp.ClientError as err:
            raise CloudConnectionError(f"Network error: {err}") from err
        except ValueError as err:
            raise CloudConnectionError(f"Invalid JSON from login: {err}") from err

        token = data.get("accesstoken") or data.get("access_token")
        if not token:
            raise CloudAuthError("Access token missing from login response.")
        return str(token)

    async def _get_nodes(self, token: str) -> dict[str, Any]:
        url = f"{self._base_url}/user/nodes?node_details=true"
        headers = {"Authorization": token}
        try:
            async with self._session.get(url, headers=headers) as resp:
                data = await resp.json(content_type=None)
                if resp.status in (401, 403):
                    raise CloudAuthError("Unauthorized when querying nodes.")
                if resp.status >= 400:
                    raise CloudConnectionError(f"HTTP {resp.status}")
        except aiohttp.ClientError as err:
            raise CloudConnectionError(f"Network error: {err}") from err
        except ValueError as err:
            raise CloudConnectionError(f"Invalid JSON from nodes: {err}") from err

        if not isinstance(data, dict):
            raise CloudConnectionError("Unexpected nodes payload format.")
        return data
