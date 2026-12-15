"""
IP Geolocation & Dual-Stack (IPv4/IPv6) REST API Client.
Author: Zander Fajardo (Lead Python & Geolocation API Developer)

Integrates HTTPS REST APIs:
  - ipify.org (api.ipify.org & api64.ipify.org) for dual-stack IPv4/IPv6 discovery
  - ipapi.co (primary geolocation JSON API over HTTPS)
  - ipinfo.io (secondary failover geolocation API over HTTPS)
  - ipwho.is (tertiary failover geolocation API over HTTPS)

Includes TTL response caching to prevent HTTP 429 rate-limit exhaustion and
strict IPv4/IPv6 validation via Python's standard `ipaddress` module.
"""

import ipaddress
import socket
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from geonetmap.config import Config, get_config


def validate_ip(address: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Validate an IPv4 or IPv6 address string.

    Returns:
        (is_valid, version_str ["IPv4"|"IPv6"], normalized_ip)
    """
    cleaned = address.strip()
    try:
        ip_obj = ipaddress.ip_address(cleaned)
        version = f"IPv{ip_obj.version}"
        return True, version, str(ip_obj)
    except ValueError:
        return False, None, None


def classify_ip_scope(address: str) -> str:
    """Classify an IPv4/IPv6 address into its IETF addressing scope."""
    ip_obj = ipaddress.ip_address(address.strip())
    if ip_obj.is_loopback:
        return "Loopback"
    if ip_obj.is_link_local:
        return "Link-Local"
    if ip_obj.is_multicast:
        return "Multicast"
    if ip_obj.is_unspecified:
        return "Unspecified"
    if ip_obj.is_private:
        return "Private (RFC 1918 / ULA)"
    if ip_obj.is_reserved:
        return "Reserved"
    return "Public Global Unicast"


def mask_ip(address: str) -> str:
    """Mask the host portion of an IPv4 or IPv6 address for safe screen sharing."""
    try:
        ip_obj = ipaddress.ip_address(address.strip())
    except ValueError:
        return address

    if ip_obj.version == 4:
        parts = str(ip_obj).split(".")
        return f"{parts[0]}.{parts[1]}.xxx.xxx"

    exploded = ip_obj.exploded.split(":")
    return f"{exploded[0]}:{exploded[1]}:{exploded[2]}:xxxx:xxxx:xxxx:xxxx:xxxx"


def resolve_target(target: str) -> List[Dict[str, str]]:
    """
    Resolve an IP address or domain name into a list of normalized IP entries
    supporting both IPv4 (A) and IPv6 (AAAA) DNS records.
    """
    cleaned = target.strip()
    is_valid, version, normalized = validate_ip(cleaned)
    if is_valid and version and normalized:
        return [{"ip": normalized, "version": version, "query": cleaned}]

    resolved: List[Dict[str, str]] = []
    seen = set()
    try:
        infos = socket.getaddrinfo(cleaned, None, proto=socket.IPPROTO_TCP)
        for family, _, _, _, sockaddr in infos:
            ip_str = sockaddr[0]
            if ip_str in seen:
                continue
            seen.add(ip_str)
            ver = "IPv6" if family == socket.AF_INET6 else "IPv4"
            resolved.append({"ip": ip_str, "version": ver, "query": cleaned})
    except socket.gaierror as exc:
        raise ValueError(f"Unable to resolve target '{cleaned}': {exc}") from exc

    return resolved


class GeolocationClient:
    """Resilient HTTPS REST API client for dual-stack IPv4/IPv6 geolocation."""

    USER_AGENT = "GeoNetMap/1.0 (IT26210-DEVASC-Capstone)"

    def __init__(
        self,
        config: Optional[Config] = None,
        session: Optional[requests.Session] = None,
    ):
        self.config = config or get_config()
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.USER_AGENT,
                "Accept": "application/json",
            }
        )
        self._cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}

    def _get_cached(self, key: str) -> Optional[Dict[str, Any]]:
        entry = self._cache.get(key)
        if not entry:
            return None
        cached_at, data = entry
        if (time.time() - cached_at) <= self.config.cache_ttl_seconds:
            result = dict(data)
            result["cached"] = True
            return result
        del self._cache[key]
        return None

    def _set_cache(self, key: str, value: Dict[str, Any]) -> None:
        self._cache[key] = (time.time(), dict(value))

    def get_public_ips(self) -> Dict[str, Optional[str]]:
        """
        Retrieve the local host's public IPv4 and IPv6 addresses over HTTPS
        using ipify dual-stack REST endpoints.
        """
        ipv4: Optional[str] = None
        ipv6: Optional[str] = None
        errors: Dict[str, str] = {}

        # 1. Explicit IPv4 lookup
        try:
            resp = self.session.get(
                self.config.ipify_v4_url,
                timeout=self.config.http_timeout,
                verify=True,
            )
            resp.raise_for_status()
            candidate = resp.json().get("ip", "")
            ok, ver, norm = validate_ip(candidate)
            if ok and ver == "IPv4":
                ipv4 = norm
        except Exception as exc:
            errors["ipv4"] = str(exc)

        # 2. Dual-stack / IPv6-preferring lookup (api64.ipify.org)
        try:
            resp64 = self.session.get(
                self.config.ipify_v6_url,
                timeout=self.config.http_timeout,
                verify=True,
            )
            resp64.raise_for_status()
            candidate64 = resp64.json().get("ip", "")
            ok, ver, norm = validate_ip(candidate64)
            if ok and ver == "IPv6":
                ipv6 = norm
            elif ok and ver == "IPv4" and not ipv4:
                ipv4 = norm
        except Exception as exc:
            errors["ipv6"] = str(exc)

        return {
            "ipv4": ipv4,
            "ipv6": ipv6,
            "dual_stack": bool(ipv4 and ipv6),
            "errors": errors,
        }

    def lookup_ip(self, ip_address: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        Retrieve geographical & network metadata for a given IPv4 or IPv6 address
        using HTTPS REST APIs with automatic multi-provider failover.
        """
        is_valid, version, normalized = validate_ip(ip_address)
        if not is_valid or not version or not normalized:
            raise ValueError(f"Invalid IPv4/IPv6 address: '{ip_address}'")

        scope = classify_ip_scope(normalized)
        if scope != "Public Global Unicast":
            return {
                "ip": normalized,
                "version": version,
                "scope": scope,
                "city": "Local / Non-Routable",
                "region": scope,
                "country": "Private / Reserved Space",
                "country_code": "--",
                "postal": "",
                "latitude": None,
                "longitude": None,
                "timezone": "UTC",
                "asn": "N/A",
                "org": f"IETF {scope} Address",
                "network": normalized,
                "provider": "local-rfc-classifier",
                "cached": False,
                "is_public": False,
            }

        if use_cache:
            cached = self._get_cached(normalized)
            if cached:
                return cached

        provider_errors: List[str] = []
        providers = [
            ("ipapi.co", self._query_ipapi),
            ("ipinfo.io", self._query_ipinfo),
            ("ipwho.is", self._query_ipwhois),
        ]

        for provider_name, query_fn in providers:
            try:
                result = query_fn(normalized, version)
                result["scope"] = scope
                result["is_public"] = True
                result["cached"] = False
                self._set_cache(normalized, result)
                return result
            except Exception as exc:
                provider_errors.append(f"{provider_name}: {exc}")

        raise RuntimeError(
            f"All geolocation providers failed for {normalized}: "
            + "; ".join(provider_errors)
        )

    def _query_ipapi(self, ip: str, version: str) -> Dict[str, Any]:
        """Primary HTTPS REST API: https://ipapi.co/{ip}/json/"""
        url = f"{self.config.ipapi_base_url.rstrip('/')}/{ip}/json/"
        resp = self.session.get(
            url, timeout=self.config.http_timeout, verify=True
        )
        if resp.status_code == 429:
            raise RuntimeError("Rate limit exceeded (HTTP 429)")
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise RuntimeError(data.get("reason", "ipapi.co error"))

        return {
            "ip": data.get("ip", ip),
            "version": data.get("version", version),
            "city": data.get("city") or "Unknown",
            "region": data.get("region") or "Unknown",
            "country": data.get("country_name") or data.get("country") or "Unknown",
            "country_code": data.get("country_code") or "",
            "postal": data.get("postal") or "",
            "latitude": _safe_float(data.get("latitude")),
            "longitude": _safe_float(data.get("longitude")),
            "timezone": data.get("timezone") or "UTC",
            "utc_offset": data.get("utc_offset") or "",
            "asn": data.get("asn") or "Unknown",
            "org": data.get("org") or "Unknown Organization",
            "network": data.get("network") or ip,
            "currency": data.get("currency") or "",
            "provider": "ipapi.co",
        }

    def _query_ipinfo(self, ip: str, version: str) -> Dict[str, Any]:
        """Secondary HTTPS failover REST API: https://ipinfo.io/{ip}/json"""
        url = f"{self.config.ipinfo_base_url.rstrip('/')}/{ip}/json"
        params = {}
        if self.config.ipinfo_token:
            params["token"] = self.config.ipinfo_token

        resp = self.session.get(
            url, params=params, timeout=self.config.http_timeout, verify=True
        )
        if resp.status_code == 429:
            raise RuntimeError("Rate limit exceeded (HTTP 429)")
        resp.raise_for_status()
        data = resp.json()
        if data.get("bogon"):
            raise RuntimeError("Bogon / non-routable IP")

        lat, lon = None, None
        loc = data.get("loc", "")
        if "," in loc:
            lat_s, lon_s = loc.split(",", 1)
            lat, lon = _safe_float(lat_s), _safe_float(lon_s)

        org_raw = data.get("org") or "Unknown Organization"
        asn = "Unknown"
        org_name = org_raw
        if org_raw.startswith("AS") and " " in org_raw:
            asn, org_name = org_raw.split(" ", 1)

        return {
            "ip": data.get("ip", ip),
            "version": version,
            "city": data.get("city") or "Unknown",
            "region": data.get("region") or "Unknown",
            "country": data.get("country") or "Unknown",
            "country_code": data.get("country") or "",
            "postal": data.get("postal") or "",
            "latitude": lat,
            "longitude": lon,
            "timezone": data.get("timezone") or "UTC",
            "utc_offset": "",
            "asn": asn,
            "org": org_name,
            "network": ip,
            "currency": "",
            "provider": "ipinfo.io",
        }

    def _query_ipwhois(self, ip: str, version: str) -> Dict[str, Any]:
        """Tertiary HTTPS failover REST API: https://ipwho.is/{ip}"""
        url = f"{self.config.ipwhois_base_url.rstrip('/')}/{ip}"
        resp = self.session.get(
            url, timeout=self.config.http_timeout, verify=True
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success", False):
            raise RuntimeError(data.get("message", "ipwho.is lookup failed"))

        conn = data.get("connection") or {}
        tz = data.get("timezone") or {}
        asn_num = conn.get("asn")
        asn_str = f"AS{asn_num}" if asn_num else "Unknown"

        return {
            "ip": data.get("ip", ip),
            "version": version,
            "city": data.get("city") or "Unknown",
            "region": data.get("region") or "Unknown",
            "country": data.get("country") or "Unknown",
            "country_code": data.get("country_code") or "",
            "postal": data.get("postal") or "",
            "latitude": _safe_float(data.get("latitude")),
            "longitude": _safe_float(data.get("longitude")),
            "timezone": tz.get("id") or "UTC",
            "utc_offset": tz.get("utc") or "",
            "asn": asn_str,
            "org": conn.get("org") or conn.get("isp") or "Unknown Organization",
            "network": ip,
            "currency": "",
            "provider": "ipwho.is",
        }

    def lookup_dual_stack_self(self, mask: bool = False) -> Dict[str, Any]:
        """
        Discover the local host's public IPv4 & IPv6 addresses and return
        combined geolocation metadata for both stacks.
        """
        ips = self.get_public_ips()
        v4_geo = self.lookup_ip(ips["ipv4"]) if ips.get("ipv4") else None
        v6_geo = self.lookup_ip(ips["ipv6"]) if ips.get("ipv6") else None

        if mask:
            if v4_geo:
                v4_geo = dict(v4_geo)
                v4_geo["ip"] = mask_ip(v4_geo["ip"])
                v4_geo["masked"] = True
            if v6_geo:
                v6_geo = dict(v6_geo)
                v6_geo["ip"] = mask_ip(v6_geo["ip"])
                v6_geo["masked"] = True

        return {
            "ipv4": v4_geo,
            "ipv6": v6_geo,
            "dual_stack": ips["dual_stack"],
            "errors": ips["errors"],
        }


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None
