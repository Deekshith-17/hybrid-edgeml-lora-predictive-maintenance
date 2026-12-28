let TOKEN = localStorage.getItem("fg_token") || "";
let USER = JSON.parse(localStorage.getItem("fg_user") || "null");
let LAST_CONN_EVENT = 0;
let LATEST_STATE = null;

function showToast(msg, isError = false) {
  let banner = document.getElementById("hw-toast");
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "hw-toast";
    banner.style.cssText = "position:fixed;top:18px;right:18px;z-index:9999;padding:14px 20px;border-radius:8px;font-weight:600;box-shadow:0 8px 24px rgba(0,0,0,0.45);transition:opacity 0.3s;";
    document.body.appendChild(banner);
  }
  banner.style.background = isError ? "#991b1b" : "#065f46";
  banner.style.border = isError ? "1px solid #f87171" : "1px solid #34d399";
  banner.style.color = "#ffffff";
  banner.textContent = msg;
  banner.style.opacity = "1";
  setTimeout(() => { banner.style.opacity = "0"; }, 4500);
}

async function api(path, opts = {}) {
  opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  if (TOKEN) opts.headers["Authorization"] = "Bearer " + TOKEN;
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function doLogin() {
  const username = document.getElementById("login-user").value;
  const password = document.getElementById("login-pass").value;
  try {
    const data = await api("/api/login", { method: "POST", body: JSON.stringify({ username, password }) });
    TOKEN = data.token;
    USER = data.user;
    localStorage.setItem("fg_token", TOKEN);
    localStorage.setItem("fg_user", JSON.stringify(USER));
    initApp();
  } catch (e) {
    document.getElementById("login-err").textContent = "Invalid credentials";
  }
}

function logout() {
  localStorage.clear();
  location.reload();
}

function showTab(tabId, el) {
  document.getElementById("tab-dash").style.display = tabId === "tab-dash" ? "block" : "none";
  document.getElementById("tab-admin").style.display = tabId === "tab-admin" ? "block" : "none";
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
  if (el) el.classList.add("active");
  if (tabId === "tab-admin") loadAdminData();
}

function initApp() {
  if (!TOKEN || !USER) return;
  document.getElementById("login-screen").style.display = "none";
  document.getElementById("app-shell").style.display = "flex";
  document.getElementById("user-badge").textContent = `${USER.username.toUpperCase()} (${USER.role})`;
  if (USER.role !== "ADMIN") {
    const adminNav = document.getElementById("nav-admin");
    if (adminNav) adminNav.style.display = "none";
  }
  pollDashboard();
  setInterval(pollDashboard, 1000);
}

function drawWave(canvasId, points, isCrit, connected) {
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.strokeStyle = "#1f2937";
  ctx.lineWidth = 1;
  for (let y = 20; y < c.height; y += 25) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(c.width, y); ctx.stroke();
  }
  if (!connected || !points || points.length === 0) {
    ctx.fillStyle = "#6b7280";
    ctx.font = "13px sans-serif";
    ctx.fillText("Waiting for Arduino / ESP8266 hardware sensor stream...", 18, c.height / 2);
    return;
  }
  ctx.strokeStyle = isCrit ? "#ef4444" : "#10b981";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  points.forEach((v, i) => {
    const x = (i / 39) * c.width;
    const y = c.height - Math.min(c.height - 10, Math.max(10, (v / 6.0) * (c.height - 20) + 10));
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

function renderMotor(prefix, m) {
  const card = document.getElementById(`card-${prefix}`);
  const title = document.getElementById(`${prefix}-title`);
  const sub = document.getElementById(`${prefix}-sub`);
  const badge = document.getElementById(`${prefix}-badge`);

  if (!m.connected) {
    card.style.borderColor = "#374151";
    title.textContent = `${m.id}: --%`;
    sub.textContent = "WAITING FOR HARDWARE CONNECTION";
    badge.textContent = "STANDBY";
    badge.style.background = "#374151";
    document.getElementById(`${prefix}-vib`).textContent = "--";
    document.getElementById(`${prefix}-fft`).textContent = "--";
    document.getElementById(`${prefix}-rpm`).textContent = "--";
    document.getElementById(`${prefix}-rul`).textContent = "--";
    document.getElementById(`${prefix}-cur`).textContent = "--";
    document.getElementById(`${prefix}-temp`).textContent = "--";
    drawWave(`wave-${prefix}`, [], false, false);
    return;
  }

  const isCrit = m.status === "CRITICAL";
  card.style.borderColor = isCrit ? "#ef4444" : "#10b981";
  title.textContent = `${m.id}: ${m.health}%`;
  sub.textContent = `${m.status} - ${m.fault}`;
  badge.textContent = isCrit ? "CRITICAL ALERT" : "HEALTHY";
  badge.style.background = isCrit ? "#dc2626" : "#059669";

  document.getElementById(`${prefix}-vib`).textContent = `${m.vib} g`;
  document.getElementById(`${prefix}-fft`).textContent = `${m.fft} Hz`;
  document.getElementById(`${prefix}-rpm`).textContent = `${m.rpm} RPM`;
  document.getElementById(`${prefix}-rul`).textContent = `${m.rul} hrs`;
  document.getElementById(`${prefix}-cur`).textContent = `${m.cur}A / ${m.volt}V`;
  document.getElementById(`${prefix}-temp`).textContent = `${m.temp} C`;
  drawWave(`wave-${prefix}`, m.history, isCrit, true);
}

async function pollDashboard() {
  try {
    const st = await api("/api/state");
    LATEST_STATE = st;

    const modeBadge = document.getElementById("mode-badge");
    if (modeBadge) {
      modeBadge.textContent = st.hardware_connected ? "Mode: LIVE HARDWARE" : "Mode: STANDBY (No Hardware)";
      modeBadge.style.background = st.hardware_connected ? "#065f46" : "#374151";
    }
    const loraBadge = document.getElementById("lora-badge");
    if (loraBadge) loraBadge.textContent = `LoRa: ${st.lora_status}`;

    if (st.hardware_connected && st.connection_event_id !== LAST_CONN_EVENT) {
      LAST_CONN_EVENT = st.connection_event_id;
      showToast("HARDWARE CONNECTED SUCCESSFULLY: Live Sensors & Telemetry Online!");
    }

    renderMotor("m1", st.motors["MTR-01"]);
    renderMotor("m2", st.motors["MTR-02"]);

    const alerts = await api("/api/alerts");
    const tbody = document.getElementById("alerts-body");
    if (tbody) {
      tbody.innerHTML = alerts.map(a => `
        <tr onclick="openRemedy('${a.asset}', '${a.fault}')" style="cursor:pointer;">
          <td>${a.timestamp}</td>
          <td><b>${a.asset}</b></td>
          <td style="color:#f87171;">${a.fault}</td>
          <td>${a.source}</td>
          <td>${a.snapshot}</td>
        </tr>
      `).join("");
    }
  } catch (e) {}
}

function openRemedy(asset, fault) {
  if (!LATEST_STATE || !LATEST_STATE.hardware_connected) {
    showToast("Connect Arduino / ESP8266 hardware first to inspect live diagnostics.", true);
    return;
  }
  const rem = (LATEST_STATE.remedies && LATEST_STATE.remedies[fault]) || {
    title: "Normal Operating Baseline",
    cause: "All vibration, voltage, current, and thermal readings are within healthy limits.",
    steps: ["No corrective maintenance required."]
  };
  alert(`[${asset}] ${rem.title}\n\nRoot Cause:\n${rem.cause}\n\nCorrective Steps:\n${rem.steps.join("\n")}`);
}

async function loadAdminData() {
  try {
    const users = await api("/api/admin/users");
    document.getElementById("users-body").innerHTML = users.map(u =>
      `<tr><td>${u.full_name}</td><td>${u.username}</td><td><b>${u.role}</b></td><td>${u.phone || "-"}</td></tr>`
    ).join("");
    const cfg = await api("/api/admin/config");
    document.getElementById("cfg-phones").value = cfg.admin_phones || "";
    document.getElementById("cfg-ntfy").value = cfg.ntfy_topic || "";
    document.getElementById("cfg-sms").value = cfg.fast2sms_key || "";
  } catch (e) {}
}

async function registerMember() {
  try {
    await api("/api/admin/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("reg-name").value,
        username: document.getElementById("reg-user").value,
        password: document.getElementById("reg-pass").value,
        phone: document.getElementById("reg-phone").value,
        role: document.getElementById("reg-role").value
      })
    });
    showToast("Team member registered successfully!");
    loadAdminData();
  } catch (e) {
    showToast("Registration failed (username may already exist).", true);
  }
}

async function saveConfig() {
  try {
    await api("/api/admin/config", {
      method: "POST",
      body: JSON.stringify({
        admin_phones: document.getElementById("cfg-phones").value,
        ntfy_topic: document.getElementById("cfg-ntfy").value,
        fast2sms_key: document.getElementById("cfg-sms").value
      })
    });
    showToast("Mobile SMS & Push alert settings saved!");
  } catch (e) {
    showToast("Failed to save settings.", true);
  }
}

async function sendTestAlert() {
  try {
    await api("/api/admin/test_alert", { method: "POST" });
    showToast("Test emergency alert dispatched to mobile!");
  } catch (e) {
    showToast("Failed to send test alert.", true);
  }
}

window.onload = initApp;
