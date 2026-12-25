"""Unit tests for custom_components.sinapse_ha.client and cloud."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from custom_components.sinapse_ha.client import LocalControlError, SinapseLocalClient
from custom_components.sinapse_ha.cloud import extract_spa_nodes
from custom_components.sinapse_ha.proto import constants_pb2, esp_local_ctrl_pb2, sec1_pb2, session_pb2


class _FakeEsp32:
    def __init__(self, pop: str) -> None:
        self._pop = pop
        self._priv = x25519.X25519PrivateKey.generate()
        self._pub = self._priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self._random = b"\x55" * 16
        self._ctx: Any = None
        self.handshakes = 0
        self.fail_next_control = False
        self.config = {"node_id": "node-1", "info": {"name": "Sense Light 7"}, "devices": []}
        self.params: dict[str, Any] = {"Cromoterapia": {"Status": False}}

    def handle_session(self, req_bytes: bytes) -> bytes:
        req = session_pb2.SessionData()
        req.ParseFromString(req_bytes)
        if req.sec1.msg == sec1_pb2.Session_Command0:
            self._client_pub = bytes(req.sec1.sc0.client_pubkey)
            shared = self._priv.exchange(x25519.X25519PublicKey.from_public_bytes(self._client_pub))
            if self._pop:
                shared = bytes(a ^ b for a, b in zip(shared, hashlib.sha256(self._pop.encode()).digest()))
            self._ctx = Cipher(algorithms.AES(shared), modes.CTR(self._random)).encryptor()
            resp = session_pb2.SessionData()
            resp.sec_ver = session_pb2.SecScheme1
            resp.sec1.msg = sec1_pb2.Session_Response0
            resp.sec1.sr0.status = constants_pb2.Success
            resp.sec1.sr0.device_pubkey = self._pub
            resp.sec1.sr0.device_random = self._random
            return resp.SerializeToString()

        if req.sec1.msg == sec1_pb2.Session_Command1:
            dec = self._ctx.update(bytes(req.sec1.sc1.client_verify_data))
            resp = session_pb2.SessionData()
            resp.sec_ver = session_pb2.SecScheme1
            resp.sec1.msg = sec1_pb2.Session_Response1
            if dec != self._pub:
                resp.sec1.sr1.status = constants_pb2.CryptoError
            else:
                self.handshakes += 1
                resp.sec1.sr1.status = constants_pb2.Success
                resp.sec1.sr1.device_verify_data = self._ctx.update(self._client_pub)
            return resp.SerializeToString()

        raise AssertionError("Unexpected session message")

    def handle_control(self, encrypted_req: bytes) -> tuple[int, bytes]:
        if self.fail_next_control:
            self.fail_next_control = False
            return 500, b""

        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.ParseFromString(self._ctx.update(encrypted_req))

        resp = esp_local_ctrl_pb2.LocalCtrlMessage()
        if req.msg == esp_local_ctrl_pb2.TypeCmdGetPropertyCount:
            resp.msg = esp_local_ctrl_pb2.TypeRespGetPropertyCount
            resp.resp_get_prop_count.status = constants_pb2.Success
            resp.resp_get_prop_count.count = 2
        elif req.msg == esp_local_ctrl_pb2.TypeCmdGetPropertyValues:
            resp.msg = esp_local_ctrl_pb2.TypeRespGetPropertyValues
            resp.resp_get_prop_vals.status = constants_pb2.Success
            for idx in req.cmd_get_prop_vals.indices:
                item = resp.resp_get_prop_vals.props.add()
                item.status = constants_pb2.Success
                if idx == 0:
                    item.name = "config"
                    item.value = json.dumps(self.config).encode()
                else:
                    item.name = "params"
                    item.value = json.dumps(self.params).encode()
        elif req.msg == esp_local_ctrl_pb2.TypeCmdSetPropertyValues:
            for p in req.cmd_set_prop_vals.props:
                patch = json.loads(bytes(p.value).decode())
                for k, v in patch.items():
                    self.params.setdefault(k, {}).update(v)
            resp.msg = esp_local_ctrl_pb2.TypeRespSetPropertyValues
            resp.resp_set_prop_vals.status = constants_pb2.Success

        return 200, self._ctx.update(resp.SerializeToString())


class _FakeHttpResp:
    def __init__(self, status: int, body: bytes) -> None:
        self.status = status
        self._body = body

    async def read(self) -> bytes:
        return self._body

    async def __aenter__(self) -> _FakeHttpResp:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _FakeHttpSession:
    def __init__(self, device: _FakeEsp32) -> None:
        self._device = device

    def post(self, url: str, data: bytes, **kwargs: Any) -> _FakeHttpResp:
        if url.endswith("/esp_local_ctrl/session"):
            return _FakeHttpResp(200, self._device.handle_session(data))
        status, body = self._device.handle_control(data)
        return _FakeHttpResp(status, body)


async def test_concurrent_operations_and_auto_rehandshake() -> None:
    """Concurrent reads/writes serialize cleanly and recover from a dropped session."""
    dev = _FakeEsp32(pop="spa-pop")
    client = SinapseLocalClient(_FakeHttpSession(dev), host="192.168.1.50", pop="spa-pop")  # type: ignore[arg-type]

    cfg, params = await client.async_read_all()
    assert cfg["node_id"] == "node-1"
    assert params["Cromoterapia"]["Status"] is False
    assert dev.handshakes == 1

    # Simulate ESP32 reboot / session loss before next command
    dev.fail_next_control = True
    await asyncio.gather(
        client.async_set_params({"Cromoterapia": {"Status": True}}),
        client.async_get_params(),
    )
    assert dev.handshakes == 2
    latest = await client.async_get_params()
    assert latest["Cromoterapia"]["Status"] is True


async def test_invalid_pop_raises_local_control_error() -> None:
    """Wrong PoP raises LocalControlError."""
    dev = _FakeEsp32(pop="real")
    client = SinapseLocalClient(_FakeHttpSession(dev), host="192.168.1.50", pop="wrong")  # type: ignore[arg-type]
    with pytest.raises(LocalControlError):
        await client.async_connect()


def test_extract_spa_nodes() -> None:
    """extract_spa_nodes extracts nodes with Local Control POP."""
    payload = {
        "node_details": [
            {
                "id": "ZAWk",
                "config": {"info": {"name": "Sense Light 7"}},
                "params": {"Local Control": {"POP": "abc", "Type": 1}},
            },
            {"id": "no-lc", "params": {}},
        ]
    }
    nodes = extract_spa_nodes(payload)
    assert len(nodes) == 1
    assert nodes[0].node_id == "ZAWk"
    assert nodes[0].name == "Sense Light 7"
    assert nodes[0].pop == "abc"
