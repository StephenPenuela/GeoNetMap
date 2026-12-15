# GeoNetMap — Agile/Scrum Product Backlog

**Course:** IT26210 – System Integration and Architecture (DEVASC)  
**Product Goal:** Deliver a production-ready dual-stack IPv4/IPv6 Geolocation & Network Mapping dashboard integrating HTTPS REST APIs, RFC 6241 NETCONF/YANG programmability, Webex Teams notifications, and automated Jenkins CI/CD testing.  
**Scrum Leader:** Stephen Penuela  
**Agile Recorder:** Lemuel Bariuad  

| ID | User Story | Assignee | Story Points | Sprint | Status |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **US-01** | As a network engineer, I want the system to detect my local public IPv4 and IPv6 addresses over HTTPS via `ipify.org` so I can verify dual-stack connectivity. | Zander Fajardo | 3 | Sprint 1 | Done |
| **US-02** | As an engineer, I want to geolocate single or batch IPv4/IPv6 targets via `ipapi.co` with automatic failover to `ipinfo.io`/`ipwho.is` and TTL caching so lookups never fail on HTTP 429 rate limits. | Zander Fajardo | 5 | Sprint 1 | Done |
| **US-03** | As an operator, I want a clean interactive web dashboard plotting geolocated endpoints on a dark Leaflet world map with color-coded IPv4/IPv6 markers and distance lines. | Zander Fajardo | 5 | Sprint 2 | Done |
| **US-04** | As an architect, I want a logical SVG Network Topology Graph showing local gateway, mapped endpoints, TCP RTT latencies, ASN distribution, and NETCONF routers. | Stephen Penuela | 5 | Sprint 2 | Done |
| **US-05** | As a network administrator, I want an RFC 4632 / IPv6 CIDR Subnet Analyzer that calculates masks, usable host ranges, scope, and public geolocation. | Stephen Penuela | 3 | Sprint 2 | Done |
| **US-06** | As an automation engineer, I want to query a Cisco IOS XE router via NETCONF over SSH (`ncclient`, RFC 6241) using `ietf-interfaces` YANG XML (RFC 8343) and automatically map its public uplink IPs. | Gadiel Melliang | 8 | Sprint 3 | Done |
| **US-07** | As a presenter, I want a built-in RFC 8343 YANG XML Lab Simulator mode so NETCONF XML parsing can be demonstrated offline if Cisco DevNet Sandbox is unreachable. | Gadiel Melliang | 3 | Sprint 3 | Done |
| **US-08** | As a team member, I want GeoNetMap to dispatch formatted Markdown reports (IP lookups, NETCONF audits, CI builds) to a Webex Teams space over HTTPS (`webexapis.com/v1/messages`). | Gadiel Melliang | 5 | Sprint 3 | Done |
| **US-09** | As a QA engineer, I want an automated Python `unittest`/`pytest` test suite mocking HTTPS & NETCONF responses with >85% coverage and `flake8` PEP 8 validation. | Lemuel Bariuad | 5 | Sprint 4 | Done |
| **US-10** | As a DevOps engineer, I want a Declarative `Jenkinsfile` CI/CD pipeline triggered by GitHub pushes that runs lint + tests + JUnit reports and posts build status to Webex Teams. | Lemuel Bariuad | 5 | Sprint 4 | Done |
| **US-11** | As a privacy-conscious presenter, I want a "Privacy Mask" toggle in the UI and CLI to obfuscate local host octets/hextets during live screen recordings. | Stephen Penuela | 2 | Sprint 4 | Done |
| **US-12** | *(Future Backlog)* Integrate BGP/RPKI route-origin validation and real-time multi-hop traceroute visualization. | Unassigned | 8 | Backlog | Backlog |
| **US-13** | *(Future Backlog)* Add OAuth2/RBAC enterprise authentication and PostgreSQL/TimescaleDB telemetry retention. | Unassigned | 8 | Backlog | Backlog |
| **US-14** | *(Future Backlog)* Add RESTCONF (RFC 8040) and gNMI streaming telemetry collectors alongside NETCONF. | Unassigned | 5 | Backlog | Backlog |

**Total Completed Velocity:** 49 Story Points across 4 Sprints (100% of MVP Scope Delivered).
