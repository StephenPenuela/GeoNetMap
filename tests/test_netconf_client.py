"""
Unit Tests for RFC 6241 NETCONF & RFC 8343 YANG XML Parser.
Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
"""

import unittest

from geonetmap.config import Config
from geonetmap.netconf_client import (
    SANDBOX_SIM_RPC_REPLY,
    NetconfInspector,
    parse_ietf_interfaces_xml,
)


class TestNetconfClient(unittest.TestCase):
    """Validates YANG ietf-interfaces/ietf-ip XML parsing and simulator mode."""

    def test_parse_ietf_interfaces_xml(self):
        parsed = parse_ietf_interfaces_xml(SANDBOX_SIM_RPC_REPLY)
        self.assertEqual(parsed["hostname"], "DEVASC-CSR1000v-EDGE01")
        self.assertEqual(parsed["total_interfaces"], 5)
        self.assertEqual(parsed["interfaces_up"], 4)
        self.assertEqual(parsed["interfaces_down"], 1)

        # Verify public IPv4 & IPv6 extraction excludes RFC 1918 addresses
        pub = parsed["public_ips_discovered"]
        self.assertIn("8.8.8.8", pub)
        self.assertIn("2001:4860:4860::8888", pub)
        self.assertIn("1.1.1.1", pub)
        self.assertNotIn("10.10.20.48", pub)
        self.assertNotIn("192.168.100.1", pub)

        gi1 = parsed["interfaces"][0]
        self.assertEqual(gi1["name"], "GigabitEthernet1")
        self.assertEqual(gi1["status"], "UP")
        self.assertIn("8.8.8.8/24", gi1["ipv4"])
        self.assertIn("2001:4860:4860::8888/64", gi1["ipv6"])

    def test_simulator_mode_returns_structured_device(self):
        inspector = NetconfInspector(Config(netconf_password=""))
        device = inspector.inspect_device(mode="simulator")
        self.assertEqual(device["mode"], "simulator")
        self.assertEqual(device["hostname"], "DEVASC-CSR1000v-EDGE01")
        self.assertGreaterEqual(len(device["interfaces"]), 5)


if __name__ == "__main__":
    unittest.main()
