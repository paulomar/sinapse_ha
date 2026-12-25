"""mDNS discovery for ESP Local Control (_esp_local_ctrl._tcp.local.) devices."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from zeroconf import ServiceStateChange, Zeroconf
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf

from sinapse_cli.local_client import LocalControlError

MDNS_SERVICE_TYPE = "_esp_local_ctrl._tcp.local."


@dataclass(frozen=True, slots=True)
class DiscoveredDevice:
    """An ESP Local Control device discovered via mDNS."""

    name: str
    host: str
    port: int


async def discover_devices(timeout: float = 3.0) -> list[DiscoveredDevice]:
    """Browse _esp_local_ctrl._tcp.local. on the local network and return found devices."""
    found: dict[str, DiscoveredDevice] = {}
    azc = AsyncZeroconf()

    async def _resolve(zc: Zeroconf, service_type: str, name: str) -> None:
        info = AsyncServiceInfo(service_type, name)
        if await info.async_request(zc, 2000):
            addresses = info.parsed_addresses()
            if addresses and info.port:
                found[name] = DiscoveredDevice(
                    name=name,
                    host=addresses[0],
                    port=int(info.port),
                )

    pending: set[asyncio.Task[None]] = set()

    def _on_service_state_change(
        zeroconf: Zeroconf,
        service_type: str,
        name: str,
        state_change: ServiceStateChange,
    ) -> None:
        if state_change in (ServiceStateChange.Added, ServiceStateChange.Updated):
            task = asyncio.create_task(_resolve(zeroconf, service_type, name))
            pending.add(task)
            task.add_done_callback(pending.discard)

    browser = AsyncServiceBrowser(
        azc.zeroconf,
        MDNS_SERVICE_TYPE,
        handlers=[_on_service_state_change],
    )
    try:
        await asyncio.sleep(timeout)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
    finally:
        await browser.async_cancel()
        await azc.async_close()

    return list(found.values())


async def resolve_target(
    host: str | None,
    port: int = 8080,
    timeout: float = 3.0,
) -> tuple[str, int]:
    """Return explicit (host, port) or discover the first device via mDNS."""
    if host:
        return host, port
    devices = await discover_devices(timeout=timeout)
    if not devices:
        raise LocalControlError("No _esp_local_ctrl._tcp. devices found via mDNS.")
    return devices[0].host, devices[0].port
