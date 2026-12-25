"""Entrypoint for sinapse-cli."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import aiohttp

from sinapse_cli.cloud import (
    SINAPSE_BASE_URL,
    CloudAuthError,
    SinapseCloudClient,
    extract_local_control,
)
from sinapse_cli.discovery import discover_devices, resolve_target
from sinapse_cli.local_client import EspLocalCtrlClient, LocalControlError


def _add_local_target_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--host",
        default=os.environ.get("SINAPSE_HOST"),
        help="ESP32 IP or hostname (omit to auto-discover via mDNS).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="ESP32 esp_local_ctrl HTTP port (default: 8080).",
    )
    parser.add_argument(
        "--pop",
        default=os.environ.get("SINAPSE_POP"),
        help="Proof of Possession (PoP) string (or set SINAPSE_POP).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=3.0,
        help="mDNS discovery timeout in seconds (default: 3.0).",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="sinapse-cli",
        description="Sinapse Home cloud PoP extractor and local esp_local_ctrl validator.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )
    subparsers = parser.add_subparsers(dest="command")

    cloud_parser = subparsers.add_parser(
        "cloud",
        help="Authenticate with Sinapse cloud API and extract PoP + node schema.",
    )
    cloud_parser.add_argument(
        "--email",
        default=os.environ.get("SINAPSE_EMAIL"),
        help="Sinapse Home account email (or set SINAPSE_EMAIL).",
    )
    cloud_parser.add_argument(
        "--password",
        default=os.environ.get("SINAPSE_PASSWORD"),
        help="Sinapse Home account password (or set SINAPSE_PASSWORD).",
    )
    cloud_parser.add_argument(
        "-o",
        "--output",
        default="sinapse_nodes.json",
        help="Output JSON file path for full node details (default: sinapse_nodes.json).",
    )
    cloud_parser.add_argument(
        "--base-url",
        default=SINAPSE_BASE_URL,
        help="Override Sinapse RainMaker API base URL.",
    )

    local_parser = subparsers.add_parser(
        "local",
        help="Discover, inspect, and control the ESP32 locally via esp_local_ctrl.",
    )
    local_sub = local_parser.add_subparsers(dest="local_command")

    discover_parser = local_sub.add_parser(
        "discover",
        help="Browse _esp_local_ctrl._tcp. devices via mDNS.",
    )
    discover_parser.add_argument(
        "--timeout",
        type=float,
        default=3.0,
        help="mDNS discovery timeout in seconds (default: 3.0).",
    )
    discover_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output discovered devices as JSON.",
    )

    read_parser = local_sub.add_parser(
        "read",
        help="Connect with Security1 and list all exposed ESP32 properties.",
    )
    _add_local_target_args(read_parser)
    read_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output properties as JSON.",
    )

    write_parser = local_sub.add_parser(
        "write",
        help="Connect with Security1 and write a property value via set_prop_vals.",
    )
    _add_local_target_args(write_parser)
    target_group = write_parser.add_mutually_exclusive_group(required=True)
    target_group.add_argument(
        "--index",
        type=int,
        help="Property index to update.",
    )
    target_group.add_argument(
        "--name",
        help="Property name to update (resolved via get_prop_vals).",
    )
    write_parser.add_argument(
        "--value",
        required=True,
        help="UTF-8 string or JSON payload to write to the property.",
    )

    return parser


async def _run_cloud(args: argparse.Namespace) -> int:
    """Execute the cloud subcommand."""
    email = (args.email or input("Sinapse Home email: ")).strip()
    password = args.password if args.password is not None else getpass.getpass("Password: ")

    if not email or not password:
        print("Error: email and password are required.", file=sys.stderr)
        return 1

    async with aiohttp.ClientSession() as session:
        client = SinapseCloudClient(session, base_url=args.base_url)
        try:
            token = await client.login(email, password)
            nodes_data = await client.get_nodes(token)
        except CloudAuthError as err:
            print(f"Error: {err}", file=sys.stderr)
            return 1

    output_path = Path(args.output)
    output_path.write_text(
        json.dumps(nodes_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Saved full node details to {output_path}")

    infos = extract_local_control(nodes_data)
    if not infos:
        print("Warning: no nodes found in response.", file=sys.stderr)
        return 0

    for info in infos:
        if info.pop is not None:
            print(f"Node ID: {info.node_id} | POP: {info.pop} | Type: {info.sec_type}")
        else:
            print(
                f"Warning: Node ID {info.node_id} has no Local Control parameters.",
                file=sys.stderr,
            )
    return 0


async def _run_local_discover(args: argparse.Namespace) -> int:
    devices = await discover_devices(timeout=args.timeout)
    if args.as_json:
        print(
            json.dumps(
                [{"name": d.name, "host": d.host, "port": d.port} for d in devices],
                indent=2,
            )
        )
        return 0

    if not devices:
        print("No _esp_local_ctrl._tcp. devices found.")
        return 0

    for dev in devices:
        print(f"{dev.name} -> {dev.host}:{dev.port}")
    return 0


async def _run_local_read(args: argparse.Namespace) -> int:
    pop = args.pop if args.pop is not None else getpass.getpass("PoP: ")
    try:
        host, port = await resolve_target(args.host, args.port, timeout=args.timeout)
        async with aiohttp.ClientSession() as session:
            client = EspLocalCtrlClient(session, host=host, port=port, pop=pop)
            await client.connect()
            count = await client.get_prop_count()
            props = await client.get_prop_vals(list(range(count)))
    except LocalControlError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    if args.as_json:
        payload = [
            {
                "index": p.index,
                "name": p.name,
                "type": p.prop_type,
                "flags": p.flags,
                "value": p.decoded_value,
            }
            for p in props
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"Connected to {host}:{port} ({count} properties)")
    for p in props:
        print(f"[{p.index}] {p.name} (type={p.prop_type}, flags={p.flags}): {p.decoded_value}")
    return 0


async def _run_local_write(args: argparse.Namespace) -> int:
    pop = args.pop if args.pop is not None else getpass.getpass("PoP: ")
    try:
        host, port = await resolve_target(args.host, args.port, timeout=args.timeout)
        async with aiohttp.ClientSession() as session:
            client = EspLocalCtrlClient(session, host=host, port=port, pop=pop)
            await client.connect()

            target_index = args.index
            if target_index is None:
                count = await client.get_prop_count()
                props = await client.get_prop_vals(list(range(count)))
                matched = [p for p in props if p.name == args.name]
                if not matched:
                    raise LocalControlError(f"Property '{args.name}' not found on device.")
                target_index = matched[0].index

            await client.set_prop_vals([(target_index, args.value.encode("utf-8"))])
            updated = await client.get_prop_vals([target_index])
    except LocalControlError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    prop = updated[0]
    print(f"Updated [{prop.index}] {prop.name}: {prop.decoded_value}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the sinapse-cli entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "cloud":
        return asyncio.run(_run_cloud(args))
    if args.command == "local":
        if args.local_command == "discover":
            return asyncio.run(_run_local_discover(args))
        if args.local_command == "read":
            return asyncio.run(_run_local_read(args))
        if args.local_command == "write":
            return asyncio.run(_run_local_write(args))
        parser.parse_args(["local", "--help"])
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
