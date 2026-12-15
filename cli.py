"""
GeoNetMap Rich Command-Line Interface (CLI) & CI/CD Notification Utility.
Authors: Zander Fajardo & Lemuel Bariuad

Usage examples:
  python cli.py myip
  python cli.py lookup 8.8.8.8 2001:4860:4860::8888 1.1.1.1
  python cli.py cidr 192.168.10.0/24
  python cli.py netconf --mode simulator
  python cli.py webex-ci --status SUCCESS --branch main --commit abc1234
"""

import argparse
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from geonetmap import __version__
from geonetmap.geolocation import GeolocationClient, resolve_target
from geonetmap.netconf_client import NetconfInspector
from geonetmap.network_mapper import analyze_cidr, probe_tcp_latency, reverse_dns
from geonetmap.webex_notifier import (
    WebexNotifier,
    format_cicd_markdown,
    format_geolocation_markdown,
)

console = Console()


def cmd_myip(args: argparse.Namespace) -> int:
    client = GeolocationClient()
    data = client.lookup_dual_stack_self(mask=args.mask)
    table = Table(
        title="GeoNetMap — Local Dual-Stack Public IP Summary",
        header_style="bold cyan",
    )
    table.add_column("Stack", style="bold")
    table.add_column("Public IP")
    table.add_column("Location")
    table.add_column("Coordinates")
    table.add_column("ASN / Organization")
    table.add_column("API Provider")

    for stack_key, label in (("ipv4", "IPv4"), ("ipv6", "IPv6")):
        rec = data.get(stack_key)
        if rec:
            loc = f"{rec['city']}, {rec['region']}, {rec['country']}"
            coords = f"{rec['latitude']}, {rec['longitude']}"
            table.add_row(
                label,
                rec["ip"],
                loc,
                coords,
                f"{rec['asn']} ({rec['org']})",
                rec["provider"],
            )
        else:
            table.add_row(label, "Not Detected", "-", "-", "-", "-")

    console.print(table)
    return 0


def cmd_lookup(args: argparse.Namespace) -> int:
    client = GeolocationClient()
    table = Table(
        title="GeoNetMap — IPv4/IPv6 Geolocation & Reachability Mapper",
        header_style="bold cyan",
    )
    table.add_column("IP Address", style="bold green")
    table.add_column("Version")
    table.add_column("Location")
    table.add_column("Coordinates")
    table.add_column("ASN / Org")
    table.add_column("Latency")
    table.add_column("Provider")

    last_rec = None
    for target in args.targets:
        resolved = resolve_target(target)
        for item in resolved:
            rec = client.lookup_ip(item["ip"])
            rec["hostname"] = reverse_dns(item["ip"]) if rec.get("is_public") else ""
            probe = (
                probe_tcp_latency(item["ip"])
                if rec.get("is_public") and not args.no_probe
                else {"latency_ms": None}
            )
            rec["latency_ms"] = probe.get("latency_ms")
            last_rec = rec
            lat_txt = f"{rec['latency_ms']} ms" if rec["latency_ms"] else "N/A"
            coords = (
                f"{rec['latitude']}, {rec['longitude']}"
                if rec.get("latitude") is not None
                else "N/A"
            )
            table.add_row(
                rec["ip"],
                rec["version"],
                f"{rec['city']}, {rec['country']}",
                coords,
                f"{rec['asn']} {rec['org']}",
                lat_txt,
                rec["provider"],
            )

    console.print(table)
    if args.notify_webex and last_rec:
        notifier = WebexNotifier()
        res = notifier.send_markdown(format_geolocation_markdown(last_rec))
        console.print(
            Panel(
                f"Mode: [bold]{res['mode']}[/bold] | Endpoint: {res['endpoint']}",
                title="Webex Teams Notification",
                border_style="cyan",
            )
        )
    return 0


def cmd_cidr(args: argparse.Namespace) -> int:
    info = analyze_cidr(args.cidr)
    table = Table(
        title=f"GeoNetMap — CIDR Subnet Analysis ({info['cidr']})",
        header_style="bold magenta",
    )
    table.add_column("Property", style="bold")
    table.add_column("Value")
    for key in (
        "cidr",
        "version",
        "scope",
        "network_address",
        "broadcast_address",
        "netmask",
        "prefix_length",
        "total_addresses",
        "usable_hosts",
        "first_usable",
        "last_usable",
    ):
        table.add_row(key.replace("_", " ").title(), str(info[key]))
    console.print(table)
    return 0


def cmd_netconf(args: argparse.Namespace) -> int:
    inspector = NetconfInspector()
    device = inspector.inspect_device(
        host=args.host,
        port=args.port,
        username=args.username,
        password=args.password,
        mode=args.mode,
    )
    table = Table(
        title=f"NETCONF Interface Inventory — {device['hostname']} ({device['mode'].upper()})",
        header_style="bold yellow",
    )
    table.add_column("Interface", style="bold")
    table.add_column("Status")
    table.add_column("IPv4 Addresses")
    table.add_column("IPv6 Addresses")
    table.add_column("Description")

    for iface in device["interfaces"]:
        status_fmt = "[green]UP[/green]" if iface["enabled"] else "[red]ADMIN-DOWN[/red]"
        table.add_row(
            iface["name"],
            status_fmt,
            ", ".join(iface["ipv4"]) or "-",
            ", ".join(iface["ipv6"]) or "-",
            iface["description"],
        )
    console.print(table)
    return 0


def cmd_webex_ci(args: argparse.Namespace) -> int:
    notifier = WebexNotifier()
    md = format_cicd_markdown(
        status=args.status,
        branch=args.branch,
        commit=args.commit,
        build_number=args.build_number,
        summary=args.summary,
    )
    result = notifier.send_markdown(md)
    console.print(
        Panel(
            f"Status: [bold]{args.status}[/bold]\n"
            f"Delivery Mode: [cyan]{result['mode']}[/cyan]\n"
            f"Endpoint: {result['endpoint']}",
            title="Jenkins -> Webex Teams Notifier",
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="geonetmap-cli",
        description=f"GeoNetMap v{__version__} — IP Geolocation & Network Mapper CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_myip = sub.add_parser("myip", help="Detect local public IPv4 & IPv6 geolocation")
    p_myip.add_argument("--mask", action="store_true", help="Mask host octets/hextets")
    p_myip.set_defaults(func=cmd_myip)

    p_lookup = sub.add_parser("lookup", help="Geolocate one or more IPs or hostnames")
    p_lookup.add_argument("targets", nargs="+", help="IPv4, IPv6, or domain targets")
    p_lookup.add_argument("--no-probe", action="store_true", help="Skip TCP latency probe")
    p_lookup.add_argument(
        "--notify-webex", action="store_true", help="Send last result to Webex Teams"
    )
    p_lookup.set_defaults(func=cmd_lookup)

    p_cidr = sub.add_parser("cidr", help="Analyze an IPv4 or IPv6 CIDR block")
    p_cidr.add_argument("cidr", help="CIDR prefix, e.g. 192.168.10.0/24 or 2001:4860::/48")
    p_cidr.set_defaults(func=cmd_cidr)

    p_nc = sub.add_parser("netconf", help="Inspect router interfaces via NETCONF/YANG")
    p_nc.add_argument("--host", default=None)
    p_nc.add_argument("--port", type=int, default=None)
    p_nc.add_argument("--username", default=None)
    p_nc.add_argument("--password", default=None)
    p_nc.add_argument("--mode", choices=["auto", "live", "simulator"], default="auto")
    p_nc.set_defaults(func=cmd_netconf)

    p_ci = sub.add_parser("webex-ci", help="Post Jenkins CI/CD build status to Webex Teams")
    p_ci.add_argument("--status", required=True, choices=["SUCCESS", "FAILURE", "UNSTABLE"])
    p_ci.add_argument("--branch", default="main")
    p_ci.add_argument("--commit", default="HEAD")
    p_ci.add_argument("--build-number", default="1")
    p_ci.add_argument("--summary", default="Automated unit tests and lint checks completed.")
    p_ci.set_defaults(func=cmd_webex_ci)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
