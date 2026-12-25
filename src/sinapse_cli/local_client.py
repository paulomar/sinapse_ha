"""Async client for ESP-IDF esp_local_ctrl over HTTP + Security1."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import aiohttp

from sinapse_cli.proto import constants_pb2, esp_local_ctrl_pb2
from sinapse_cli.security import Security1, SecurityError


class LocalControlError(Exception):
    """Raised when esp_local_ctrl communication or protocol handling fails."""


@dataclass(frozen=True, slots=True)
class SpaProperty:
    """Decoded property returned by esp_local_ctrl."""

    index: int
    name: str
    prop_type: int
    flags: int
    raw_value: bytes
    decoded_value: Any


def decode_property_value(raw: bytes) -> Any:
    """Best-effort decode of a raw esp_local_ctrl property value (JSON, UTF-8, or hex)."""
    if not raw:
        return ""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.hex()

    stripped = text.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            return json.loads(stripped)
        except ValueError:
            pass
    return text


class EspLocalCtrlClient:
    """Async esp_local_ctrl HTTP client with Security1 encryption."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = 8080,
        pop: str = "",
        timeout_seconds: float = 10.0,
    ) -> None:
        self._session = session
        self._base_url = f"http://{host}:{port}"
        self._pop = pop
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        self._sec: Security1 | None = None

    async def connect(self) -> None:
        """Perform the Security1 handshake on esp_local_ctrl/session."""
        sec = Security1(pop=self._pop)
        response_data: bytes | None = None
        try:
            while True:
                request_data = sec.security_session(response_data)
                if request_data is None:
                    break
                response_data = await self._post_bytes("esp_local_ctrl/session", request_data)
        except SecurityError as err:
            raise LocalControlError(str(err)) from err
        self._sec = sec

    async def get_prop_count(self) -> int:
        """Return the number of properties exposed by the device."""
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyCount
        req.cmd_get_prop_count.SetInParent()

        resp = await self._send_control(req)
        if resp.msg != esp_local_ctrl_pb2.TypeRespGetPropertyCount:
            raise LocalControlError("Unexpected response type for get_prop_count.")
        if resp.resp_get_prop_count.status != constants_pb2.Success:
            raise LocalControlError(
                f"get_prop_count failed with status {resp.resp_get_prop_count.status}."
            )
        return int(resp.resp_get_prop_count.count)

    async def get_prop_vals(self, indices: list[int]) -> list[SpaProperty]:
        """Read and decode property values for the given indices."""
        if not indices:
            return []
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyValues
        req.cmd_get_prop_vals.indices.extend(indices)

        resp = await self._send_control(req)
        if resp.msg != esp_local_ctrl_pb2.TypeRespGetPropertyValues:
            raise LocalControlError("Unexpected response type for get_prop_vals.")
        if resp.resp_get_prop_vals.status != constants_pb2.Success:
            raise LocalControlError(
                f"get_prop_vals failed with status {resp.resp_get_prop_vals.status}."
            )

        results: list[SpaProperty] = []
        for idx, prop in zip(indices, resp.resp_get_prop_vals.props):
            raw = bytes(prop.value)
            results.append(
                SpaProperty(
                    index=idx,
                    name=prop.name,
                    prop_type=int(prop.type),
                    flags=int(prop.flags),
                    raw_value=raw,
                    decoded_value=decode_property_value(raw),
                )
            )
        return results

    async def set_prop_vals(self, updates: list[tuple[int, bytes]]) -> None:
        """Write raw byte values to the specified property indices."""
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.msg = esp_local_ctrl_pb2.TypeCmdSetPropertyValues
        for index, value in updates:
            item = req.cmd_set_prop_vals.props.add()
            item.index = index
            item.value = value

        resp = await self._send_control(req)
        if resp.msg != esp_local_ctrl_pb2.TypeRespSetPropertyValues:
            raise LocalControlError("Unexpected response type for set_prop_vals.")
        if resp.resp_set_prop_vals.status != constants_pb2.Success:
            raise LocalControlError(
                f"set_prop_vals failed with status {resp.resp_set_prop_vals.status}."
            )

    async def _send_control(
        self,
        msg: esp_local_ctrl_pb2.LocalCtrlMessage,
    ) -> esp_local_ctrl_pb2.LocalCtrlMessage:
        if self._sec is None or not self._sec.is_established:
            raise LocalControlError("Not connected; call connect() first.")
        encrypted = self._sec.encrypt(msg.SerializeToString())
        raw_resp = await self._post_bytes("esp_local_ctrl/control", encrypted)
        decrypted = self._sec.decrypt(raw_resp)
        resp = esp_local_ctrl_pb2.LocalCtrlMessage()
        resp.ParseFromString(decrypted)
        return resp

    async def _post_bytes(self, endpoint: str, payload: bytes) -> bytes:
        url = f"{self._base_url}/{endpoint}"
        try:
            async with self._session.post(url, data=payload, timeout=self._timeout) as resp:
                if resp.status >= 400:
                    raise LocalControlError(f"HTTP {resp.status} from {endpoint}")
                return await resp.read()
        except aiohttp.ClientError as err:
            raise LocalControlError(f"Connection error on {endpoint}: {err}") from err
