"""
Unit Tests for Dual-Stack IPv4/IPv6 Geolocation Client.
Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
"""

import unittest
from unittest.mock import MagicMock

from geonetmap.config import Config
from geonetmap.geolocation import (
    GeolocationClient,
    classify_ip_scope,
    mask_ip,
    validate_ip,
)


def _mock_response(status_code=200, json_data=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    if status_code >= 400:
        resp.raise_for_status.side_effect = RuntimeError(f"HTTP {status_code}")
    else:
        resp.raise_for_status.return_value = None
    return resp


class TestGeolocationModule(unittest.TestCase):
    """Validates IPv4/IPv6 parsing, HTTPS REST failover, and caching."""

    def setUp(self):
        self.cfg = Config(db_path=":memory:", cache_ttl_seconds=60)
        self.mock_session = MagicMock()
        self.mock_session.headers = {}
        self.client = GeolocationClient(config=self.cfg, session=self.mock_session)

    def test_validate_ipv4_and_ipv6(self):
        ok4, ver4, norm4 = validate_ip("8.8.8.8")
        self.assertTrue(ok4)
        self.assertEqual(ver4, "IPv4")
        self.assertEqual(norm4, "8.8.8.8")

        ok6, ver6, norm6 = validate_ip("2001:4860:4860:0000:0000:0000:0000:8888")
        self.assertTrue(ok6)
        self.assertEqual(ver6, "IPv6")
        self.assertEqual(norm6, "2001:4860:4860::8888")

        bad, ver_bad, _ = validate_ip("999.999.1.1")
        self.assertFalse(bad)
        self.assertIsNone(ver_bad)

    def test_classify_ip_scopes(self):
        self.assertEqual(classify_ip_scope("8.8.8.8"), "Public Global Unicast")
        self.assertEqual(classify_ip_scope("192.168.1.10"), "Private (RFC 1918 / ULA)")
        self.assertEqual(classify_ip_scope("127.0.0.1"), "Loopback")
        self.assertEqual(classify_ip_scope("::1"), "Loopback")
        self.assertEqual(classify_ip_scope("fe80::1"), "Link-Local")

    def test_mask_ip_privacy(self):
        self.assertEqual(mask_ip("203.0.113.74"), "203.0.xxx.xxx")
        masked_v6 = mask_ip("2001:4860:4860::8888")
        self.assertTrue(masked_v6.startswith("2001:4860:4860:"))
        self.assertIn("xxxx", masked_v6)

    def test_private_ip_skips_external_api(self):
        res = self.client.lookup_ip("10.10.20.48")
        self.assertFalse(res["is_public"])
        self.assertEqual(res["provider"], "local-rfc-classifier")
        self.mock_session.get.assert_not_called()

    def test_primary_ipapi_lookup_and_cache(self):
        self.mock_session.get.return_value = _mock_response(
            200,
            {
                "ip": "8.8.8.8",
                "version": "IPv4",
                "city": "Mountain View",
                "region": "California",
                "country_name": "United States",
                "country_code": "US",
                "latitude": 37.386,
                "longitude": -122.0838,
                "timezone": "America/Los_Angeles",
                "asn": "AS15169",
                "org": "Google LLC",
            },
        )
        first = self.client.lookup_ip("8.8.8.8")
        self.assertEqual(first["provider"], "ipapi.co")
        self.assertEqual(first["city"], "Mountain View")
        self.assertFalse(first["cached"])

        # Second call hits TTL cache without another HTTP request
        second = self.client.lookup_ip("8.8.8.8")
        self.assertTrue(second["cached"])
        self.assertEqual(self.mock_session.get.call_count, 1)

    def test_failover_from_ipapi_429_to_ipinfo(self):
        self.mock_session.get.side_effect = [
            _mock_response(429, {"error": True, "reason": "RateLimited"}),
            _mock_response(
                200,
                {
                    "ip": "1.1.1.1",
                    "city": "Sydney",
                    "region": "New South Wales",
                    "country": "AU",
                    "loc": "-33.8688,151.2093",
                    "org": "AS13335 Cloudflare, Inc.",
                    "timezone": "Australia/Sydney",
                },
            ),
        ]
        res = self.client.lookup_ip("1.1.1.1", use_cache=False)
        self.assertEqual(res["provider"], "ipinfo.io")
        self.assertEqual(res["asn"], "AS13335")
        self.assertEqual(res["org"], "Cloudflare, Inc.")
        self.assertAlmostEqual(res["latitude"], -33.8688)

    def test_dual_stack_public_ip_discovery(self):
        self.mock_session.get.side_effect = [
            _mock_response(200, {"ip": "203.0.113.10"}),
            _mock_response(200, {"ip": "2001:db8:abcd::1"}),
        ]
        res = self.client.get_public_ips()
        self.assertEqual(res["ipv4"], "203.0.113.10")
        self.assertEqual(res["ipv6"], "2001:db8:abcd::1")
        self.assertTrue(res["dual_stack"])

    def test_invalid_ip_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.client.lookup_ip("not-an-ip")

    def test_tertiary_failover_to_ipwhois(self):
        self.mock_session.get.side_effect = [
            _mock_response(429, {"error": True}),
            _mock_response(429, {"error": True}),
            _mock_response(
                200,
                {
                    "success": True,
                    "ip": "9.9.9.9",
                    "city": "Berkeley",
                    "region": "California",
                    "country": "United States",
                    "country_code": "US",
                    "latitude": 37.8715,
                    "longitude": -122.2730,
                    "connection": {"asn": 19281, "org": "Quad9"},
                    "timezone": {"id": "America/Los_Angeles", "utc": "-08:00"},
                },
            ),
        ]
        res = self.client.lookup_ip("9.9.9.9", use_cache=False)
        self.assertEqual(res["provider"], "ipwho.is")
        self.assertEqual(res["asn"], "AS19281")
        self.assertEqual(res["org"], "Quad9")

    def test_dual_stack_self_with_privacy_mask(self):
        self.mock_session.get.side_effect = [
            _mock_response(200, {"ip": "203.0.113.55"}),
            _mock_response(200, {"ip": "2001:db8:1234::99"}),
            _mock_response(
                200,
                {
                    "ip": "203.0.113.55",
                    "version": "IPv4",
                    "city": "Manila",
                    "region": "NCR",
                    "country_name": "Philippines",
                    "latitude": 14.5995,
                    "longitude": 120.9842,
                    "asn": "AS9299",
                    "org": "PLDT",
                },
            ),
        ]
        # 2001:db8:: is reserved documentation space so it uses local classifier
        data = self.client.lookup_dual_stack_self(mask=True)
        self.assertTrue(data["dual_stack"])
        self.assertEqual(data["ipv4"]["ip"], "203.0.xxx.xxx")
        self.assertTrue(data["ipv4"]["masked"])
        self.assertIn("xxxx", data["ipv6"]["ip"])


if __name__ == "__main__":
    unittest.main()
