"""
Cisco Webex Teams Messaging REST API Integration (HTTPS).
Author: Gadiel Melliang (NETCONF & Network Programmability Specialist)

Posts structured Markdown summaries of IP geolocation lookups, NETCONF device
audits, and Jenkins CI/CD build results to a configured Webex Teams space via
`POST https://webexapis.com/v1/messages` with OAuth2 Bearer authentication.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

from geonetmap.config import Config, get_config


def format_geolocation_markdown(record: Dict[str, Any]) -> str:
    """Build a concise Webex Teams Markdown alert for an IP geolocation result."""
    ip = record.get("ip", "N/A")
    ver = record.get("version", "IPv4")
    city = record.get("city", "Unknown")
    region = record.get("region", "Unknown")
    country = record.get("country", "Unknown")
    asn = record.get("asn", "Unknown")
    org = record.get("org", "Unknown")
    lat = record.get("latitude")
    lon = record.get("longitude")
    latency = record.get("latency_ms")
    provider = record.get("provider", "ipapi.co")
    coords = f"`{lat}, {lon}`" if lat is not None and lon is not None else "N/A"
    lat_str = f"{latency} ms" if latency is not None else "Filtered/N/A"

    return (
        f"### 🌍 GeoNetMap IP Geolocation Report\n"
        f"- **Target IP:** `{ip}` (**{ver}**)\n"
        f"- **Location:** {city}, {region}, {country}\n"
        f"- **Coordinates:** {coords}\n"
        f"- **ASN / Organization:** `{asn}` — {org}\n"
        f"- **TCP Latency:** {lat_str} | **API Source:** `{provider}`\n"
        f"- **Timestamp (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )


def format_netconf_markdown(device_data: Dict[str, Any]) -> str:
    """Build a Webex Teams Markdown summary for a NETCONF device inspection."""
    hostname = device_data.get("hostname", "Unknown")
    host = device_data.get("host", "N/A")
    mode = device_data.get("mode", "simulator").upper()
    total = device_data.get("total_interfaces", 0)
    up = device_data.get("interfaces_up", 0)
    down = device_data.get("interfaces_down", 0)
    pub_ips: List[str] = device_data.get("public_ips_discovered", [])
    pub_summary = ", ".join(f"`{ip}`" for ip in pub_ips) if pub_ips else "None"

    return (
        f"### 🔌 GeoNetMap NETCONF Device Audit (`{hostname}`)\n"
        f"- **Device Host:** `{host}` (**Mode:** {mode})\n"
        f"- **Interfaces:** **{total}** total ({up} UP / {down} ADMIN-DOWN)\n"
        f"- **Public IPs Mapped:** {pub_summary}\n"
        f"- **YANG Model:** `ietf-interfaces` (RFC 8343) / `ietf-ip` (RFC 8344)"
    )


def format_cicd_markdown(
    status: str,
    branch: str = "main",
    commit: str = "HEAD",
    build_number: str = "1",
    summary: str = "Automated pytest + flake8 verification complete.",
) -> str:
    """Build a Webex Teams Markdown status card for Jenkins CI/CD builds."""
    icon = "✅" if status.upper() == "SUCCESS" else "❌"
    return (
        f"### {icon} GeoNetMap Jenkins CI/CD Pipeline — **{status.upper()}**\n"
        f"- **Build #:** `{build_number}` | **Branch:** `{branch}`\n"
        f"- **Commit:** `{commit}`\n"
        f"- **Summary:** {summary}\n"
        f"- **Timestamp (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )


class WebexNotifier:
    """HTTPS REST client for Cisco Webex Teams `/v1/messages`."""

    def __init__(
        self,
        config: Optional[Config] = None,
        session: Optional[requests.Session] = None,
    ):
        self.config = config or get_config()
        self.session = session or requests.Session()

    def send_markdown(
        self,
        markdown_text: str,
        room_id: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Dispatch a Markdown message to a Webex Teams room over HTTPS.

        When credentials are not yet configured, returns a structured `dry_run`
        preview object containing the exact endpoint and JSON payload so users
        can verify formatting safely prior to live deployment.
        """
        token = (access_token or self.config.webex_access_token).strip()
        target_room = (room_id or self.config.webex_room_id).strip()

        payload = {
            "roomId": target_room or "<SET_WEBEX_ROOM_ID_IN_ENV>",
            "markdown": markdown_text,
        }

        if not token or not target_room:
            return {
                "sent": False,
                "mode": "dry_run",
                "endpoint": self.config.webex_api_url,
                "status_code": 200,
                "message": (
                    "Webex credentials not configured in .env. "
                    "Showing live HTTPS request preview."
                ),
                "payload": payload,
            }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        resp = self.session.post(
            self.config.webex_api_url,
            headers=headers,
            json=payload,
            timeout=self.config.http_timeout,
            verify=True,
        )
        resp.raise_for_status()
        body = resp.json()
        return {
            "sent": True,
            "mode": "live",
            "endpoint": self.config.webex_api_url,
            "status_code": resp.status_code,
            "message_id": body.get("id", ""),
            "created": body.get("created", ""),
            "room_id": body.get("roomId", target_room),
            "payload": payload,
        }
