"""Thread/task-safe async esp_local_ctrl client with automatic Security1 re-handshake."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp

from .proto import constants_pb2, esp_local_ctrl_pb2
from .security import Security1, SecurityError


class LocalControlError(Exception):
    """Raised when local esp_local_ctrl communication fails."""


class SinapseLocalClient:
    """Async esp_local_ctrl client with serialized Security1 AES-CTR session."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = 8080,
        pop: str = "",
        timeout_seconds: float = 10.0,
    ) -> None:
        self._session = session
        self._host = host
        self._port = port
        self._pop = pop
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        self._lock = asyncio.Lock()
        self._sec: Security1 | None = None
        self._prop_indices: dict[str, int] = {}

    @property
    def host(self) -> str:
        """Return configured host."""
        return self._host

    @property
    def port(self) -> int:
        """Return configured port."""
        return self._port

    def update_endpoint(self, host: str, port: int) -> None:
        """Update target IP/port and invalidate existing session."""
        self._host = host
        self._port = port
        self._sec = None

    async def async_connect(self) -> None:
        """Establish a Security1 session if not already connected."""
        async with self._lock:
            await self._ensure_connected()

    async def async_read_all(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """Read and return (config, params) JSON dicts from the ESP32."""
        async with self._lock:
            return await self._with_reconnect(self._read_all_locked)

    async def async_get_params(self) -> dict[str, Any]:
        """Read only the params JSON dict from the ESP32."""
        async with self._lock:
            return await self._with_reconnect(self._get_params_locked)

    async def async_set_params(self, payload: dict[str, Any]) -> None:
        """Write a partial params JSON dict to the ESP32."""
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        async with self._lock:
            await self._with_reconnect(lambda: self._set_params_locked(raw))

    async def _with_reconnect(self, operation: Any) -> Any:
        try:
            await self._ensure_connected()
            return await operation()
        except LocalControlError:
            self._sec = None
            await self._ensure_connected()
            return await operation()

    async def _ensure_connected(self) -> None:
        if self._sec is not None and self._sec.is_established:
            return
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

    async def _read_all_locked(self) -> tuple[dict[str, Any], dict[str, Any]]:
        count_req = esp_local_ctrl_pb2.LocalCtrlMessage()
        count_req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyCount
        count_req.cmd_get_prop_count.SetInParent()

        count_resp = await self._send_control_locked(count_req)
        if count_resp.msg != esp_local_ctrl_pb2.TypeRespGetPropertyCount:
            raise LocalControlError("Unexpected response to get_prop_count.")
        if count_resp.resp_get_prop_count.status != constants_pb2.Success:
            raise LocalControlError(
                f"get_prop_count failed with status {count_resp.resp_get_prop_count.status}."
            )

        count = int(count_resp.resp_get_prop_count.count)
        vals_req = esp_local_ctrl_pb2.LocalCtrlMessage()
        vals_req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyValues
        vals_req.cmd_get_prop_vals.indices.extend(range(count))

        vals_resp = await self._send_control_locked(vals_req)
        if vals_resp.msg != esp_local_ctrl_pb2.TypeRespGetPropertyValues:
            raise LocalControlError("Unexpected response to get_prop_vals.")
        if vals_resp.resp_get_prop_vals.status != constants_pb2.Success:
            raise LocalControlError(
                f"get_prop_vals failed with status {vals_resp.resp_get_prop_vals.status}."
            )

        parsed: dict[str, dict[str, Any]] = {}
        self._prop_indices.clear()
        for idx, prop in enumerate(vals_resp.resp_get_prop_vals.props):
            self._prop_indices[prop.name] = idx
            try:
                parsed[prop.name] = json.loads(bytes(prop.value).decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                parsed[prop.name] = {}

        return parsed.get("config", {}), parsed.get("params", {})

    async def _get_params_locked(self) -> dict[str, Any]:
        if "params" not in self._prop_indices:
            _, params = await self._read_all_locked()
            return params

        idx = self._prop_indices["params"]
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.msg = esp_local_ctrl_pb2.TypeCmdGetPropertyValues
        req.cmd_get_prop_vals.indices.append(idx)

        resp = await self._send_control_locked(req)
        if resp.msg != esp_local_ctrl_pb2.TypeRespGetPropertyValues:
            raise LocalControlError("Unexpected response to get_prop_vals.")
        if resp.resp_get_prop_vals.status != constants_pb2.Success:
            raise LocalControlError(
                f"get_prop_vals failed with status {resp.resp_get_prop_vals.status}."
            )
        raw = bytes(resp.resp_get_prop_vals.props[0].value)
        return json.loads(raw.decode("utf-8"))

    async def _set_params_locked(self, raw_payload: bytes) -> None:
        if "params" not in self._prop_indices:
            await self._read_all_locked()

        idx = self._prop_indices.get("params", 1)
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.msg = esp_local_ctrl_pb2.TypeCmdSetPropertyValues
        item = req.cmd_set_prop_vals.props.add()
        item.index = idx
        item.value = raw_payload

        resp = await self._send_control_locked(req)
        if resp.msg != esp_local_ctrl_pb2.TypeRespSetPropertyValues:
            raise LocalControlError("Unexpected response to set_prop_vals.")
        if resp.resp_set_prop_vals.status != constants_pb2.Success:
            raise LocalControlError(
                f"set_prop_vals failed with status {resp.resp_set_prop_vals.status}."
            )

    async def _send_control_locked(
        self,
        msg: esp_local_ctrl_pb2.LocalCtrlMessage,
    ) -> esp_local_ctrl_pb2.LocalCtrlMessage:
        if self._sec is None or not self._sec.is_established:
            raise LocalControlError("Security1 session not established.")
        encrypted = self._sec.encrypt(msg.SerializeToString())
        raw_resp = await self._post_bytes("esp_local_ctrl/control", encrypted)
        try:
            decrypted = self._sec.decrypt(raw_resp)
            resp = esp_local_ctrl_pb2.LocalCtrlMessage()
            resp.ParseFromString(decrypted)
        except Exception as err:
            raise LocalControlError(f"Failed to decrypt/parse control response: {err}") from err
        return resp

    async def _post_bytes(self, endpoint: str, payload: bytes) -> bytes:
        url = f"http://{self._host}:{self._port}/{endpoint}"
        try:
            async with self._session.post(url, data=payload, timeout=self._timeout) as resp:
                if resp.status >= 400:
                    raise LocalControlError(f"HTTP {resp.status} from {endpoint}")
                return await resp.read()
        except aiohttp.ClientError as err:
            raise LocalControlError(f"Connection error on {endpoint}: {err}") from err
