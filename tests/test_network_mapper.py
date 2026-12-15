"""
Unit Tests for Network Mapper, CIDR Subnet Analyzer, and Topology Graph Engine.
Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
"""

import unittest

from geonetmap.network_mapper import (
    analyze_cidr,
    build_topology_graph,
    haversine_km,
)


class TestNetworkMapper(unittest.TestCase):
    """Validates IPv4/IPv6 CIDR math, Haversine distance, and topology output."""

    def test_analyze_ipv4_cidr_slash24(self):
        result = analyze_cidr("192.168.10.42/24")
        self.assertEqual(result["cidr"], "192.168.10.0/24")
        self.assertEqual(result["version"], "IPv4")
        self.assertEqual(result["network_address"], "192.168.10.0")
        self.assertEqual(result["broadcast_address"], "192.168.10.255")
        self.assertEqual(result["usable_hosts"], 254)
        self.assertEqual(result["first_usable"], "192.168.10.1")
        self.assertEqual(result["last_usable"], "192.168.10.254")
        self.assertTrue(result["is_private"])
        self.assertEqual(len(result["sample_hosts"]), 8)

    def test_analyze_ipv6_cidr_prefix(self):
        result = analyze_cidr("2001:4860:4860::/48")
        self.assertEqual(result["version"], "IPv6")
        self.assertEqual(result["prefix_length"], 48)
        self.assertTrue(result["is_global"])
        self.assertIn("Multicast", result["broadcast_address"])

    def test_invalid_cidr_raises_value_error(self):
        with self.assertRaises(ValueError):
            analyze_cidr("192.168.1.0/99")

    def test_haversine_distance_manila_to_mountain_view(self):
        dist = haversine_km(14.5995, 120.9842, 37.3860, -122.0838)
        self.assertIsNotNone(dist)
        self.assertGreater(dist, 11000.0)
        self.assertLess(dist, 12000.0)

    def test_build_topology_graph_counts(self):
        origin = {
            "ip": "203.0.113.5",
            "version": "IPv4",
            "city": "Manila",
            "country": "Philippines",
            "latitude": 14.5995,
            "longitude": 120.9842,
            "asn": "AS9299",
            "org": "PLDT",
        }
        mapped = [
            {
                "ip": "8.8.8.8",
                "version": "IPv4",
                "city": "Mountain View",
                "country": "United States",
                "latitude": 37.386,
                "longitude": -122.0838,
                "asn": "AS15169",
                "org": "Google LLC",
                "latency_ms": 34.2,
                "reachable": True,
            },
            {
                "ip": "2001:4860:4860::8888",
                "version": "IPv6",
                "city": "Mountain View",
                "country": "United States",
                "latitude": 37.386,
                "longitude": -122.0838,
                "asn": "AS15169",
                "org": "Google LLC",
                "latency_ms": 38.5,
                "reachable": True,
            },
        ]
        netconf_devs = [
            {
                "hostname": "DEVASC-CSR1000v-EDGE01",
                "host": "sandbox-iosxe-latest-1.cisco.com",
                "mode": "simulator",
                "interfaces": [{"name": "GigabitEthernet1"}],
            }
        ]
        graph = build_topology_graph(origin, mapped, netconf_devs)
        self.assertEqual(graph["summary"]["total_nodes"], 4)
        self.assertEqual(graph["summary"]["total_edges"], 3)
        self.assertEqual(graph["summary"]["ipv4_targets"], 1)
        self.assertEqual(graph["summary"]["ipv6_targets"], 1)
        self.assertEqual(graph["summary"]["unique_asns"], 1)


if __name__ == "__main__":
    unittest.main()
