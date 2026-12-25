"""Unit tests for custom_components.sinapse_ha.config_flow."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from custom_components.sinapse_ha.client import LocalControlError
from custom_components.sinapse_ha.cloud import CloudAuthError, SpaNodeInfo
from custom_components.sinapse_ha.config_flow import SinapseConfigFlow
from custom_components.sinapse_ha.const import CONF_HOST, CONF_NODE_ID, CONF_POP, CONF_PORT


class _FakeEntries:
    def __init__(self) -> None:
        self.updated: list[dict[str, Any]] = []
        self.reloaded: list[str] = []

    def async_get_entry(self, entry_id: str) -> Any:
        return SimpleNamespace(
            entry_id=entry_id,
            data={CONF_NODE_ID: "node-1", CONF_POP: "old", CONF_HOST: "192.168.1.50", CONF_PORT: 8080},
        )

    def async_update_entry(self, entry: Any, data: dict[str, Any]) -> None:
        self.updated.append(data)

    async def async_reload(self, entry_id: str) -> None:
        self.reloaded.append(entry_id)


def _make_flow() -> SinapseConfigFlow:
    flow = SinapseConfigFlow()
    flow.hass = SimpleNamespace(config_entries=_FakeEntries())
    return flow


async def test_config_flow_user_success_stores_pop_without_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valid login + local connect creates entry with node_id, pop, host, port and NO password."""

    async def _fake_login(self: Any, email: str, password: str) -> list[SpaNodeInfo]:
        return [SpaNodeInfo(node_id="node-1", name="Sense Light 7", pop="pop-123", sec_type=1)]

    async def _fake_test_local(self: Any, host: str, port: int, pop: str) -> None:
        assert (host, port, pop) == ("192.168.1.50", 8080, "pop-123")

    monkeypatch.setattr(
        "custom_components.sinapse_ha.config_flow.SinapseCloudClient.login_and_get_nodes",
        _fake_login,
    )
    monkeypatch.setattr(SinapseConfigFlow, "_async_test_local", _fake_test_local)

    flow = _make_flow()
    result = await flow.async_step_user(
        {"email": "a@b.com", "password": "secret", CONF_HOST: "192.168.1.50", CONF_PORT: 8080}
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "Sense Light 7"
    assert result["data"] == {
        CONF_NODE_ID: "node-1",
        CONF_POP: "pop-123",
        CONF_HOST: "192.168.1.50",
        CONF_PORT: 8080,
    }
    assert "password" not in result["data"]


async def test_config_flow_invalid_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """CloudAuthError surfaces invalid_auth error on form."""

    async def _fail_login(self: Any, email: str, password: str) -> list[SpaNodeInfo]:
        raise CloudAuthError("Bad password")

    monkeypatch.setattr(
        "custom_components.sinapse_ha.config_flow.SinapseCloudClient.login_and_get_nodes",
        _fail_login,
    )

    flow = _make_flow()
    result = await flow.async_step_user(
        {"email": "a@b.com", "password": "wrong", CONF_HOST: "192.168.1.50", CONF_PORT: 8080}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_auth"}


async def test_config_flow_local_connect_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """LocalControlError surfaces cannot_connect error."""

    async def _fake_login(self: Any, email: str, password: str) -> list[SpaNodeInfo]:
        return [SpaNodeInfo(node_id="node-1", name="Sense Light 7", pop="pop-123", sec_type=1)]

    async def _fail_local(self: Any, host: str, port: int, pop: str) -> None:
        raise LocalControlError("timeout")

    monkeypatch.setattr(
        "custom_components.sinapse_ha.config_flow.SinapseCloudClient.login_and_get_nodes",
        _fake_login,
    )
    monkeypatch.setattr(SinapseConfigFlow, "_async_test_local", _fail_local)

    flow = _make_flow()
    result = await flow.async_step_user(
        {"email": "a@b.com", "password": "pw", CONF_HOST: "192.168.1.50", CONF_PORT: 8080}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_config_flow_zeroconf_and_reauth(monkeypatch: pytest.MonkeyPatch) -> None:
    """Zeroconf pre-populates host/port and reauth updates entry in place."""

    async def _fake_login(self: Any, email: str, password: str) -> list[SpaNodeInfo]:
        return [SpaNodeInfo(node_id="node-1", name="Sense Light 7", pop="new-pop", sec_type=1)]

    async def _fake_local(self: Any, host: str, port: int, pop: str) -> None:
        return None

    monkeypatch.setattr(
        "custom_components.sinapse_ha.config_flow.SinapseCloudClient.login_and_get_nodes",
        _fake_login,
    )
    monkeypatch.setattr(SinapseConfigFlow, "_async_test_local", _fake_local)

    flow = _make_flow()
    zc_res = await flow.async_step_zeroconf(SimpleNamespace(host="192.168.1.77", port=8080))
    assert zc_res["type"] == "form"
    assert zc_res["step_id"] == "zeroconf_confirm"

    flow2 = _make_flow()
    flow2.context["entry_id"] = "e1"
    await flow2.async_step_reauth({CONF_HOST: "192.168.1.50", CONF_PORT: 8080})
    reauth_res = await flow2.async_step_reauth_confirm(
        {"email": "a@b.com", "password": "pw", CONF_HOST: "192.168.1.99", CONF_PORT: 8080}
    )
    assert reauth_res["type"] == "abort"
    assert reauth_res["reason"] == "reauth_successful"
    assert flow2.hass.config_entries.updated[0][CONF_POP] == "new-pop"
    assert flow2.hass.config_entries.updated[0][CONF_HOST] == "192.168.1.99"
