"""Config flow for Sinapse Home Spa integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import LocalControlError, SinapseLocalClient
from .cloud import CloudAuthError, CloudConnectionError, SinapseCloudClient, SpaNodeInfo
from .const import CONF_HOST, CONF_NODE_ID, CONF_POP, CONF_PORT, DEFAULT_PORT, DOMAIN


class SinapseConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Sinapse Home Spa."""

    VERSION = 1

    def __init__(self) -> None:
        super().__init__()
        self._nodes: list[SpaNodeInfo] = []
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._reauth_entry: config_entries.ConfigEntry | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow handler."""
        return SinapseOptionsFlow(config_entry)

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Handle the initial step where the user enters Sinapse Home credentials."""
        errors: dict[str, str] = {}

        if user_input is not None:
            email = str(user_input["email"]).strip()
            password = str(user_input["password"])
            self._host = str(user_input.get(CONF_HOST) or "").strip() or None
            self._port = int(user_input.get(CONF_PORT, DEFAULT_PORT))

            session = async_get_clientsession(self.hass)
            cloud = SinapseCloudClient(session)
            try:
                self._nodes = await cloud.login_and_get_nodes(email, password)
            except CloudAuthError:
                errors["base"] = "invalid_auth"
            except CloudConnectionError:
                errors["base"] = "cannot_connect"
            else:
                if not self._nodes:
                    errors["base"] = "no_nodes"
                elif len(self._nodes) == 1:
                    return await self._async_validate_and_create(self._nodes[0], errors)
                else:
                    return await self.async_step_select_node()

        schema = vol.Schema(
            {
                vol.Required("email"): str,
                vol.Required("password"): str,
                vol.Optional(CONF_HOST, default=self._host or ""): str,
                vol.Optional(CONF_PORT, default=self._port): int,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_select_node(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Let the user choose which spa node to configure when multiple exist."""
        errors: dict[str, str] = {}
        options = {n.node_id: f"{n.name} ({n.node_id})" for n in self._nodes}

        if user_input is not None:
            selected_id = str(user_input[CONF_NODE_ID])
            node = next((n for n in self._nodes if n.node_id == selected_id), None)
            if node is not None:
                return await self._async_validate_and_create(node, errors)
            errors["base"] = "no_nodes"

        schema = vol.Schema({vol.Required(CONF_NODE_ID): vol.In(options)})
        return self.async_show_form(step_id="select_node", data_schema=schema, errors=errors)

    async def async_step_zeroconf(
        self,
        discovery_info: Any,
    ) -> FlowResult:
        """Handle Zeroconf discovery of an _esp_local_ctrl._tcp.local. device."""
        host = str(getattr(discovery_info, "host", ""))
        port = int(getattr(discovery_info, "port", DEFAULT_PORT) or DEFAULT_PORT)
        if not host:
            return self.async_abort(reason="cannot_connect")

        self._host = host
        self._port = port

        # If an existing entry already matches this host, update it silently
        for entry in self._async_current_entries():
            if entry.data.get(CONF_HOST) == host and entry.data.get(CONF_PORT) == port:
                return self.async_abort(reason="already_configured")

        self.context["title_placeholders"] = {"host": host, "port": str(port)}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Prompt for Sinapse Home credentials after Zeroconf discovery."""
        errors: dict[str, str] = {}
        if user_input is not None:
            email = str(user_input["email"]).strip()
            password = str(user_input["password"])
            session = async_get_clientsession(self.hass)
            cloud = SinapseCloudClient(session)
            try:
                self._nodes = await cloud.login_and_get_nodes(email, password)
            except CloudAuthError:
                errors["base"] = "invalid_auth"
            except CloudConnectionError:
                errors["base"] = "cannot_connect"
            else:
                if not self._nodes:
                    errors["base"] = "no_nodes"
                elif len(self._nodes) == 1:
                    return await self._async_validate_and_create(self._nodes[0], errors)
                else:
                    return await self.async_step_select_node()

        schema = vol.Schema(
            {
                vol.Required("email"): str,
                vol.Required("password"): str,
            }
        )
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=schema,
            description_placeholders={"host": self._host or "", "port": str(self._port)},
            errors=errors,
        )

    async def async_step_reauth(
        self,
        entry_data: dict[str, Any],
    ) -> FlowResult:
        """Handle reauthentication when PoP or IP needs refreshing."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        self._host = str(entry_data.get(CONF_HOST, "")) or None
        self._port = int(entry_data.get(CONF_PORT, DEFAULT_PORT))
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Re-authenticate with cloud to refresh PoP and validate local connection."""
        errors: dict[str, str] = {}
        if user_input is not None and self._reauth_entry is not None:
            email = str(user_input["email"]).strip()
            password = str(user_input["password"])
            host = str(user_input.get(CONF_HOST) or self._host or "").strip()
            port = int(user_input.get(CONF_PORT, self._port))

            session = async_get_clientsession(self.hass)
            cloud = SinapseCloudClient(session)
            try:
                nodes = await cloud.login_and_get_nodes(email, password)
            except CloudAuthError:
                errors["base"] = "invalid_auth"
            except CloudConnectionError:
                errors["base"] = "cannot_connect"
            else:
                target_id = self._reauth_entry.data.get(CONF_NODE_ID)
                node = next((n for n in nodes if n.node_id == target_id), None)
                if node is None:
                    errors["base"] = "no_nodes"
                else:
                    try:
                        await self._async_test_local(host, port, node.pop)
                    except LocalControlError:
                        errors["base"] = "cannot_connect"
                    else:
                        new_data = {
                            CONF_NODE_ID: node.node_id,
                            CONF_POP: node.pop,
                            CONF_HOST: host,
                            CONF_PORT: port,
                        }
                        self.hass.config_entries.async_update_entry(
                            self._reauth_entry,
                            data=new_data,
                        )
                        await self.hass.config_entries.async_reload(self._reauth_entry.entry_id)
                        return self.async_abort(reason="reauth_successful")

        schema = vol.Schema(
            {
                vol.Required("email"): str,
                vol.Required("password"): str,
                vol.Required(CONF_HOST, default=self._host or ""): str,
                vol.Optional(CONF_PORT, default=self._port): int,
            }
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors)

    async def _async_validate_and_create(
        self,
        node: SpaNodeInfo,
        errors: dict[str, str],
    ) -> FlowResult:
        if not self._host:
            errors["base"] = "cannot_connect"
            return self.async_show_form(
                step_id="user",
                data_schema=vol.Schema(
                    {
                        vol.Required("email"): str,
                        vol.Required("password"): str,
                        vol.Required(CONF_HOST, default=""): str,
                        vol.Optional(CONF_PORT, default=self._port): int,
                    }
                ),
                errors=errors,
            )

        try:
            await self._async_test_local(self._host, self._port, node.pop)
        except LocalControlError:
            errors["base"] = "cannot_connect"
            return self.async_show_form(
                step_id="user",
                data_schema=vol.Schema(
                    {
                        vol.Required("email"): str,
                        vol.Required("password"): str,
                        vol.Required(CONF_HOST, default=self._host): str,
                        vol.Optional(CONF_PORT, default=self._port): int,
                    }
                ),
                errors=errors,
            )

        await self.async_set_unique_id(node.node_id)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: self._host, CONF_PORT: self._port, CONF_POP: node.pop}
        )

        return self.async_create_entry(
            title=node.name,
            data={
                CONF_NODE_ID: node.node_id,
                CONF_POP: node.pop,
                CONF_HOST: self._host,
                CONF_PORT: self._port,
            },
        )

    async def _async_test_local(self, host: str, port: int, pop: str) -> None:
        session = async_get_clientsession(self.hass)
        client = SinapseLocalClient(session, host=host, port=port, pop=pop)
        await client.async_connect()


class SinapseOptionsFlow(config_entries.OptionsFlow):
    """Handle options updates (host/port) for Sinapse Home Spa."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Allow updating the spa IP and port."""
        if user_input is not None:
            new_data = {
                **self._config_entry.data,
                CONF_HOST: str(user_input[CONF_HOST]).strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
            }
            self.hass.config_entries.async_update_entry(self._config_entry, data=new_data)
            return self.async_create_entry(title="", data={})

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST,
                    default=self._config_entry.data.get(CONF_HOST, ""),
                ): str,
                vol.Required(
                    CONF_PORT,
                    default=self._config_entry.data.get(CONF_PORT, DEFAULT_PORT),
                ): int,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
