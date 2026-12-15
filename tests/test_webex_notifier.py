"""
Unit Tests for Cisco Webex Teams Messaging REST API Notifier.
Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
"""

import unittest
from unittest.mock import MagicMock

from geonetmap.config import Config
from geonetmap.webex_notifier import (
    WebexNotifier,
    format_cicd_markdown,
    format_geolocation_markdown,
    format_netconf_markdown,
)


class TestWebexNotifier(unittest.TestCase):
    """Validates Webex Teams Markdown formatting, dry-run, and HTTPS dispatch."""

    def test_format_markdown_helpers(self):
        geo_md = format_geolocation_markdown(
            {
                "ip": "8.8.8.8",
                "version": "IPv4",
                "city": "Mountain View",
                "region": "California",
                "country": "United States",
                "asn": "AS15169",
                "org": "Google LLC",
                "latitude": 37.386,
                "longitude": -122.0838,
                "latency_ms": 22.5,
                "provider": "ipapi.co",
            }
        )
        self.assertIn("8.8.8.8", geo_md)
        self.assertIn("AS15169", geo_md)

        nc_md = format_netconf_markdown(
            {
                "hostname": "DEVASC-CSR1000v-EDGE01",
                "host": "sandbox-iosxe-latest-1.cisco.com",
                "mode": "simulator",
                "total_interfaces": 5,
                "interfaces_up": 4,
                "interfaces_down": 1,
                "public_ips_discovered": ["8.8.8.8"],
            }
        )
        self.assertIn("DEVASC-CSR1000v-EDGE01", nc_md)
        self.assertIn("4 UP", nc_md)

        ci_md = format_cicd_markdown("SUCCESS", branch="main", commit="a1b2c3d")
        self.assertIn("SUCCESS", ci_md)
        self.assertIn("a1b2c3d", ci_md)

    def test_dry_run_without_credentials(self):
        cfg = Config(webex_access_token="", webex_room_id="")
        notifier = WebexNotifier(config=cfg)
        res = notifier.send_markdown("Hello **DEVASC**")
        self.assertFalse(res["sent"])
        self.assertEqual(res["mode"], "dry_run")
        self.assertEqual(res["payload"]["markdown"], "Hello **DEVASC**")

    def test_live_https_post_with_bearer_header(self):
        cfg = Config(
            webex_access_token="secret-token-123",
            webex_room_id="Y2lzY29zcGFyazovL3VzL1JPT00vdemo",
        )
        mock_session = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "id": "msg-001",
            "roomId": cfg.webex_room_id,
            "created": "2026-12-16T00:00:00.000Z",
        }
        mock_session.post.return_value = mock_resp

        notifier = WebexNotifier(config=cfg, session=mock_session)
        res = notifier.send_markdown("Build **PASSED**")
        self.assertTrue(res["sent"])
        self.assertEqual(res["mode"], "live")
        self.assertEqual(res["message_id"], "msg-001")

        _, kwargs = mock_session.post.call_args
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer secret-token-123")
        self.assertTrue(kwargs["verify"])


if __name__ == "__main__":
    unittest.main()
