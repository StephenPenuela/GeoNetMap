# GeoNetMap — Sprint Logs & Scrum Ceremony Minutes

**Recorded by:** Lemuel Bariuad (Agile Recorder)  
**Facilitated by:** Stephen Penuela (Scrum Leader)  
**Primary Communication Channel:** Cisco Webex Teams Space (`IT26210 — GeoNetMap Capstone`)  

---

## Sprint 1: Architecture, Repo Setup & Dual-Stack Geolocation Core (8 Story Points)
- **Sprint Goal:** Initialize GitHub repo with `main`/`develop` branching, implement dual-stack IPv4/IPv6 discovery and resilient HTTPS geolocation client.
- **Completed:** `US-01`, `US-02`
- **Key Decisions:**
  - Adopted GitFlow-lite branching: `main` (protected production release), `develop` (integration), and `feature/<owner>-<module>` branches.
  - Selected `ipapi.co` as primary HTTPS REST API with `ipinfo.io` and `ipwho.is` failover after encountering HTTP `429 Too Many Requests` during rapid testing.
  - Introduced 300-second in-memory TTL cache to drastically cut redundant API calls.

## Sprint 2: Interactive Dashboard, World Map, CIDR Analyzer & Topology Engine (13 Story Points)
- **Sprint Goal:** Build Flask REST backend, SQLite lookup persistence, Leaflet dark world map, SVG network topology graph, and CIDR subnet analyzer.
- **Completed:** `US-03`, `US-04`, `US-05`
- **Obstacle & Resolution (Merge Conflict):**
  - During Sprint 2 integration, Stephen (`feature/stephen-topology-api`) and Zander (`feature/zander-leaflet-ui`) simultaneously modified `geonetmap/static/js/dashboard.js` and `geonetmap/app.py` around the `/api/topology` JSON contract.
  - **Resolution:** Stephen convened a 15-minute Webex Huddle, reconciled both branches locally against `develop` via `git merge develop`, standardized the JSON schema (`nodes`, `edges`, `summary`), verified with API unit tests, and merged cleanly via GitHub Pull Request #4.

## Sprint 3: NETCONF/YANG Programmability & Webex Teams Alerting (16 Story Points)
- **Sprint Goal:** Integrate RFC 6241 NETCONF over SSH (`ncclient`), parse `ietf-interfaces` (RFC 8343) XML with `lxml`, and dispatch Markdown alerts to Webex Teams over HTTPS.
- **Completed:** `US-06`, `US-07`, `US-08`
- **Obstacle & Resolution (Sandbox Availability):**
  - During testing, Cisco DevNet's shared Always-On IOS XE sandbox occasionally experienced high load or reset windows.
  - **Resolution:** Gadiel engineered a standards-compliant RFC 8343 YANG XML Lab Simulator mode that feeds authentic `ietf-interfaces`/`ietf-ip`/`Cisco-IOS-XE-native` `<rpc-reply>` XML through the exact same `parse_ietf_interfaces_xml()` function, allowing seamless switching between Live SSH and Lab Simulator modes.

## Sprint 4: Automated Testing, Jenkins CI/CD Pipeline, CLI & Documentation (12 Story Points)
- **Sprint Goal:** Achieve comprehensive unit/integration test coverage, wire `Jenkinsfile` + GitHub Actions CI + Webex build notifications, add Privacy Mask mode, and finalize documentation.
- **Completed:** `US-09`, `US-10`, `US-11`
- **Sprint Retrospective Takeaways:**
  - *What went well:* Modular Python architecture let all 4 team members develop concurrently with minimal blocking; Webex Teams stand-ups kept daily blockers visible.
  - *What we improved:* Enforced `flake8` linting and `pytest` checks before every Pull Request merge so `main` remained green throughout release hardening.
