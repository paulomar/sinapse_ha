"""Unit tests for mDNS discovery and target resolution."""

from __future__ import annotations

import pytest

from sinapse_cli.discovery import DiscoveredDevice, resolve_target
from sinapse_cli.local_client import LocalControlError


async def test_resolve_target_explicit_host_skips_mdns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Explicit --host returns immediately without invoking mDNS discovery."""

    async def _fail_discover(timeout: float = 3.0) -> list[DiscoveredDevice]:
        raise AssertionError("mDNS discovery should not run when host is provided")

    monkeypatch.setattr("sinapse_cli.discovery.discover_devices", _fail_discover)
    host, port = await resolve_target("192.168.1.50", 8080)
    assert (host, port) == ("192.168.1.50", 8080)


async def test_resolve_target_uses_mdns_when_host_omitted(monkeypatch: pytest.MonkeyPatch) -> None:
    """When host is None, resolve_target returns the first discovered device."""

    async def _fake_discover(timeout: float = 3.0) -> list[DiscoveredDevice]:
        return [DiscoveredDevice(name="sinapse-spa._esp_local_ctrl._tcp.local.", host="10.0.0.42", port=8080)]

    monkeypatch.setattr("sinapse_cli.discovery.discover_devices", _fake_discover)
    host, port = await resolve_target(None, 8080)
    assert (host, port) == ("10.0.0.42", 8080)


async def test_resolve_target_raises_when_none_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """When mDNS finds no devices, LocalControlError is raised."""

    async def _empty_discover(timeout: float = 3.0) -> list[DiscoveredDevice]:
        return []

    monkeypatch.setattr("sinapse_cli.discovery.discover_devices", _empty_discover)
    with pytest.raises(LocalControlError, match="No _esp_local_ctrl._tcp. devices found"):
        await resolve_target(None, 8080)
