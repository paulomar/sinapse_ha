"""Unit tests for Sinapse cloud auth client and CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from sinapse_cli.cli import main
from sinapse_cli.cloud import CloudAuthError, SinapseCloudClient, extract_local_control


class _FakeResponse:
    """Minimal async context manager mocking aiohttp.ClientResponse."""

    def __init__(self, status: int, payload: Any) -> None:
        self.status = status
        self._payload = payload

    async def json(self, content_type: str | None = None) -> Any:
        return self._payload

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _FakeSession:
    """Minimal mock for aiohttp.ClientSession."""

    def __init__(self, responses: dict[str, _FakeResponse]) -> None:
        self._responses = responses
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append(("POST", url, kwargs))
        return self._responses[url]

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append(("GET", url, kwargs))
        return self._responses[url]

    async def __aenter__(self) -> _FakeSession:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


async def test_cloud_client_login_and_get_nodes() -> None:
    """Login returns token and get_nodes returns node details."""
    base = "https://example.test/v1"
    nodes_payload = {
        "node_details": [
            {
                "id": "node-123",
                "params": {"Local Control": {"POP": "abc12345", "Type": 1}},
            }
        ]
    }
    session = _FakeSession(
        {
            f"{base}/login": _FakeResponse(200, {"accesstoken": "tok-xyz"}),
            f"{base}/user/nodes?node_details=true": _FakeResponse(200, nodes_payload),
        }
    )
    client = SinapseCloudClient(session, base_url=base)  # type: ignore[arg-type]

    token = await client.login("user@example.com", "secret")
    assert token == "tok-xyz"

    data = await client.get_nodes(token)
    infos = extract_local_control(data)
    assert len(infos) == 1
    assert infos[0].node_id == "node-123"
    assert infos[0].pop == "abc12345"
    assert infos[0].sec_type == 1


async def test_cloud_client_missing_token_raises() -> None:
    """Missing access token raises CloudAuthError."""
    base = "https://example.test/v1"
    session = _FakeSession({f"{base}/login": _FakeResponse(200, {"status": "ok"})})
    client = SinapseCloudClient(session, base_url=base)  # type: ignore[arg-type]

    with pytest.raises(CloudAuthError, match="Access token not found"):
        await client.login("user@example.com", "secret")


async def test_cloud_client_http_error_raises() -> None:
    """HTTP 401 raises CloudAuthError with server description."""
    base = "https://example.test/v1"
    session = _FakeSession(
        {f"{base}/login": _FakeResponse(401, {"description": "Invalid credentials"})}
    )
    client = SinapseCloudClient(session, base_url=base)  # type: ignore[arg-type]

    with pytest.raises(CloudAuthError, match="Invalid credentials"):
        await client.login("user@example.com", "wrong")


def test_cli_cloud_writes_output_and_prints_pop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """sinapse-cli cloud writes JSON file and prints Node ID, POP, and Type."""
    base = "https://example.test/v1"
    nodes_payload = {
        "node_details": [
            {
                "id": "spa-01",
                "params": {"Local Control": {"POP": "pop999", "Type": 1}},
            },
            {
                "id": "spa-02",
                "params": {},
            },
        ]
    }
    fake_session = _FakeSession(
        {
            f"{base}/login": _FakeResponse(200, {"access_token": "tok-abc"}),
            f"{base}/user/nodes?node_details=true": _FakeResponse(200, nodes_payload),
        }
    )
    monkeypatch.setattr("aiohttp.ClientSession", lambda: fake_session)

    out_file = tmp_path / "nodes.json"
    rc = main(
        [
            "cloud",
            "--email",
            "a@b.com",
            "--password",
            "pw",
            "--output",
            str(out_file),
            "--base-url",
            base,
        ]
    )
    assert rc == 0
    assert json.loads(out_file.read_text(encoding="utf-8")) == nodes_payload

    captured = capsys.readouterr()
    assert "Node ID: spa-01 | POP: pop999 | Type: 1" in captured.out
    assert "spa-02 has no Local Control parameters" in captured.err


def test_cli_cloud_auth_failure_does_not_write_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Failed login exits non-zero and does not write output file."""
    base = "https://example.test/v1"
    fake_session = _FakeSession(
        {f"{base}/login": _FakeResponse(401, {"description": "Bad password"})}
    )
    monkeypatch.setattr("aiohttp.ClientSession", lambda: fake_session)

    out_file = tmp_path / "nodes.json"
    rc = main(
        [
            "cloud",
            "--email",
            "a@b.com",
            "--password",
            "bad",
            "--output",
            str(out_file),
            "--base-url",
            base,
        ]
    )
    assert rc == 1
    assert not out_file.exists()
    assert "Bad password" in capsys.readouterr().err
