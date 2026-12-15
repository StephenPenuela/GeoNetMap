"""
Flask REST API & Dashboard Integration Tests.
Author: Lemuel Bariuad (QA / Testing Engineer & CI/CD Specialist)
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from geonetmap.app import create_app
from geonetmap.config import Config
from geonetmap.database import HistoryDatabase
from geonetmap.geolocation import GeolocationClient
from geonetmap.netconf_client import NetconfInspector
from geonetmap.webex_notifier import WebexNotifier


class TestFlaskApiRoutes(unittest.TestCase):
    """End-to-end integration tests for GeoNetMap Flask REST endpoints."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        db_file = str(Path(self.tmp_dir.name) / "test.db")
        self.cfg = Config(db_path=db_file, webex_access_token="", webex_room_id="")

        self.mock_geo = MagicMock(spec=GeolocationClient)
        self.mock_geo.lookup_dual_stack_self.return_value = {
            "ipv4": {
                "ip": "203.0.113.10",
                "version": "IPv4",
                "city": "Manila",
                "region": "Metro Manila",
                "country": "Philippines",
                "latitude": 14.5995,
                "longitude": 120.9842,
                "asn": "AS9299",
                "org": "PLDT",
                "provider": "ipapi.co",
                "is_public": True,
            },
            "ipv6": None,
            "dual_stack": False,
            "errors": {},
        }
        self.mock_geo.lookup_ip.return_value = {
            "ip": "8.8.8.8",
            "version": "IPv4",
            "city": "Mountain View",
            "region": "California",
            "country": "United States",
            "country_code": "US",
            "latitude": 37.386,
            "longitude": -122.0838,
            "timezone": "America/Los_Angeles",
            "asn": "AS15169",
            "org": "Google LLC",
            "provider": "ipapi.co",
            "is_public": True,
            "cached": False,
        }

        self.app = create_app(
            config=self.cfg,
            geo_client=self.mock_geo,
            netconf_inspector=NetconfInspector(self.cfg),
            webex_notifier=WebexNotifier(self.cfg),
            history_db=HistoryDatabase(db_file),
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_index_and_health_endpoints(self):
        resp_ui = self.client.get("/")
        self.assertEqual(resp_ui.status_code, 200)
        self.assertIn(b"GeoNetMap", resp_ui.data)

        resp_health = self.client.get("/api/health")
        self.assertEqual(resp_health.status_code, 200)
        data = resp_health.get_json()
        self.assertEqual(data["status"], "healthy")

    def test_my_ip_and_lookup_and_topology(self):
        r_my = self.client.get("/api/my-ip")
        self.assertEqual(r_my.status_code, 200)
        self.assertTrue(r_my.get_json()["ok"])

        with patch("geonetmap.app.probe_tcp_latency") as m_probe, patch(
            "geonetmap.app.reverse_dns", return_value="dns.google"
        ):
            m_probe.return_value = {"reachable": True, "latency_ms": 21.4, "port": 443}
            r_lookup = self.client.post(
                "/api/lookup", json={"targets": "8.8.8.8", "probe": True}
            )
            self.assertEqual(r_lookup.status_code, 200)
            payload = r_lookup.get_json()
            self.assertEqual(payload["count"], 1)
            self.assertEqual(payload["results"][0]["hostname"], "dns.google")

        r_topo = self.client.get("/api/topology")
        self.assertEqual(r_topo.status_code, 200)
        topo = r_topo.get_json()["topology"]
        self.assertEqual(topo["summary"]["ipv4_targets"], 1)

    def test_cidr_and_netconf_and_webex_routes(self):
        r_cidr = self.client.post(
            "/api/cidr", json={"cidr": "192.168.50.0/24", "geolocate": False}
        )
        self.assertEqual(r_cidr.status_code, 200)
        self.assertEqual(r_cidr.get_json()["analysis"]["usable_hosts"], 254)

        r_nc = self.client.post(
            "/api/netconf/inspect",
            json={"mode": "simulator", "map_public_ips": False},
        )
        self.assertEqual(r_nc.status_code, 200)
        self.assertEqual(r_nc.get_json()["device"]["interfaces_up"], 4)

        r_wx = self.client.post(
            "/api/webex/notify", json={"markdown": "Test **GeoNetMap** alert"}
        )
        self.assertEqual(r_wx.status_code, 200)
        self.assertEqual(r_wx.get_json()["webex"]["mode"], "dry_run")

    def test_lookup_validation_error(self):
        r_empty = self.client.post("/api/lookup", json={"targets": ""})
        self.assertEqual(r_empty.status_code, 400)

    def test_history_list_and_clear(self):
        r_list = self.client.get("/api/history")
        self.assertEqual(r_list.status_code, 200)
        r_del = self.client.delete("/api/history")
        self.assertEqual(r_del.status_code, 200)
        self.assertTrue(r_del.get_json()["ok"])


if __name__ == "__main__":
    unittest.main()
