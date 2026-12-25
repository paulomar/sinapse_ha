"""Unit tests for sinapse-cli local subcommands."""

from __future__ import annotations

import json
from typing import Any

import pytest

from sinapse_cli.cli import main
from sinapse_cli.local_client import SpaProperty


class _DummySession:
    async def __aenter__(self) -> _DummySession:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _FakeLocalClient:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.props = [
            SpaProperty(0, "config", 1, 1, b'{"node_id":"spa-1"}', {"node_id": "spa-1"}),
            SpaProperty(1, "params", 2, 3, b'{"SPA":{"Power":false}}', {"SPA": {"Power": False}}),
        ]

    async def connect(self) -> None:
        return None

    async def get_prop_count(self) -> int:
        return len(self.props)

    async def get_prop_vals(self, indices: list[int]) -> list[SpaProperty]:
        return [self.props[i] for i in indices]

    async def set_prop_vals(self, updates: list[tuple[int, bytes]]) -> None:
        for idx, raw in updates:
            old = self.props[idx]
            decoded = json.loads(raw.decode("utf-8"))
            self.props[idx] = SpaProperty(idx, old.name, old.prop_type, old.flags, raw, decoded)


def test_cli_local_read_outputs_json(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """sinapse-cli local read --json prints all decoded properties."""
    monkeypatch.setattr("aiohttp.ClientSession", lambda: _DummySession())
    monkeypatch.setattr("sinapse_cli.cli.EspLocalCtrlClient", _FakeLocalClient)

    rc = main(["local", "read", "--host", "192.168.1.50", "--pop", "pop-xyz", "--json"])
    assert rc == 0
    parsed: list[dict[str, Any]] = json.loads(capsys.readouterr().out)
    assert len(parsed) == 2
    assert parsed[0]["name"] == "config"
    assert parsed[1]["name"] == "params"


def test_cli_local_write_by_name(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """sinapse-cli local write --name resolves index and updates value."""
    monkeypatch.setattr("aiohttp.ClientSession", lambda: _DummySession())
    monkeypatch.setattr("sinapse_cli.cli.EspLocalCtrlClient", _FakeLocalClient)

    rc = main(
        [
            "local",
            "write",
            "--host",
            "192.168.1.50",
            "--pop",
            "pop-xyz",
            "--name",
            "params",
            "--value",
            '{"SPA":{"Power":true}}',
        ]
    )
    assert rc == 0
    assert "Updated [1] params: {'SPA': {'Power': True}}" in capsys.readouterr().out
