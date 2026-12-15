"""
Configuration management for GeoNetMap.
Loads runtime settings from environment variables or a local .env file.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Config:
    """Application configuration loaded from environment variables."""

    app_name: str = "GeoNetMap"
    host: str = os.getenv("GEONETMAP_HOST", "127.0.0.1")
    port: int = int(os.getenv("GEONETMAP_PORT", "5050"))
    debug: bool = os.getenv("GEONETMAP_DEBUG", "false").lower() == "true"
    secret_key: str = os.getenv("FLASK_SECRET_KEY", "geonetmap-devasc-local-key")

    # Database & Caching
    db_path: str = os.getenv(
        "GEONETMAP_DB_PATH", str(BASE_DIR / "geonetmap_history.db")
    )
    cache_ttl_seconds: int = int(os.getenv("GEONETMAP_CACHE_TTL", "300"))
    http_timeout: float = float(os.getenv("GEONETMAP_HTTP_TIMEOUT", "8.0"))

    # External Geolocation REST APIs (HTTPS)
    ipify_v4_url: str = os.getenv(
        "IPIFY_V4_URL", "https://api.ipify.org?format=json"
    )
    ipify_v6_url: str = os.getenv(
        "IPIFY_V6_URL", "https://api64.ipify.org?format=json"
    )
    ipapi_base_url: str = os.getenv("IPAPI_BASE_URL", "https://ipapi.co")
    ipinfo_base_url: str = os.getenv("IPINFO_BASE_URL", "https://ipinfo.io")
    ipinfo_token: str = os.getenv("IPINFO_TOKEN", "")
    ipwhois_base_url: str = os.getenv("IPWHOIS_BASE_URL", "https://ipwho.is")

    # Webex Teams REST API (HTTPS)
    webex_api_url: str = os.getenv(
        "WEBEX_API_URL", "https://webexapis.com/v1/messages"
    )
    webex_access_token: str = os.getenv("WEBEX_ACCESS_TOKEN", "")
    webex_room_id: str = os.getenv("WEBEX_ROOM_ID", "")

    # NETCONF over SSH (RFC 6241 / RFC 6242) - defaults to Cisco DevNet Sandbox
    netconf_host: str = os.getenv(
        "NETCONF_HOST", "sandbox-iosxe-latest-1.cisco.com"
    )
    netconf_port: int = int(os.getenv("NETCONF_PORT", "830"))
    netconf_username: str = os.getenv("NETCONF_USERNAME", "developer")
    netconf_password: str = os.getenv("NETCONF_PASSWORD", "")
    netconf_device_params: str = os.getenv("NETCONF_DEVICE_PARAMS", "iosxe")
    netconf_timeout: int = int(os.getenv("NETCONF_TIMEOUT", "15"))

    @property
    def webex_configured(self) -> bool:
        return bool(self.webex_access_token.strip() and self.webex_room_id.strip())

    @property
    def netconf_configured(self) -> bool:
        return bool(
            self.netconf_host.strip()
            and self.netconf_username.strip()
            and self.netconf_password.strip()
        )


def get_config() -> Config:
    """Return a freshly loaded Config instance."""
    load_dotenv(BASE_DIR / ".env", override=True)
    return Config(
        host=os.getenv("GEONETMAP_HOST", "127.0.0.1"),
        port=int(os.getenv("GEONETMAP_PORT", "5050")),
        debug=os.getenv("GEONETMAP_DEBUG", "false").lower() == "true",
        secret_key=os.getenv("FLASK_SECRET_KEY", "geonetmap-devasc-local-key"),
        db_path=os.getenv(
            "GEONETMAP_DB_PATH", str(BASE_DIR / "geonetmap_history.db")
        ),
        cache_ttl_seconds=int(os.getenv("GEONETMAP_CACHE_TTL", "300")),
        http_timeout=float(os.getenv("GEONETMAP_HTTP_TIMEOUT", "8.0")),
        ipify_v4_url=os.getenv("IPIFY_V4_URL", "https://api.ipify.org?format=json"),
        ipify_v6_url=os.getenv("IPIFY_V6_URL", "https://api64.ipify.org?format=json"),
        ipapi_base_url=os.getenv("IPAPI_BASE_URL", "https://ipapi.co"),
        ipinfo_base_url=os.getenv("IPINFO_BASE_URL", "https://ipinfo.io"),
        ipinfo_token=os.getenv("IPINFO_TOKEN", ""),
        ipwhois_base_url=os.getenv("IPWHOIS_BASE_URL", "https://ipwho.is"),
        webex_api_url=os.getenv("WEBEX_API_URL", "https://webexapis.com/v1/messages"),
        webex_access_token=os.getenv("WEBEX_ACCESS_TOKEN", ""),
        webex_room_id=os.getenv("WEBEX_ROOM_ID", ""),
        netconf_host=os.getenv("NETCONF_HOST", "sandbox-iosxe-latest-1.cisco.com"),
        netconf_port=int(os.getenv("NETCONF_PORT", "830")),
        netconf_username=os.getenv("NETCONF_USERNAME", "developer"),
        netconf_password=os.getenv("NETCONF_PASSWORD", ""),
        netconf_device_params=os.getenv("NETCONF_DEVICE_PARAMS", "iosxe"),
        netconf_timeout=int(os.getenv("NETCONF_TIMEOUT", "15")),
    )
