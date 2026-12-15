# GeoNetMap — IP Geolocation & Network Mapper

> **IT26210 – System Integration and Architecture (Cisco DEVASC) Capstone Project**  
> A dual-stack (IPv4 & IPv6) IP geolocation, CIDR subnet analysis, network topology mapping, RFC 6241 NETCONF/YANG programmability, and Cisco Webex Teams alerting platform backed by an automated Jenkins CI/CD testing pipeline.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-06b6d4)
![NETCONF](https://img.shields.io/badge/NETCONF-RFC%206241%20%7C%20YANG%201.1-f59e0b)
![CI/CD](https://img.shields.io/badge/CI%2FCD-Jenkins%20%2B%20GitHub%20Actions-10b981)
![Tests](https://img.shields.io/badge/Tests-pytest%20%2B%20unittest-8b5cf6)

---

## Project Overview

**GeoNetMap** solves the operational gap faced by network engineers who manually cross-reference public IPv4/IPv6 addresses, CIDR prefixes, ASN ownership, router interface configurations, and team incident notifications across disconnected tools. Built using Agile/Scrum and core Cisco DevNet practices, GeoNetMap unifies:

1. **Dual-Stack IPv4 & IPv6 Discovery over HTTPS:** Retrieves the local host's public IPv4 (`api.ipify.org`) and IPv6 (`api64.ipify.org`) addresses and resolves external hostnames to both `A` and `AAAA` records.
2. **Resilient Multi-Provider Geolocation Engine:** Queries **`ipapi.co`** over HTTPS with automatic failover to **`ipinfo.io`** and **`ipwho.is`**, backed by a 300-second TTL cache to mitigate HTTP `429` rate limits and RFC 1918/loopback local classification.
3. **Interactive NOC Web Dashboard & Rich CLI:** Plots geolocated IPv4 (cyan) and IPv6 (violet) targets on an interactive **Leaflet.js** dark world map, builds a live **SVG Network Topology Graph** with TCP RTT latency and Haversine distances, and includes an **RFC 4632 / IPv6 CIDR Subnet Analyzer**.
4. **NETCONF (RFC 6241) & YANG (RFC 8343) Programmability:** Uses `ncclient` over SSH (`TCP/830`) and `lxml` XML parsing to extract `ietf-interfaces` and `ietf-ip` configurations from Cisco IOS XE routers—automatically geolocating and plotting public router uplinks—plus a built-in **YANG XML Lab Simulator** for offline demonstrations.
5. **Cisco Webex Teams REST Integration:** Dispatches formatted Markdown geolocation reports, NETCONF device audits, and Jenkins CI/CD build results via HTTPS `POST https://webexapis.com/v1/messages` (with safe Dry-Run Preview mode when unconfigured).
6. **Automated Testing & Jenkins CI/CD Pipeline:** Full Python `unittest`/`pytest` suite, PEP 8 `flake8` static linting, declarative **`Jenkinsfile`** triggered by GitHub webhooks, and a mirrored GitHub Actions workflow.

---

## Team Proponents & Agile/Scrum Roles

| Proponent | Agile / Technical Role | Core Modules Owned |
| :--- | :--- | :--- |
| **Stephen Penuela** | **Scrum Leader & Backend / Systems Architect** | `geonetmap/app.py`, `geonetmap/network_mapper.py`, `geonetmap/database.py`, GitHub repo governance & PR merges |
| **Zander Fajardo** | **Lead Python & Geolocation API Developer** | `geonetmap/geolocation.py`, `geonetmap/templates/index.html`, `geonetmap/static/js/dashboard.js` |
| **Gadiel Melliang** | **NETCONF & Network Programmability Specialist** | `geonetmap/netconf_client.py`, `geonetmap/webex_notifier.py`, RFC 8343 YANG XML parsing & Webex REST integration |
| **Lemuel Bariuad** | **QA / Testing Engineer, CI/CD Specialist & Agile Recorder** | `tests/*`, `Jenkinsfile`, `.github/workflows/ci.yml`, `cli.py`, `docs/agile/*` sprint minutes & backlog tracking |

---

## Architecture & Repository Structure

```text
GeoNetMap/
├── geonetmap/
│   ├── app.py                # Flask REST API & Web Dashboard server
│   ├── config.py             # Environment (.env) configuration loader
│   ├── database.py           # SQLite lookup history persistence
│   ├── geolocation.py        # Dual-stack IPv4/IPv6 HTTPS REST API client + failover + cache
│   ├── network_mapper.py     # CIDR analyzer, TCP RTT prober, Haversine & topology engine
│   ├── netconf_client.py     # RFC 6241 ncclient SSH + RFC 8343 YANG XML parser + simulator
│   ├── webex_notifier.py     # Cisco Webex Teams HTTPS Messaging REST client
│   ├── templates/index.html  # Interactive NOC Web Dashboard (Leaflet + SVG Topology)
│   └── static/               # CSS styling & Dashboard JavaScript controller
├── tests/                    # Automated Python unittest/pytest test suite
├── docs/agile/               # Product backlog, sprint logs & Kanban board
├── .github/workflows/ci.yml  # GitHub Actions CI pipeline
├── Jenkinsfile               # Declarative Jenkins CI/CD pipeline + Webex notifications
├── cli.py                    # Rich-formatted CLI mode & Jenkins Webex hook
├── run.py                    # Application entrypoint
├── Dockerfile & docker-compose.yml
└── requirements.txt
```

---

## Quick Start

### 1. Clone & Set Up Python Virtual Environment

```bash
git clone https://github.com/StephenPenuela/GeoNetMap.git
cd GeoNetMap
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables (Optional for Live Webex / NETCONF)

```bash
cp .env.example .env
# Edit .env to add WEBEX_ACCESS_TOKEN, WEBEX_ROOM_ID, and NETCONF_PASSWORD if desired.
# Without credentials, GeoNetMap runs with full live IPv4/IPv6 geolocation,
# built-in RFC 8343 YANG XML Lab Simulator, and Webex Dry-Run Preview Mode.
```

### 3. Launch the Interactive Web Dashboard

```bash
python run.py
# Open http://127.0.0.1:5050 in your browser
```

### 4. Use the Rich Command-Line Interface (CLI)

```bash
python cli.py myip --mask
python cli.py lookup 8.8.8.8 2001:4860:4860::8888 1.1.1.1
python cli.py cidr 192.168.10.0/24
python cli.py netconf --mode simulator
```

---

## Running Automated Tests & Linting

```bash
flake8 geonetmap tests cli.py run.py
pytest -v --cov=geonetmap --cov-report=term-missing
```

---

## REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Application health, Webex/NETCONF configuration state, and stored record count |
| `GET` | `/api/my-ip?mask=0` | Detect local public IPv4 & IPv6 addresses and geolocate both stacks |
| `POST` | `/api/lookup` | Batch geolocate IPv4, IPv6, or hostnames with optional TCP latency probing |
| `POST` | `/api/cidr` | Analyze IPv4/IPv6 CIDR prefix bounds, usable hosts, scope, and geolocation |
| `GET` | `/api/topology` | Generate logical network topology JSON (`nodes`, `edges`, `summary`) |
| `POST` | `/api/netconf/inspect` | Pull & parse RFC 8343 `ietf-interfaces` XML via live `ncclient` SSH or simulator |
| `POST` | `/api/webex/notify` | Dispatch formatted Markdown alert to Webex Teams (or dry-run HTTPS preview) |

---

## Jenkins CI/CD Pipeline

The root [`Jenkinsfile`](./Jenkinsfile) defines a 5-stage Declarative Pipeline:
1. **Checkout SCM** — Pulls latest commit from GitHub on push/webhook.
2. **Environment Setup** — Builds a clean `.jenkins-venv` and installs `requirements.txt`.
3. **Static Code Quality** — Enforces PEP 8 compliance with `flake8`.
4. **Automated Unit & Integration Tests** — Runs `pytest` with JUnit XML and coverage reports.
5. **Build & Smoke Verification** — Verifies Flask app factory, CIDR engine, and NETCONF YANG parser.
6. **Post Actions** — Automatically notifies the team's Webex Teams space via `cli.py webex-ci` on `SUCCESS` or `FAILURE`.

---

## License

Developed for academic evaluation under **IT26210 – System Integration and Architecture (DEVASC)**.
