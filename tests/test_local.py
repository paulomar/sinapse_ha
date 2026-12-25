"""Unit tests for Security1 handshake and EspLocalCtrlClient."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from sinapse_cli.local_client import EspLocalCtrlClient, LocalControlError, decode_property_value
from sinapse_cli.proto import constants_pb2, esp_local_ctrl_pb2, sec1_pb2, session_pb2
from sinapse_cli.security import Security1, SecurityError


class _FakeDeviceSecurity1:
    """Simulates the ESP32 side of protocomm Security1 + esp_local_ctrl."""

    def __init__(self, pop: str) -> None:
        self._pop = pop
        self._priv = x25519.X25519PrivateKey.generate()
        self._pub = self._priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self._random = b"\xaa" * 16
        self._enc: Any = None
        self._dec: Any = None
        self.props: list[tuple[str, int, int, bytes]] = [
            ("config", 1, 1, b'{"node_id":"spa-1"}'),
            ("params", 2, 3, b'{"SPA":{"Power":false}}'),
        ]

    def handle_session(self, req_bytes: bytes) -> bytes:
        req = session_pb2.SessionData()
        req.ParseFromString(req_bytes)

        if req.sec1.msg == sec1_pb2.Session_Command0:
            client_pub = bytes(req.sec1.sc0.client_pubkey)
            self._client_pub = client_pub
            shared = self._priv.exchange(x25519.X25519PublicKey.from_public_bytes(client_pub))
            if self._pop:
                pop_hash = hashlib.sha256(self._pop.encode("utf-8")).digest()
                shared = bytes(a ^ b for a, b in zip(shared, pop_hash))
            cipher = Cipher(algorithms.AES(shared), modes.CTR(self._random))
            self._enc = cipher.encryptor()
            self._dec = cipher.decryptor()

            resp = session_pb2.SessionData()
            resp.sec_ver = session_pb2.SecScheme1
            resp.sec1.msg = sec1_pb2.Session_Response0
            resp.sec1.sr0.status = constants_pb2.Success
            resp.sec1.sr0.device_pubkey = self._pub
            resp.sec1.sr0.device_random = self._random
            return resp.SerializeToString()

        if req.sec1.msg == sec1_pb2.Session_Command1:
            decrypted_pub = self._dec.update(bytes(req.sec1.sc1.client_verify_data))
            resp = session_pb2.SessionData()
            resp.sec_ver = session_pb2.SecScheme1
            resp.sec1.msg = sec1_pb2.Session_Response1
            if decrypted_pub != self._pub:
                resp.sec1.sr1.status = constants_pb2.CryptoError
            else:
                resp.sec1.sr1.status = constants_pb2.Success
                resp.sec1.sr1.device_verify_data = self._enc.update(self._client_pub)
            return resp.SerializeToString()

        raise AssertionError("Unexpected session message")

    def handle_control(self, encrypted_req: bytes) -> bytes:
        req = esp_local_ctrl_pb2.LocalCtrlMessage()
        req.ParseFromString(self._dec.update(encrypted_req))

        resp = esp_local_ctrl_pb2.LocalCtrlMessage()
        if req.msg == esp_local_ctrl_pb2.TypeCmdGetPropertyCount:
            resp.msg = esp_local_ctrl_pb2.TypeRespGetPropertyCount
            resp.resp_get_prop_count.status = constants_pb2.Success
            resp.resp_get_prop_count.count = len(self.props)
        elif req.msg == esp_local_ctrl_pb2.TypeCmdGetPropertyValues:
            resp.msg = esp_local_ctrl_pb2.TypeRespGetPropertyValues
            resp.resp_get_prop_vals.status = constants_pb2.Success
            for idx in req.cmd_get_prop_vals.indices:
                name, ptype, flags, val = self.props[idx]
                item = resp.resp_get_prop_vals.props.add()
                item.status = constants_pb2.Success
                item.name = name
                item.type = ptype
                item.flags = flags
                item.value = val
        elif req.msg == esp_local_ctrl_pb2.TypeCmdSetPropertyValues:
            for p in req.cmd_set_prop_vals.props:
                name, ptype, flags, _ = self.props[p.index]
                self.props[p.index] = (name, ptype, flags, bytes(p.value))
            resp.msg = esp_local_ctrl_pb2.TypeRespSetPropertyValues
            resp.resp_set_prop_vals.status = constants_pb2.Success

        return self._enc.update(resp.SerializeToString())


class _FakeHttpResponse:
    def __init__(self, status: int, body: bytes) -> None:
        self.status = status
        self._body = body

    async def read(self) -> bytes:
        return self._body

    async def __aenter__(self) -> _FakeHttpResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _FakeHttpSession:
    def __init__(self, device: _FakeDeviceSecurity1) -> None:
        self._device = device

    def post(self, url: str, data: bytes, **kwargs: Any) -> _FakeHttpResponse:
        if url.endswith("/esp_local_ctrl/session"):
            return _FakeHttpResponse(200, self._device.handle_session(data))
        if url.endswith("/esp_local_ctrl/control"):
            return _FakeHttpResponse(200, self._device.handle_control(data))
        return _FakeHttpResponse(404, b"")


def test_security1_handshake_valid_and_invalid_pop() -> None:
    """Security1 succeeds with matching PoP and fails with wrong PoP."""
    dev = _FakeDeviceSecurity1(pop="my-secret-pop")
    client_ok = Security1(pop="my-secret-pop")

    resp: bytes | None = None
    while True:
        req = client_ok.security_session(resp)
        if req is None:
            break
        resp = dev.handle_session(req)
    assert client_ok.is_established

    dev_bad = _FakeDeviceSecurity1(pop="my-secret-pop")
    client_bad = Security1(pop="wrong-pop")
    resp = None
    with pytest.raises(SecurityError):
        while True:
            req = client_bad.security_session(resp)
            if req is None:
                break
            resp = dev_bad.handle_session(req)


async def test_local_client_read_and_write() -> None:
    """EspLocalCtrlClient connects, reads properties, and writes updated property values."""
    dev = _FakeDeviceSecurity1(pop="pop-123")
    http_session = _FakeHttpSession(dev)
    client = EspLocalCtrlClient(http_session, host="192.168.1.50", port=8080, pop="pop-123")  # type: ignore[arg-type]

    await client.connect()
    count = await client.get_prop_count()
    assert count == 2

    props = await client.get_prop_vals([0, 1])
    assert props[0].name == "config"
    assert props[0].decoded_value == {"node_id": "spa-1"}
    assert props[1].name == "params"
    assert props[1].decoded_value == {"SPA": {"Power": False}}

    await client.set_prop_vals([(1, b'{"SPA":{"Power":true}}')])
    updated = await client.get_prop_vals([1])
    assert updated[0].decoded_value == {"SPA": {"Power": True}}


async def test_local_client_wrong_pop_raises() -> None:
    """Invalid PoP raises LocalControlError during connect()."""
    dev = _FakeDeviceSecurity1(pop="real-pop")
    client = EspLocalCtrlClient(_FakeHttpSession(dev), host="192.168.1.50", pop="bad-pop")  # type: ignore[arg-type]
    with pytest.raises(LocalControlError):
        await client.connect()


def test_decode_property_value_fallbacks() -> None:
    """decode_property_value handles JSON, plain text, empty bytes, and binary."""
    assert decode_property_value(b"") == ""
    assert decode_property_value(b'{"a":1}') == {"a": 1}
    assert decode_property_value(b"hello") == "hello"
    assert decode_property_value(b"\xff\x00") == "ff00"
