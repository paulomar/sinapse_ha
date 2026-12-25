"""ESP-IDF protocomm Security1 (X25519 + PoP + AES-256-CTR) session handler."""

from __future__ import annotations

import hashlib
from enum import IntEnum

from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers import Cipher, CipherContext, algorithms, modes
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from sinapse_cli.proto import constants_pb2, sec1_pb2, session_pb2


class SecurityError(Exception):
    """Raised when the Security1 handshake or cipher operation fails."""


class _State(IntEnum):
    REQUEST_0 = 0
    RESPONSE_0 = 1
    RESPONSE_1 = 2
    ESTABLISHED = 3


class Security1:
    """Implements ESP-IDF protocomm Security1 state machine."""

    def __init__(self, pop: str = "") -> None:
        self._pop = pop
        self._state = _State.REQUEST_0
        self._priv_key = x25519.X25519PrivateKey.generate()
        self._client_pub = self._priv_key.public_key().public_bytes(
            Encoding.Raw,
            PublicFormat.Raw,
        )
        self._enc: CipherContext | None = None
        self._dec: CipherContext | None = None

    @property
    def is_established(self) -> bool:
        """Return True once the Security1 handshake has completed."""
        return self._state == _State.ESTABLISHED

    def security_session(self, response_data: bytes | None) -> bytes | None:
        """Advance the Security1 handshake and return the next request payload, or None when done."""
        if self._state == _State.REQUEST_0:
            self._state = _State.RESPONSE_0
            return self._build_setup0_request()

        if self._state == _State.RESPONSE_0:
            if response_data is None:
                raise SecurityError("Missing SessionResp0 payload from device.")
            self._state = _State.RESPONSE_1
            return self._handle_setup0_response(response_data)

        if self._state == _State.RESPONSE_1:
            if response_data is None:
                raise SecurityError("Missing SessionResp1 payload from device.")
            self._handle_setup1_response(response_data)
            self._state = _State.ESTABLISHED
            return None

        return None

    def encrypt(self, data: bytes) -> bytes:
        """Encrypt a payload using the established AES-CTR stream."""
        if self._enc is None or not self.is_established:
            raise SecurityError("Security1 session is not established.")
        return self._enc.update(data)

    def decrypt(self, data: bytes) -> bytes:
        """Decrypt a payload using the established AES-CTR stream."""
        if self._dec is None or not self.is_established:
            raise SecurityError("Security1 session is not established.")
        return self._dec.update(data)

    def _build_setup0_request(self) -> bytes:
        req = session_pb2.SessionData()
        req.sec_ver = session_pb2.SecScheme1
        req.sec1.msg = sec1_pb2.Session_Command0
        req.sec1.sc0.client_pubkey = self._client_pub
        return req.SerializeToString()

    def _handle_setup0_response(self, response_data: bytes) -> bytes:
        resp = session_pb2.SessionData()
        resp.ParseFromString(response_data)
        if resp.sec_ver != session_pb2.SecScheme1 or resp.sec1.msg != sec1_pb2.Session_Response0:
            raise SecurityError("Unexpected response type during Security1 step 0.")

        sr0 = resp.sec1.sr0
        if sr0.status != constants_pb2.Success:
            raise SecurityError(f"Device rejected Security1 step 0 with status {sr0.status}.")

        device_pub = bytes(sr0.device_pubkey)
        device_random = bytes(sr0.device_random)
        if len(device_pub) != 32 or len(device_random) != 16:
            raise SecurityError("Invalid key or nonce length in SessionResp0.")

        shared_key = self._priv_key.exchange(x25519.X25519PublicKey.from_public_bytes(device_pub))
        if self._pop:
            pop_hash = hashlib.sha256(self._pop.encode("utf-8")).digest()
            shared_key = bytes(a ^ b for a, b in zip(shared_key, pop_hash))

        cipher = Cipher(algorithms.AES(shared_key), modes.CTR(device_random))
        self._enc = cipher.encryptor()
        self._dec = cipher.decryptor()

        req = session_pb2.SessionData()
        req.sec_ver = session_pb2.SecScheme1
        req.sec1.msg = sec1_pb2.Session_Command1
        req.sec1.sc1.client_verify_data = self._enc.update(device_pub)
        return req.SerializeToString()

    def _handle_setup1_response(self, response_data: bytes) -> None:
        resp = session_pb2.SessionData()
        resp.ParseFromString(response_data)
        if resp.sec_ver != session_pb2.SecScheme1 or resp.sec1.msg != sec1_pb2.Session_Response1:
            raise SecurityError("Unexpected response type during Security1 step 1.")

        sr1 = resp.sec1.sr1
        if sr1.status != constants_pb2.Success:
            raise SecurityError(f"Device rejected Security1 step 1 with status {sr1.status}.")

        assert self._dec is not None
        decrypted_verify = self._dec.update(bytes(sr1.device_verify_data))
        if decrypted_verify != self._client_pub:
            raise SecurityError("Security1 verification failed (invalid PoP or tampered handshake).")
