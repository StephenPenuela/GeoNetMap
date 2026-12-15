"""
Network Mapper, CIDR Analyzer, Reachability Probe, and Topology Graph Engine.
Author: Stephen Penuela (Scrum Leader & Backend / Systems Architect)

Provides RFC 4632 CIDR subnet analysis (IPv4 & IPv6), unprivileged TCP RTT
reachability probing, reverse DNS PTR lookups, Haversine distance computation,
and structured topology graph generation for the GeoNetMap dashboard.
"""

import ipaddress
import math
import socket
import time
from typing import Any, Dict, List, Optional, Sequence

from geonetmap.geolocation import classify_ip_scope


def analyze_cidr(cidr_str: str) -> Dict[str, Any]:
    """
    Parse and analyze an IPv4 or IPv6 CIDR block (RFC 4632 / RFC 8200).

    Returns subnet bounds, usable host counts, masks, scope, and sample IPs.
    """
    cleaned = cidr_str.strip()
    try:
        net = ipaddress.ip_network(cleaned, strict=False)
    except ValueError as exc:
        raise ValueError(f"Invalid CIDR block '{cleaned}': {exc}") from exc

    version = f"IPv{net.version}"
    num_addresses = net.num_addresses

    if net.version == 4:
        if net.prefixlen <= 30:
            first_usable = str(net.network_address + 1)
            last_usable = str(net.broadcast_address - 1)
            usable_hosts = num_addresses - 2
        else:
            first_usable = str(net.network_address)
            last_usable = str(net.broadcast_address)
            usable_hosts = num_addresses
        broadcast = str(net.broadcast_address)
        hostmask = str(net.hostmask)
    else:
        first_usable = str(net.network_address)
        last_usable = str(net.broadcast_address)
        usable_hosts = num_addresses
        broadcast = "N/A (IPv6 uses Multicast)"
        hostmask = str(net.hostmask)

    # Extract up to 8 representative host IPs without blowing up large blocks
    sample_hosts: List[str] = []
    if num_addresses == 1:
        sample_hosts = [str(net.network_address)]
    else:
        iterator = net.hosts() if net.version == 4 and net.prefixlen <= 30 else iter(net)
        for idx, addr in enumerate(iterator):
            if idx >= 8:
                break
            sample_hosts.append(str(addr))

    return {
        "input": cleaned,
        "cidr": str(net),
        "version": version,
        "network_address": str(net.network_address),
        "broadcast_address": broadcast,
        "netmask": str(net.netmask),
        "hostmask": hostmask,
        "prefix_length": net.prefixlen,
        "total_addresses": num_addresses,
        "usable_hosts": usable_hosts,
        "first_usable": first_usable,
        "last_usable": last_usable,
        "scope": classify_ip_scope(str(net.network_address)),
        "is_private": net.is_private,
        "is_global": net.is_global,
        "sample_hosts": sample_hosts,
    }


def reverse_dns(ip_address: str) -> str:
    """Perform a reverse DNS (PTR) lookup for an IPv4 or IPv6 address."""
    try:
        hostname, _, _ = socket.gethostbyaddr(ip_address.strip())
        return hostname
    except (socket.herror, socket.gaierror, OSError):
        return ""


def probe_tcp_latency(
    ip_address: str,
    ports: Sequence[int] = (443, 80, 53),
    timeout: float = 1.5,
) -> Dict[str, Any]:
    """
    Measure TCP handshake round-trip latency (ms) without requiring root ICMP
    privileges. Supports both IPv4 (AF_INET) and IPv6 (AF_INET6).
    """
    ip_obj = ipaddress.ip_address(ip_address.strip())
    family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET

    for port in ports:
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        start = time.perf_counter()
        try:
            sock.connect((str(ip_obj), port))
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return {
                "reachable": True,
                "latency_ms": elapsed_ms,
                "port": port,
                "method": "TCP-SYN",
            }
        except (socket.timeout, OSError):
            continue
        finally:
            sock.close()

    return {
        "reachable": False,
        "latency_ms": None,
        "port": None,
        "method": "TCP-SYN",
    }


def haversine_km(
    lat1: Optional[float],
    lon1: Optional[float],
    lat2: Optional[float],
    lon2: Optional[float],
) -> Optional[float]:
    """Compute great-circle distance in kilometers between two geo coordinates."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    r_earth = 6371.0
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    d_phi = math.radians(float(lat2) - float(lat1))
    d_lam = math.radians(float(lon2) - float(lon1))
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(r_earth * c, 1)


def build_topology_graph(
    origin: Optional[Dict[str, Any]],
    mapped_nodes: List[Dict[str, Any]],
    netconf_devices: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Construct a network topology graph (nodes, edges, and summary metrics)
    connecting the local origin gateway to geolocated IPv4/IPv6 targets and
    NETCONF-managed network devices.
    """
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    seen_ids = set()

    origin_id = "origin-local"
    origin_lat = origin.get("latitude") if origin else None
    origin_lon = origin.get("longitude") if origin else None

    nodes.append(
        {
            "id": origin_id,
            "label": "Local Gateway",
            "ip": origin.get("ip", "127.0.0.1") if origin else "127.0.0.1",
            "version": origin.get("version", "Dual-Stack") if origin else "Dual-Stack",
            "type": "origin",
            "city": origin.get("city", "Local Host") if origin else "Local Host",
            "country": origin.get("country", "") if origin else "",
            "asn": origin.get("asn", "") if origin else "",
            "org": origin.get("org", "Local Workstation") if origin else "Local Workstation",
            "latitude": origin_lat,
            "longitude": origin_lon,
            "status": "online",
        }
    )
    seen_ids.add(origin_id)

    asn_groups: Dict[str, int] = {}
    ipv4_count = 0
    ipv6_count = 0

    for item in mapped_nodes:
        ip = item.get("ip")
        if not ip:
            continue
        node_id = f"ip-{ip}"
        if node_id in seen_ids:
            continue
        seen_ids.add(node_id)

        ver = item.get("version", "IPv4")
        if ver == "IPv6":
            ipv6_count += 1
        else:
            ipv4_count += 1

        asn = item.get("asn") or "Unknown"
        asn_groups[asn] = asn_groups.get(asn, 0) + 1

        dist_km = haversine_km(
            origin_lat, origin_lon, item.get("latitude"), item.get("longitude")
        )

        nodes.append(
            {
                "id": node_id,
                "label": item.get("hostname") or ip,
                "ip": ip,
                "version": ver,
                "type": "ipv6_target" if ver == "IPv6" else "ipv4_target",
                "city": item.get("city", "Unknown"),
                "country": item.get("country", "Unknown"),
                "country_code": item.get("country_code", ""),
                "asn": asn,
                "org": item.get("org", "Unknown"),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
                "latency_ms": item.get("latency_ms"),
                "distance_km": dist_km,
                "status": "reachable" if item.get("reachable", True) else "filtered",
            }
        )

        edge_label_parts = []
        if item.get("latency_ms") is not None:
            edge_label_parts.append(f"{item['latency_ms']} ms")
        if dist_km is not None:
            edge_label_parts.append(f"{dist_km:,.0f} km")

        edges.append(
            {
                "source": origin_id,
                "target": node_id,
                "protocol": ver,
                "latency_ms": item.get("latency_ms"),
                "distance_km": dist_km,
                "label": " • ".join(edge_label_parts) if edge_label_parts else ver,
            }
        )

    for dev in netconf_devices or []:
        dev_name = dev.get("hostname") or dev.get("host") or "netconf-router"
        dev_id = f"netconf-{dev_name}"
        if dev_id in seen_ids:
            continue
        seen_ids.add(dev_id)

        nodes.append(
            {
                "id": dev_id,
                "label": dev_name,
                "ip": dev.get("host", ""),
                "version": "NETCONF/YANG",
                "type": "netconf_device",
                "city": "Managed Device",
                "country": dev.get("mode", "NETCONF"),
                "asn": "RFC 6241",
                "org": f"{len(dev.get('interfaces', []))} interfaces",
                "latitude": None,
                "longitude": None,
                "status": "online",
            }
        )
        edges.append(
            {
                "source": origin_id,
                "target": dev_id,
                "protocol": "NETCONF/SSH:830",
                "latency_ms": None,
                "distance_km": None,
                "label": "NETCONF SSH:830",
            }
        )

    return {
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "ipv4_targets": ipv4_count,
            "ipv6_targets": ipv6_count,
            "unique_asns": len([a for a in asn_groups if a not in ("Unknown", "N/A")]),
            "asn_distribution": asn_groups,
        },
    }
