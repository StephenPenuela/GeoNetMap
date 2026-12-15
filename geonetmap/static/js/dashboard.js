/* GeoNetMap Interactive Dashboard Controller
 * Authors: Zander Fajardo (Map/UI) & Stephen Penuela (Topology/API Integration)
 */

const state = {
  map: null,
  markersLayer: null,
  linesLayer: null,
  origin: null,
  history: [],
  lastNetconfDevice: null,
};

document.addEventListener("DOMContentLoaded", () => {
  initMap();
  initTabs();
  bindEvents();
  refreshHealth();
  loadHistoryAndTopology();
});

function initMap() {
  state.map = L.map("worldMap", {
    center: [22, 18],
    zoom: 2,
    minZoom: 2,
    worldCopyJump: true,
  });

  L.tileLayer(
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }
  ).addTo(state.map);

  state.linesLayer = L.layerGroup().addTo(state.map);
  state.markersLayer = L.layerGroup().addTo(state.map);
}

function initTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const targetId = btn.dataset.tab;
      document.getElementById(targetId).classList.add("active");
      if (targetId === "mapTab" && state.map) {
        setTimeout(() => state.map.invalidateSize(), 60);
      }
      if (targetId === "topologyTab") {
        refreshTopology();
      }
    });
  });
}

function bindEvents() {
  document.getElementById("btnDetectSelf").addEventListener("click", detectSelfIps);
  document.getElementById("privacyMaskToggle").addEventListener("change", () => {
    if (state.origin) detectSelfIps();
  });

  document.getElementById("lookupForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await runLookup();
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("targetInput").value = btn.dataset.preset;
      runLookup();
    });
  });

  document.getElementById("cidrForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await runCidrAnalysis();
  });

  document.querySelectorAll(".cidr-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("cidrInput").value = btn.dataset.cidr;
      runCidrAnalysis();
    });
  });

  document.getElementById("netconfForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await runNetconfInspect();
  });

  document.getElementById("btnSendNetconfWebex").addEventListener("click", async () => {
    if (!state.lastNetconfDevice) return;
    await dispatchWebex({ type: "netconf", device: state.lastNetconfDevice });
  });

  document.getElementById("btnSendLatestWebex").addEventListener("click", async () => {
    await dispatchWebex({ type: "geolocation" });
  });

  document.getElementById("btnRefreshTopology").addEventListener("click", refreshTopology);

  document.getElementById("btnClearHistory").addEventListener("click", async () => {
    await fetch("/api/history", { method: "DELETE" });
    state.history = [];
    renderHistoryTable();
    refreshTopology();
  });
}

async function refreshHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const badge = document.getElementById("healthBadge");
    badge.textContent = `API ${data.status.toUpperCase()} • ${data.stored_lookups} records`;
  } catch (err) {
    document.getElementById("healthBadge").textContent = "API Offline";
  }
}

async function detectSelfIps() {
  const btn = document.getElementById("btnDetectSelf");
  const mask = document.getElementById("privacyMaskToggle").checked ? "1" : "0";
  btn.disabled = true;
  btn.textContent = "Detecting...";
  try {
    const res = await fetch(`/api/my-ip?mask=${mask}`);
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "Detection failed");

    renderStackCard("v4", data.ipv4);
    renderStackCard("v6", data.ipv6);

    const kpi = document.getElementById("kpiDualStack");
    if (data.dual_stack) {
      kpi.textContent = "IPv4 + IPv6";
      kpi.style.color = "#34d399";
    } else if (data.ipv4) {
      kpi.textContent = "IPv4 Only";
      kpi.style.color = "#38bdf8";
    } else {
      kpi.textContent = "Offline";
    }

    state.origin = data.ipv4 || data.ipv6 || null;
    refreshTopology();
  } catch (err) {
    showFeedback(`Dual-stack detection error: ${err.message}`, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Detect My IPv4 & IPv6";
  }
}

function renderStackCard(prefix, rec) {
  if (!rec) {
    document.getElementById(`${prefix}Ip`).textContent = "Not Detected";
    document.getElementById(`${prefix}Location`).textContent = "--";
    document.getElementById(`${prefix}Coords`).textContent = "--";
    document.getElementById(`${prefix}Org`).textContent = "--";
    document.getElementById(`${prefix}Tz`).textContent = "--";
    document.getElementById(`${prefix}Provider`).textContent = "--";
    return;
  }
  document.getElementById(`${prefix}Ip`).textContent = rec.ip;
  document.getElementById(`${prefix}Location`).textContent = `${rec.city}, ${rec.region}, ${rec.country}`;
  document.getElementById(`${prefix}Coords`).textContent =
    rec.latitude != null ? `${rec.latitude.toFixed(4)}, ${rec.longitude.toFixed(4)}` : "N/A";
  document.getElementById(`${prefix}Org`).textContent = `${rec.asn} — ${rec.org}`;
  document.getElementById(`${prefix}Tz`).textContent = rec.timezone || "UTC";
  document.getElementById(`${prefix}Provider`).textContent = rec.cached
    ? `${rec.provider} (cached)`
    : rec.provider;
}

async function runLookup() {
  const input = document.getElementById("targetInput").value.trim();
  const probe = document.getElementById("probeToggle").checked;
  const btn = document.getElementById("btnLookup");
  if (!input) return;

  btn.disabled = true;
  btn.textContent = "Mapping...";
  try {
    const res = await fetch("/api/lookup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targets: input, probe }),
    });
    const data = await res.json();
    if (!data.ok) {
      showFeedback(data.error || "Lookup failed", true);
      return;
    }
    const errSuffix = data.errors && data.errors.length ? ` (${data.errors.length} failed)` : "";
    showFeedback(`Successfully geolocated ${data.count} target(s)${errSuffix}.`, false);
    await loadHistoryAndTopology();
    await refreshHealth();
  } catch (err) {
    showFeedback(`Request failed: ${err.message}`, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Map & Geolocate";
  }
}

async function loadHistoryAndTopology() {
  const res = await fetch("/api/history?limit=30");
  const data = await res.json();
  if (data.ok) {
    state.history = data.items || [];
    renderHistoryTable();
  }
  await refreshTopology();
}

function renderHistoryTable() {
  const tbody = document.querySelector("#historyTable tbody");
  if (!state.history.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="muted center">No lookups recorded yet.</td></tr>`;
    return;
  }

  tbody.innerHTML = state.history
    .map((item, idx) => {
      const stackBadge =
        item.version === "IPv6"
          ? `<span class="badge badge-purple">IPv6</span>`
          : `<span class="badge badge-cyan">IPv4</span>`;
      const coords =
        item.latitude != null ? `${Number(item.latitude).toFixed(3)}, ${Number(item.longitude).toFixed(3)}` : "N/A";
      const rtt =
        item.latency_ms != null
          ? `<span class="badge badge-emerald">${item.latency_ms} ms</span>`
          : `<span class="muted">N/A</span>`;

      return `
        <tr>
          <td class="mono"><strong>${escapeHtml(item.ip)}</strong>${
            item.hostname ? `<div class="muted" style="font-size:11px">${escapeHtml(item.hostname)}</div>` : ""
          }</td>
          <td>${stackBadge}</td>
          <td>${escapeHtml(item.city || "Unknown")}, ${escapeHtml(item.country || "Unknown")}</td>
          <td class="mono">${coords}</td>
          <td><span class="mono">${escapeHtml(item.asn || "N/A")}</span> ${escapeHtml(item.org || "")}</td>
          <td>${rtt}</td>
          <td class="mono muted">${escapeHtml(item.provider || "")}</td>
          <td><button class="btn btn-ghost btn-sm" onclick="sendRowToWebex(${idx})">Webex</button></td>
        </tr>
      `;
    })
    .join("");
}

window.sendRowToWebex = async function (idx) {
  const record = state.history[idx];
  if (!record) return;
  document.querySelector('[data-tab="webexTab"]').click();
  await dispatchWebex({ type: "geolocation", record });
};

async function refreshTopology() {
  const res = await fetch("/api/topology");
  const data = await res.json();
  if (!data.ok) return;
  const topo = data.topology;

  document.getElementById("kpiMappedCount").textContent =
    topo.summary.ipv4_targets + topo.summary.ipv6_targets;
  document.getElementById("kpiStackSplit").textContent =
    `${topo.summary.ipv4_targets} IPv4 • ${topo.summary.ipv6_targets} IPv6`;
  document.getElementById("kpiAsnCount").textContent = topo.summary.unique_asns;

  renderMapFromTopology(topo);
  renderTopologySvg(topo);
}

function renderMapFromTopology(topo) {
  state.markersLayer.clearLayers();
  state.linesLayer.clearLayers();

  const originNode = topo.nodes.find((n) => n.type === "origin");
  const bounds = [];

  topo.nodes.forEach((node) => {
    if (node.latitude == null || node.longitude == null) return;
    const latLng = [node.latitude, node.longitude];
    bounds.push(latLng);

    let color = "#06b6d4";
    if (node.type === "origin") color = "#10b981";
    else if (node.type === "ipv6_target") color = "#a855f7";

    const marker = L.circleMarker(latLng, {
      radius: node.type === "origin" ? 9 : 7,
      color: "#ffffff",
      weight: 1.5,
      fillColor: color,
      fillOpacity: 0.92,
    });

    marker.bindPopup(`
      <div style="font-family:Inter,sans-serif;font-size:12px;line-height:1.45;color:#0f172a">
        <strong>${escapeHtml(node.ip)}</strong> (${escapeHtml(node.version)})<br/>
        <b>Location:</b> ${escapeHtml(node.city)}, ${escapeHtml(node.country)}<br/>
        <b>ASN / Org:</b> ${escapeHtml(node.asn)} — ${escapeHtml(node.org)}<br/>
        ${node.latency_ms != null ? `<b>TCP RTT:</b> ${node.latency_ms} ms<br/>` : ""}
        ${node.distance_km != null ? `<b>Distance:</b> ${node.distance_km.toLocaleString()} km` : ""}
      </div>
    `);
    marker.addTo(state.markersLayer);

    if (
      originNode &&
      originNode.latitude != null &&
      originNode.longitude != null &&
      node.id !== originNode.id
    ) {
      const line = L.polyline(
        [
          [originNode.latitude, originNode.longitude],
          latLng,
        ],
        {
          color,
          weight: 2,
          opacity: 0.65,
          dashArray: node.type === "ipv6_target" ? "6, 6" : null,
        }
      );
      line.addTo(state.linesLayer);
    }
  });

  if (bounds.length >= 2) {
    state.map.fitBounds(bounds, { padding: [38, 38], maxZoom: 6 });
  } else if (bounds.length === 1) {
    state.map.setView(bounds[0], 5);
  }
}

function renderTopologySvg(topo) {
  const svg = document.getElementById("topologySvg");
  const W = 960;
  const H = 440;
  const cx = W / 2;
  const cy = H / 2;

  const origin = topo.nodes.find((n) => n.type === "origin");
  const peers = topo.nodes.filter((n) => n.type !== "origin");
  const positions = {};

  if (origin) positions[origin.id] = { x: cx, y: cy };

  const count = Math.max(peers.length, 1);
  peers.forEach((node, idx) => {
    const angle = (2 * Math.PI * idx) / count - Math.PI / 2;
    const rx = 340;
    const ry = 160;
    positions[node.id] = {
      x: cx + rx * Math.cos(angle),
      y: cy + ry * Math.sin(angle),
    };
  });

  let markup = `
    <defs>
      <radialGradient id="bgGlow" cx="50%" cy="50%" r="55%">
        <stop offset="0%" stop-color="#132444" />
        <stop offset="100%" stop-color="#09101f" />
      </radialGradient>
    </defs>
    <rect width="${W}" height="${H}" fill="url(#bgGlow)" rx="10" />
  `;

  // Draw edges
  topo.edges.forEach((edge) => {
    const p1 = positions[edge.source];
    const p2 = positions[edge.target];
    if (!p1 || !p2) return;
    let stroke = "#06b6d4";
    let dash = "";
    if (edge.protocol === "IPv6") {
      stroke = "#a855f7";
      dash = 'stroke-dasharray="6,4"';
    } else if (edge.protocol.includes("NETCONF")) {
      stroke = "#f59e0b";
      dash = 'stroke-dasharray="3,3"';
    }
    const mx = (p1.x + p2.x) / 2;
    const my = (p1.y + p2.y) / 2;
    const pillW = Math.max(106, edge.label.length * 6.5 + 16);
    markup += `
      <line x1="${p1.x}" y1="${p1.y}" x2="${p2.x}" y2="${p2.y}" stroke="${stroke}" stroke-width="2" stroke-opacity="0.7" ${dash} />
      <rect x="${mx - pillW / 2}" y="${my - 10}" width="${pillW}" height="18" rx="5" fill="#0f172a" stroke="${stroke}" stroke-opacity="0.5" />
      <text x="${mx}" y="${my + 3}" text-anchor="middle" fill="#cbd5e1" font-size="10" font-family="monospace">${escapeHtml(edge.label)}</text>
    `;
  });

  // Draw nodes
  topo.nodes.forEach((node) => {
    const pos = positions[node.id];
    if (!pos) return;
    let fill = "#0891b2";
    let r = 24;
    if (node.type === "origin") {
      fill = "#059669";
      r = 32;
    } else if (node.type === "ipv6_target") {
      fill = "#7c3aed";
    } else if (node.type === "netconf_device") {
      fill = "#d97706";
      r = 26;
    }
    const shortIp = node.ip.length > 20 ? node.ip.slice(0, 18) + "…" : node.ip;
    const subLabel = node.type === "netconf_device" ? node.org : `${node.city}, ${node.country}`;

    markup += `
      <g>
        <circle cx="${pos.x}" cy="${pos.y}" r="${r + 6}" fill="${fill}" fill-opacity="0.18" />
        <circle cx="${pos.x}" cy="${pos.y}" r="${r}" fill="${fill}" stroke="#e2e8f0" stroke-width="2" />
        <text x="${pos.x}" y="${pos.y + 4}" text-anchor="middle" fill="#ffffff" font-size="10" font-weight="700">${escapeHtml(
          node.type === "origin" ? "LOCAL" : node.type === "netconf_device" ? "YANG" : node.version
        )}</text>
        <text x="${pos.x}" y="${pos.y + r + 15}" text-anchor="middle" fill="#f8fafc" font-size="11" font-weight="700" font-family="monospace">${escapeHtml(shortIp)}</text>
        <text x="${pos.x}" y="${pos.y + r + 29}" text-anchor="middle" fill="#94a3b8" font-size="10">${escapeHtml(subLabel)}</text>
      </g>
    `;
  });

  svg.innerHTML = markup;

  const chips = document.getElementById("asnSummaryChips");
  const dist = topo.summary.asn_distribution || {};
  chips.innerHTML = Object.entries(dist)
    .map(([asn, cnt]) => `<span class="badge badge-cyan">${escapeHtml(asn)}: ${cnt} node(s)</span>`)
    .join("");
}

async function runCidrAnalysis() {
  const cidr = document.getElementById("cidrInput").value.trim();
  const container = document.getElementById("cidrResult");
  container.innerHTML = `<div class="muted">Analyzing ${escapeHtml(cidr)}...</div>`;
  try {
    const res = await fetch("/api/cidr", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cidr, geolocate: true }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error);
    const a = data.analysis;
    const boxes = [
      ["Canonical CIDR", a.cidr],
      ["IP Version", a.version],
      ["IETF Scope", a.scope],
      ["Network Address", a.network_address],
      ["Broadcast Address", a.broadcast_address],
      ["Subnet Mask", a.netmask],
      ["Usable Hosts", Number(a.usable_hosts).toLocaleString()],
      ["Host Range", `${a.first_usable} → ${a.last_usable}`],
    ];
    if (a.geolocation) {
      boxes.push(["Geo Location", `${a.geolocation.city}, ${a.geolocation.country}`]);
      boxes.push(["ASN / Org", `${a.geolocation.asn} ${a.geolocation.org}`]);
    }
    container.innerHTML = boxes
      .map(
        ([k, v]) => `
      <div class="cidr-box">
        <span class="meta-label">${escapeHtml(k)}</span>
        <strong class="mono">${escapeHtml(String(v))}</strong>
      </div>
    `
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="feedback feedback-err">${escapeHtml(err.message)}</div>`;
  }
}

async function runNetconfInspect() {
  const btn = document.getElementById("btnNetconfPull");
  btn.disabled = true;
  btn.textContent = "Querying NETCONF...";
  try {
    const payload = {
      host: document.getElementById("ncHost").value.trim(),
      port: Number(document.getElementById("ncPort").value || 830),
      username: document.getElementById("ncUser").value.trim(),
      password: document.getElementById("ncPass").value,
      mode: document.getElementById("ncMode").value,
      map_public_ips: true,
    };
    const res = await fetch("/api/netconf/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error);

    const dev = data.device;
    state.lastNetconfDevice = dev;
    document.getElementById("btnSendNetconfWebex").disabled = false;
    document.getElementById("kpiNetconf").textContent = `${dev.interfaces_up}/${dev.total_interfaces} UP`;

    const summaryEl = document.getElementById("netconfSummary");
    summaryEl.classList.remove("hidden");
    summaryEl.innerHTML = `
      <span><strong>Hostname:</strong> <code class="mono">${escapeHtml(dev.hostname)}</code></span>
      <span><strong>Transport:</strong> ${escapeHtml(dev.transport)}</span>
      <span><strong>Interfaces UP:</strong> <span class="badge badge-emerald">${dev.interfaces_up}</span></span>
      <span><strong>Public IPs Auto-Mapped:</strong> <span class="badge badge-cyan">${(dev.public_ips_discovered || []).length}</span></span>
    `;

    const tbody = document.querySelector("#netconfTable tbody");
    tbody.innerHTML = dev.interfaces
      .map(
        (i) => `
      <tr>
        <td class="mono"><strong>${escapeHtml(i.name)}</strong></td>
        <td>${
          i.enabled
            ? `<span class="badge badge-emerald">UP</span>`
            : `<span class="badge badge-red">ADMIN-DOWN</span>`
        }</td>
        <td class="mono muted">${escapeHtml(i.type)}</td>
        <td class="mono">${escapeHtml((i.ipv4 || []).join(", ") || "-")}</td>
        <td class="mono">${escapeHtml((i.ipv6 || []).join(", ") || "-")}</td>
        <td>${escapeHtml(i.description)}</td>
      </tr>
    `
      )
      .join("");

    document.getElementById("netconfRawXml").textContent = dev.raw_xml || "";
    await loadHistoryAndTopology();
    await refreshHealth();
  } catch (err) {
    showFeedback(`NETCONF inspection failed: ${err.message}`, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "Pull YANG Interfaces";
  }
}

async function dispatchWebex(payload) {
  const box = document.getElementById("webexOutput");
  box.innerHTML = `<p class="muted">Dispatching HTTPS POST to Webex Teams API...</p>`;
  try {
    const res = await fetch("/api/webex/notify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error);
    const w = data.webex;
    const badge =
      w.mode === "live"
        ? `<span class="badge badge-emerald">DELIVERED LIVE (HTTP ${w.status_code})</span>`
        : `<span class="badge badge-amber">DRY-RUN PREVIEW (Configure .env for Live Delivery)</span>`;
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px">
        ${badge}
        <code class="mono muted">POST ${escapeHtml(w.endpoint)}</code>
      </div>
      <div class="meta-label">Formatted Webex Markdown Message</div>
      <pre class="code-block">${escapeHtml(w.payload.markdown)}</pre>
      <div class="meta-label" style="margin-top:10px">HTTPS JSON Payload</div>
      <pre class="code-block">${escapeHtml(JSON.stringify(w.payload, null, 2))}</pre>
    `;
  } catch (err) {
    box.innerHTML = `<div class="feedback feedback-err">${escapeHtml(err.message)}</div>`;
  }
}

function showFeedback(msg, isError) {
  const el = document.getElementById("lookupFeedback");
  el.textContent = msg;
  el.className = `feedback ${isError ? "feedback-err" : "feedback-ok"}`;
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
