"""
Flask Web Dashboard & REST API Server for GeoNetMap.
Author: Stephen Penuela (Scrum Leader & Backend / Systems Architect)

Exposes JSON REST endpoints over HTTP/HTTPS for:
  - Dual-stack public IPv4/IPv6 discovery
  - Single & batch IP/hostname geolocation + TCP latency probing
  - IPv4/IPv6 CIDR subnet analysis
  - Interactive Network Topology Graph generation
  - RFC 6241 NETCONF / YANG interface inspection
  - Cisco Webex Teams Markdown notifications
"""

from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, render_template, request

from geonetmap import __version__
from geonetmap.config import Config, get_config
from geonetmap.database import HistoryDatabase
from geonetmap.geolocation import GeolocationClient, resolve_target
from geonetmap.netconf_client import NetconfInspector
from geonetmap.network_mapper import (
    analyze_cidr,
    build_topology_graph,
    probe_tcp_latency,
    reverse_dns,
)
from geonetmap.webex_notifier import (
    WebexNotifier,
    format_geolocation_markdown,
    format_netconf_markdown,
)


def create_app(
    config: Optional[Config] = None,
    geo_client: Optional[GeolocationClient] = None,
    netconf_inspector: Optional[NetconfInspector] = None,
    webex_notifier: Optional[WebexNotifier] = None,
    history_db: Optional[HistoryDatabase] = None,
) -> Flask:
    """Application factory supporting dependency injection for unit tests."""
    cfg = config or get_config()
    app = Flask(__name__)
    app.config["SECRET_KEY"] = cfg.secret_key

    geo = geo_client or GeolocationClient(cfg)
    netconf = netconf_inspector or NetconfInspector(cfg)
    webex = webex_notifier or WebexNotifier(cfg)
    db = history_db or HistoryDatabase(cfg.db_path)

    # Store last inspected NETCONF device in memory for topology integration
    state: Dict[str, Any] = {"netconf_devices": [], "origin": None}

    @app.route("/")
    def index():
        return render_template(
            "index.html",
            version=__version__,
            webex_configured=cfg.webex_configured,
            netconf_host=cfg.netconf_host,
        )

    @app.route("/api/health", methods=["GET"])
    def api_health():
        return jsonify(
            {
                "status": "healthy",
                "application": cfg.app_name,
                "version": __version__,
                "webex_configured": cfg.webex_configured,
                "netconf_configured": cfg.netconf_configured,
                "stored_lookups": db.count_lookups(),
            }
        )

    @app.route("/api/my-ip", methods=["GET"])
    def api_my_ip():
        mask = request.args.get("mask", "0").lower() in ("1", "true", "yes")
        try:
            result = geo.lookup_dual_stack_self(mask=mask)
            origin_candidate = result.get("ipv4") or result.get("ipv6")
            if origin_candidate:
                state["origin"] = origin_candidate
            return jsonify({"ok": True, **result})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 502

    @app.route("/api/lookup", methods=["POST"])
    def api_lookup():
        body = request.get_json(silent=True) or {}
        raw_targets = body.get("targets") or body.get("target") or ""
        enable_probe = bool(body.get("probe", True))

        if isinstance(raw_targets, str):
            target_list = [
                t.strip()
                for t in raw_targets.replace("\n", ",").split(",")
                if t.strip()
            ]
        elif isinstance(raw_targets, list):
            target_list = [str(t).strip() for t in raw_targets if str(t).strip()]
        else:
            return jsonify({"ok": False, "error": "Invalid 'targets' input"}), 400

        if not target_list:
            return (
                jsonify(
                    {"ok": False, "error": "Provide at least one IPv4, IPv6, or hostname."}
                ),
                400,
            )

        if len(target_list) > 15:
            return (
                jsonify(
                    {"ok": False, "error": "Maximum 15 targets per batch lookup."}
                ),
                400,
            )

        results: List[Dict[str, Any]] = []
        errors: List[Dict[str, str]] = []

        for raw in target_list:
            try:
                resolved = resolve_target(raw)
                for entry in resolved:
                    geo_data = geo.lookup_ip(entry["ip"])
                    geo_data["query"] = entry["query"]
                    geo_data["hostname"] = (
                        reverse_dns(entry["ip"]) if geo_data.get("is_public") else ""
                    )
                    if enable_probe and geo_data.get("is_public"):
                        probe = probe_tcp_latency(entry["ip"])
                        geo_data["reachable"] = probe["reachable"]
                        geo_data["latency_ms"] = probe["latency_ms"]
                        geo_data["probe_port"] = probe["port"]
                    else:
                        geo_data["reachable"] = not geo_data.get("is_public", True)
                        geo_data["latency_ms"] = None
                        geo_data["probe_port"] = None

                    row_id = db.save_lookup(geo_data)
                    geo_data["id"] = row_id
                    results.append(geo_data)
            except Exception as exc:
                errors.append({"target": raw, "error": str(exc)})

        status_code = 200 if results else 400
        return (
            jsonify(
                {
                    "ok": bool(results),
                    "count": len(results),
                    "results": results,
                    "errors": errors,
                }
            ),
            status_code,
        )

    @app.route("/api/cidr", methods=["POST"])
    def api_cidr():
        body = request.get_json(silent=True) or {}
        cidr_input = (body.get("cidr") or "").strip()
        geolocate_network = bool(body.get("geolocate", True))

        if not cidr_input:
            return jsonify({"ok": False, "error": "CIDR notation is required."}), 400

        try:
            analysis = analyze_cidr(cidr_input)
            if geolocate_network and analysis.get("is_global"):
                sample_ip = analysis["sample_hosts"][0]
                analysis["geolocation"] = geo.lookup_ip(sample_ip)
            else:
                analysis["geolocation"] = None
            return jsonify({"ok": True, "analysis": analysis})
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 502

    @app.route("/api/topology", methods=["GET"])
    def api_topology():
        mapped = db.get_unique_mapped_nodes(limit=25)
        graph = build_topology_graph(
            origin=state.get("origin"),
            mapped_nodes=mapped,
            netconf_devices=state.get("netconf_devices", []),
        )
        return jsonify({"ok": True, "topology": graph})

    @app.route("/api/history", methods=["GET"])
    def api_history():
        limit = min(int(request.args.get("limit", "30")), 100)
        return jsonify({"ok": True, "items": db.get_recent_lookups(limit=limit)})

    @app.route("/api/history", methods=["DELETE"])
    def api_clear_history():
        deleted = db.clear_history()
        return jsonify({"ok": True, "deleted": deleted})

    @app.route("/api/netconf/inspect", methods=["POST"])
    def api_netconf_inspect():
        body = request.get_json(silent=True) or {}
        host = body.get("host") or cfg.netconf_host
        port = body.get("port") or cfg.netconf_port
        username = body.get("username") or cfg.netconf_username
        password = body.get("password")
        mode = body.get("mode", "auto")
        map_public_ips = bool(body.get("map_public_ips", True))

        try:
            device = netconf.inspect_device(
                host=host,
                port=port,
                username=username,
                password=password,
                mode=mode,
            )
            mapped_ips: List[Dict[str, Any]] = []
            if map_public_ips:
                for pub_ip in device.get("public_ips_discovered", []):
                    try:
                        geo_rec = geo.lookup_ip(pub_ip)
                        geo_rec["query"] = f"NETCONF:{device['hostname']}"
                        geo_rec["hostname"] = reverse_dns(pub_ip)
                        probe = probe_tcp_latency(pub_ip)
                        geo_rec["reachable"] = probe["reachable"]
                        geo_rec["latency_ms"] = probe["latency_ms"]
                        db.save_lookup(geo_rec)
                        mapped_ips.append(geo_rec)
                    except Exception:
                        continue

            device["mapped_public_ips"] = mapped_ips
            # Replace existing entry for same hostname
            state["netconf_devices"] = [
                d
                for d in state["netconf_devices"]
                if d.get("hostname") != device.get("hostname")
            ] + [device]
            return jsonify({"ok": True, "device": device})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 502

    @app.route("/api/webex/notify", methods=["POST"])
    def api_webex_notify():
        body = request.get_json(silent=True) or {}
        alert_type = body.get("type", "geolocation")
        custom_markdown = body.get("markdown", "").strip()

        if custom_markdown:
            markdown = custom_markdown
        elif alert_type == "netconf" and body.get("device"):
            markdown = format_netconf_markdown(body["device"])
        elif body.get("record"):
            markdown = format_geolocation_markdown(body["record"])
        else:
            recent = db.get_recent_lookups(limit=1)
            if not recent:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "error": "No lookup data available to send to Webex.",
                        }
                    ),
                    400,
                )
            markdown = format_geolocation_markdown(recent[0])

        try:
            result = webex.send_markdown(
                markdown_text=markdown,
                room_id=body.get("room_id"),
                access_token=body.get("access_token"),
            )
            return jsonify({"ok": True, "webex": result})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 502

    return app
