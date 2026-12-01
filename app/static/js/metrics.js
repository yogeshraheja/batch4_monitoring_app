/**
 * Poll server metrics over same-origin fetch (session cookie required).
 * POLL_INTERVAL_MS — dashboard/detail refresh cadence (~5s per PRD).
 */
const POLL_INTERVAL_MS = 5000;

function formatRate(bytesPerSec) {
  if (bytesPerSec == null || Number.isNaN(bytesPerSec)) {
    return "—";
  }
  if (bytesPerSec < 1024) {
    return `${Math.round(bytesPerSec)} B/s`;
  }
  if (bytesPerSec < 1024 * 1024) {
    return `${(bytesPerSec / 1024).toFixed(1)} KB/s`;
  }
  return `${(bytesPerSec / (1024 * 1024)).toFixed(1)} MB/s`;
}

function formatCpu(value) {
  if (value == null || Number.isNaN(value)) {
    return "—";
  }
  return value.toFixed(1);
}

function formatMemoryGb(bytes) {
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
}

function setText(el, text) {
  if (el) {
    el.textContent = text;
  }
}

function applyCardMetrics(card, data) {
  const badge = card.querySelector(".status-badge");
  const errBox = card.querySelector(".server-error");
  const dl = card.querySelector(".metric-list");

  if (!data.reachable) {
    card.classList.remove("status-up");
    card.classList.add("status-unreachable");
    if (badge) {
      badge.textContent = "Unreachable";
      badge.classList.remove("status-up");
      badge.classList.add("status-unreachable");
    }
    if (errBox) {
      errBox.textContent = data.error || "Host unreachable";
      errBox.hidden = false;
    }
    if (dl) {
      dl.querySelectorAll("dd").forEach((dd) => setText(dd, "—"));
    }
    return;
  }

  card.classList.remove("status-unreachable");
  card.classList.add("status-up");
  if (badge) {
    badge.textContent = "Up";
    badge.classList.remove("status-unreachable");
    badge.classList.add("status-up");
  }
  if (errBox) {
    errBox.hidden = true;
    errBox.textContent = "";
  }
  if (!dl) {
    return;
  }
  const fields = dl.querySelectorAll("div");
  if (fields.length >= 4) {
    setText(fields[0].querySelector("dd"), `${formatCpu(data.cpu_percent)}%`);
    setText(fields[1].querySelector("dd"), `${formatCpu(data.memory_percent)}%`);
    setText(fields[2].querySelector("dd"), formatRate(data.network_in_bytes_per_sec));
    setText(fields[3].querySelector("dd"), formatRate(data.network_out_bytes_per_sec));
  }
}

async function fetchJson(url) {
  const res = await fetch(url, { credentials: "same-origin" });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

function pollDashboard() {
  document.querySelectorAll("[data-metrics-url]").forEach((card) => {
    const url = card.getAttribute("data-metrics-url");
    if (!url) {
      return;
    }
    fetchJson(url)
      .then((data) => applyCardMetrics(card, data))
      .catch(() => {
        card.classList.add("status-unreachable");
        const badge = card.querySelector(".status-badge");
        if (badge) {
          badge.textContent = "Unreachable";
        }
      });
  });
}

function initDashboardPolling() {
  pollDashboard();
  window.setInterval(pollDashboard, POLL_INTERVAL_MS);
}

function initDetailPolling(serverId) {
  const metricsUrl = `/api/servers/${encodeURIComponent(serverId)}/metrics`;
  const portsUrl = `/api/servers/${encodeURIComponent(serverId)}/ports`;

  const cpuEl = document.getElementById("detail-cpu");
  const memEl = document.getElementById("detail-memory");
  const memPct = document.getElementById("detail-memory-pct");
  const netIn = document.getElementById("detail-net-in");
  const netOut = document.getElementById("detail-net-out");
  const statusBadge = document.getElementById("detail-status");
  const errBox = document.getElementById("detail-error");
  const portsBody = document.getElementById("ports-tbody");

  function applyDetail(data) {
    if (!data.reachable) {
      statusBadge.textContent = "Unreachable";
      statusBadge.classList.remove("status-up");
      statusBadge.classList.add("status-unreachable");
      errBox.hidden = false;
      errBox.textContent = data.error || "Host unreachable";
      return;
    }
    statusBadge.textContent = "Up";
    statusBadge.classList.add("status-up");
    statusBadge.classList.remove("status-unreachable");
    errBox.hidden = true;
    setText(cpuEl, `${formatCpu(data.cpu_percent)}%`);
    setText(
      memEl,
      `${formatMemoryGb(data.memory_used_bytes)} / ${formatMemoryGb(data.memory_total_bytes)}`,
    );
    setText(memPct, `${formatCpu(data.memory_percent)}% used`);
    setText(netIn, formatRate(data.network_in_bytes_per_sec));
    setText(netOut, formatRate(data.network_out_bytes_per_sec));
  }

  function renderPorts(payload) {
    if (!portsBody) {
      return;
    }
    portsBody.replaceChildren();
    const ports = payload.ports || [];
    if (!ports.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 4;
      cell.className = "muted";
      cell.textContent = payload.error ? "Could not load ports." : "No listening ports reported.";
      row.appendChild(cell);
      portsBody.appendChild(row);
      return;
    }
    for (const p of ports) {
      const row = document.createElement("tr");
      for (const key of ["port", "protocol", "bind_address", "process"]) {
        const cell = document.createElement("td");
        cell.textContent = p[key] != null ? String(p[key]) : "";
        row.appendChild(cell);
      }
      portsBody.appendChild(row);
    }
  }

  function tick() {
    fetchJson(metricsUrl).then(applyDetail).catch(() => {
      statusBadge.textContent = "Unreachable";
    });
    fetchJson(portsUrl).then(renderPorts).catch(() => {
      renderPorts({ ports: [] });
    });
  }

  tick();
  window.setInterval(tick, POLL_INTERVAL_MS);
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.body.dataset.page === "dashboard") {
    initDashboardPolling();
  }
  if (document.body.dataset.page === "server-detail" && document.body.dataset.serverId) {
    initDetailPolling(document.body.dataset.serverId);
  }
});