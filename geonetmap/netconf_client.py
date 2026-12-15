"""
NETCONF Network Programmability & YANG XML Parser Module.
Author: Gadiel Melliang (NETCONF & Network Programmability Specialist)

Implements RFC 6241 (NETCONF) over RFC 6242 (SSH subsystem on TCP/830) using
`ncclient` and parses YANG 1.1 (RFC 7950) / `ietf-interfaces` (RFC 8343) /
`ietf-ip` (RFC 8344) / `Cisco-IOS-XE-native` XML responses via `lxml.etree`.

Supports:
  1. Live NETCONF over SSH connections to Cisco IOS XE / DevNet Always-On
     Sandbox devices.
  2. Standards-compliant Built-in YANG XML Lab Simulator mode that exercises
     the exact same RFC 8343 XML parser when external sandbox devices are
     unreachable during offline or classroom demonstrations.
"""

import ipaddress
from typing import Any, Dict, List, Optional

from lxml import etree

from geonetmap.config import Config, get_config

# XML Namespaces per IETF RFC 8343, RFC 8344, and Cisco IOS XE YANG models
NS_IETF_IF = "urn:ietf:params:xml:ns:yang:ietf-interfaces"
NS_IETF_IP = "urn:ietf:params:xml:ns:yang:ietf-ip"
NS_IOS_XE = "http://cisco.com/ns/yang/Cisco-IOS-XE-native"

NETCONF_INTERFACES_FILTER = """
<filter xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
  <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces"/>
  <interfaces-state xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces"/>
</filter>
""".strip()

# Realistic RFC 8343 + RFC 8344 + Cisco IOS XE XML RPC-Reply used in Lab Mode
SANDBOX_SIM_RPC_REPLY = """<?xml version="1.0" encoding="UTF-8"?>
<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="101">
  <data>
    <native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native">
      <hostname>DEVASC-CSR1000v-EDGE01</hostname>
    </native>
    <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
      <interface>
        <name>GigabitEthernet1</name>
        <description>WAN Uplink - Public Transit Gateway</description>
        <type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">ianaift:ethernetCsmacd</type>
        <enabled>true</enabled>
        <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>8.8.8.8</ip>
            <netmask>255.255.255.0</netmask>
          </address>
        </ipv4>
        <ipv6 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>2001:4860:4860::8888</ip>
            <prefix-length>64</prefix-length>
          </address>
        </ipv6>
      </interface>
      <interface>
        <name>GigabitEthernet2</name>
        <description>Peering Link - Cloudflare Edge</description>
        <type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">ianaift:ethernetCsmacd</type>
        <enabled>true</enabled>
        <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>1.1.1.1</ip>
            <netmask>255.255.255.0</netmask>
          </address>
        </ipv4>
        <ipv6 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>2606:4700:4700::1111</ip>
            <prefix-length>64</prefix-length>
          </address>
        </ipv6>
      </interface>
      <interface>
        <name>GigabitEthernet3</name>
        <description>Campus Internal Management LAN (RFC 1918)</description>
        <type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">ianaift:ethernetCsmacd</type>
        <enabled>true</enabled>
        <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>10.10.20.48</ip>
            <netmask>255.255.255.0</netmask>
          </address>
        </ipv4>
      </interface>
      <interface>
        <name>Loopback0</name>
        <description>OSPF / BGP Router ID &amp; OpenDNS Monitor</description>
        <type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">ianaift:softwareLoopback</type>
        <enabled>true</enabled>
        <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>208.67.222.222</ip>
            <netmask>255.255.255.255</netmask>
          </address>
        </ipv4>
      </interface>
      <interface>
        <name>GigabitEthernet4</name>
        <description>Standby DR Link (Administratively Down)</description>
        <type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">ianaift:ethernetCsmacd</type>
        <enabled>false</enabled>
        <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
          <address>
            <ip>192.168.100.1</ip>
            <netmask>255.255.255.0</netmask>
          </address>
        </ipv4>
      </interface>
    </interfaces>
  </data>
</rpc-reply>
"""


def _netmask_to_prefix(mask_str: str) -> Optional[int]:
    """Convert dotted-quad IPv4 netmask (e.g. 255.255.255.0) to CIDR prefix."""
    try:
        return ipaddress.IPv4Network(f"0.0.0.0/{mask_str.strip()}").prefixlen
    except ValueError:
        return None


def parse_ietf_interfaces_xml(xml_payload: str) -> Dict[str, Any]:
    """
    Parse a NETCONF RFC 6241 `<rpc-reply>` containing `ietf-interfaces`
    (RFC 8343) and `ietf-ip` (RFC 8344) YANG XML data into structured Python dicts.
    """
    if isinstance(xml_payload, str):
        raw_bytes = xml_payload.encode("utf-8")
    else:
        raw_bytes = xml_payload

    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=False)
    root = etree.fromstring(raw_bytes, parser=parser)

    ns = {
        "if": NS_IETF_IF,
        "ip": NS_IETF_IP,
        "ios": NS_IOS_XE,
    }

    hostname_el = root.find(".//ios:hostname", namespaces=ns)
    hostname = hostname_el.text.strip() if hostname_el is not None and hostname_el.text else "NETCONF-Device"

    interfaces: List[Dict[str, Any]] = []
    public_ips: List[str] = []

    for iface_el in root.findall(".//if:interfaces/if:interface", namespaces=ns):
        name = _text(iface_el.find("if:name", namespaces=ns))
        description = _text(iface_el.find("if:description", namespaces=ns))
        iface_type = _text(iface_el.find("if:type", namespaces=ns))
        enabled_str = _text(iface_el.find("if:enabled", namespaces=ns)).lower()
        enabled = enabled_str != "false"

        ipv4_list: List[str] = []
        for addr_el in iface_el.findall("ip:ipv4/ip:address", namespaces=ns):
            ip_val = _text(addr_el.find("ip:ip", namespaces=ns))
            netmask_val = _text(addr_el.find("ip:netmask", namespaces=ns))
            prefix_val = _text(addr_el.find("ip:prefix-length", namespaces=ns))
            if not ip_val:
                continue
            prefix = prefix_val or (
                str(_netmask_to_prefix(netmask_val)) if netmask_val else ""
            )
            cidr = f"{ip_val}/{prefix}" if prefix else ip_val
            ipv4_list.append(cidr)
            if _is_public_ip(ip_val):
                public_ips.append(ip_val)

        ipv6_list: List[str] = []
        for addr_el in iface_el.findall("ip:ipv6/ip:address", namespaces=ns):
            ip_val = _text(addr_el.find("ip:ip", namespaces=ns))
            prefix_val = _text(addr_el.find("ip:prefix-length", namespaces=ns))
            if not ip_val:
                continue
            cidr = f"{ip_val}/{prefix_val}" if prefix_val else ip_val
            ipv6_list.append(cidr)
            if _is_public_ip(ip_val):
                public_ips.append(ip_val)

        interfaces.append(
            {
                "name": name,
                "description": description or "No description",
                "type": iface_type.split(":")[-1] if iface_type else "unknown",
                "enabled": enabled,
                "status": "UP" if enabled else "ADMIN-DOWN",
                "ipv4": ipv4_list,
                "ipv6": ipv6_list,
            }
        )

    up_count = sum(1 for item in interfaces if item["enabled"])
    return {
        "hostname": hostname,
        "yang_models": [
            "ietf-interfaces@2018-02-20 (RFC 8343)",
            "ietf-ip@2018-02-22 (RFC 8344)",
            "Cisco-IOS-XE-native",
        ],
        "interfaces": interfaces,
        "total_interfaces": len(interfaces),
        "interfaces_up": up_count,
        "interfaces_down": len(interfaces) - up_count,
        "public_ips_discovered": list(dict.fromkeys(public_ips)),
        "raw_xml": xml_payload if isinstance(xml_payload, str) else xml_payload.decode("utf-8"),
    }


class NetconfInspector:
    """NETCONF over SSH client (`ncclient`) with built-in YANG XML Lab mode."""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()

    def inspect_device(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        mode: str = "auto",
    ) -> Dict[str, Any]:
        """
        Retrieve and parse running interface configurations using NETCONF.

        Args:
            mode: "live" (force real ncclient SSH connection),
                  "simulator" (built-in RFC 8343 YANG XML RPC simulator),
                  "auto" (use live if credentials are supplied, else simulator).
        """
        target_host = (host or self.config.netconf_host).strip()
        target_port = int(port or self.config.netconf_port)
        target_user = (username or self.config.netconf_username).strip()
        target_pass = password if password is not None else self.config.netconf_password

        if mode == "simulator" or (mode == "auto" and not target_pass):
            parsed = parse_ietf_interfaces_xml(SANDBOX_SIM_RPC_REPLY)
            parsed["host"] = target_host
            parsed["port"] = target_port
            parsed["mode"] = "simulator"
            parsed["transport"] = "RFC 6241 YANG XML Simulator (Offline Lab)"
            return parsed

        # Live NETCONF over SSH via ncclient
        from ncclient import manager  # Lazy import keeps startup light

        with manager.connect(
            host=target_host,
            port=target_port,
            username=target_user,
            password=target_pass,
            hostkey_verify=False,
            device_params={"name": self.config.netconf_device_params},
            timeout=self.config.netconf_timeout,
            allow_agent=False,
            look_for_keys=False,
        ) as m:
            rpc_reply = m.get_config(
                source="running", filter=NETCONF_INTERFACES_FILTER
            )
            xml_str = rpc_reply.xml
            parsed = parse_ietf_interfaces_xml(xml_str)
            parsed["host"] = target_host
            parsed["port"] = target_port
            parsed["mode"] = "live"
            parsed["transport"] = f"NETCONF over SSH (TCP/{target_port})"
            parsed["session_id"] = str(m.session_id)
            parsed["capabilities_count"] = len(list(m.server_capabilities))
            return parsed


def _text(element: Optional[etree._Element]) -> str:
    if element is None or element.text is None:
        return ""
    return element.text.strip()


def _is_public_ip(ip_str: str) -> bool:
    try:
        obj = ipaddress.ip_address(ip_str.strip())
        return obj.is_global
    except ValueError:
        return False
