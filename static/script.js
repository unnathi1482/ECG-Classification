const API_BASE_URL = window.location.origin;

let token = localStorage.getItem("heart_ai_token") || null;
let currentUser = localStorage.getItem("heart_ai_user") || null;
let currentEmail = localStorage.getItem("heart_ai_email") || null;

let clockInterval = null;

let lastReportId = null;
let analysisCompleted = false;

// keep analyzing animation visible at least this long
const EXTRA_ANALYZE_DELAY_MS = 1000;

document.addEventListener("DOMContentLoaded", async () => {
  const authForm = document.getElementById("authForm");
  if (authForm) authForm.addEventListener("submit", onAuthSubmit);

  showAuthScreen();
  prefillLogin();

  if (token) {
    const ok = await hydrateUserFromToken();
    if (ok) {
      showDashboard();
      await refreshAllDashboardData();
    } else {
      clearSession();
      showAuthScreen();
    }
  }
});

// ------------ AUTH ------------
function prefillLogin() {
  const emailEl = document.getElementById("authEmail");
  const passEl = document.getElementById("authPassword");
  if (!emailEl || !passEl) return;

  if (!emailEl.value) emailEl.value = "test_doctor@hospital.com";
  if (!passEl.value) passEl.value = "securepass123";
}

function setAuthError(msg) {
  const box = document.getElementById("authError");
  if (!box) return;
  if (!msg) {
    box.classList.add("hidden");
    box.textContent = "";
  } else {
    box.classList.remove("hidden");
    box.textContent = msg;
  }
}

function toggleAuth(type) {
  const signInTab = document.getElementById("signInTab");
  const registerTab = document.getElementById("registerTab");
  const nameFieldWrap = document.getElementById("nameField");
  const signinExtras = document.getElementById("signinExtras");

  setAuthError("");

  if (type === "signin") {
    signInTab.classList.add("bg-rose-warm", "text-white");
    registerTab.classList.remove("bg-rose-warm", "text-white");
    registerTab.classList.add("text-warm-400");

    if (nameFieldWrap) nameFieldWrap.classList.add("hidden");
    if (signinExtras) signinExtras.classList.remove("hidden");

    prefillLogin();
  } else {
    registerTab.classList.add("bg-rose-warm", "text-white");
    signInTab.classList.remove("bg-rose-warm", "text-white");
    signInTab.classList.add("text-warm-400");

    if (nameFieldWrap) nameFieldWrap.classList.remove("hidden");
    if (signinExtras) signinExtras.classList.add("hidden");

    const full = document.getElementById("authFullname");
    const email = document.getElementById("authEmail");
    const pass = document.getElementById("authPassword");
    if (full) full.value = "";
    if (email) email.value = "";
    if (pass) pass.value = "";
  }
}

async function onAuthSubmit(e) {
  e.preventDefault();
  setAuthError("");

  const nameWrap = document.getElementById("nameField");
  const isRegistering = nameWrap && !nameWrap.classList.contains("hidden");

  const fullname = (document.getElementById("authFullname")?.value || "").trim();
  const email = (document.getElementById("authEmail")?.value || "").trim();
  const password = (document.getElementById("authPassword")?.value || "").trim();

  if (!email || !password) {
    setAuthError("Please enter your email and password.");
    return;
  }
  if (isRegistering && !fullname) {
    setAuthError("Please enter your full name.");
    return;
  }

  try {
    const endpoint = isRegistering ? "/signup" : "/login";
    const body = isRegistering ? { fullname, email, password } : { email, password };

    const res = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    const data = await safeJson(res);

    if (!res.ok) {
      setAuthError(data?.detail || "Authentication failed.");
      return;
    }

    if (isRegistering) {
      alert("Account created successfully. Please sign in.");
      toggleAuth("signin");
      prefillLogin();
      return;
    }

    token = data.access_token;
    currentUser = data.username;
    currentEmail = data.email;

    localStorage.setItem("heart_ai_token", token);
    localStorage.setItem("heart_ai_user", currentUser || "");
    localStorage.setItem("heart_ai_email", currentEmail || "");

    applyUserUI(currentUser, currentEmail);
    showDashboard();
    await refreshAllDashboardData();
  } catch (err) {
    setAuthError(err?.message || "Network error.");
  }
}

async function hydrateUserFromToken() {
  try {
    const res = await fetch(`${API_BASE_URL}/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await safeJson(res);
    if (!res.ok) return false;

    currentUser = data.fullname || currentUser;
    currentEmail = data.email || currentEmail;

    localStorage.setItem("heart_ai_user", currentUser || "");
    localStorage.setItem("heart_ai_email", currentEmail || "");

    applyUserUI(currentUser, currentEmail);
    return true;
  } catch {
    return false;
  }
}

function applyUserUI(name, email) {
  document.querySelectorAll(".user-name-display").forEach((el) => {
    el.textContent = name || "...";
  });

  const emailEl = document.getElementById("userEmailDisplay");
  if (emailEl) emailEl.textContent = email || "--";

  const profileNameText = document.getElementById("profileFullnameText");
  const profileEmailText = document.getElementById("profileEmailText");
  const profileNameInput = document.getElementById("profileFullnameInput");
  const profileEmailInput = document.getElementById("profileEmailInput");

  if (profileNameText) profileNameText.textContent = name || "...";
  if (profileEmailText) profileEmailText.textContent = email || "--";
  if (profileNameInput) profileNameInput.value = name || "";
  if (profileEmailInput) profileEmailInput.value = email || "";

  const initial = (name && name.trim() ? name.trim()[0].toUpperCase() : "U");
  const userInitial = document.getElementById("userInitial");
  const profileInitial = document.getElementById("profileInitial");
  if (userInitial) userInitial.textContent = initial;
  if (profileInitial) profileInitial.textContent = initial;
}

// ------------ SCREENS ------------
function showAuthScreen() {
  document.getElementById("authScreen")?.classList.remove("hidden");
  document.getElementById("dashboardScreen")?.classList.add("hidden");
}

function showDashboard() {
  document.getElementById("authScreen")?.classList.add("hidden");
  document.getElementById("dashboardScreen")?.classList.remove("hidden");
  showSection("home");
  startClock();
}

function showSection(section) {
  document.querySelectorAll("main section").forEach((s) => s.classList.add("hidden"));

  const target = document.getElementById(section + "Section");
  if (target) target.classList.remove("hidden");

  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.remove("bg-rose-soft", "text-rose-warm", "border", "border-rose");
    item.classList.add("text-cream-soft");
  });

  const navId = "nav" + section.charAt(0).toUpperCase() + section.slice(1);
  const activeNav = document.getElementById(navId);
  if (activeNav) {
    activeNav.classList.add("bg-rose-soft", "text-rose-warm", "border", "border-rose");
    activeNav.classList.remove("text-cream-soft");
  }

  closeSidebar();

  if (section === "home") loadDashboardStats();
  if (section === "upload" && analysisCompleted) {
    clearSelectedFileUI();
    analysisCompleted = false;
  }
  if (section === "reports") loadReports();
}

// ------------ SIDEBAR ------------
function openSidebar() {
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebarOverlay");
  if (!sidebar || !overlay) return;
  sidebar.classList.remove("hidden");
  overlay.classList.remove("hidden");
}

function closeSidebar() {
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebarOverlay");
  if (!sidebar || !overlay) return;
  if (window.innerWidth < 1024) {
    sidebar.classList.add("hidden");
    overlay.classList.add("hidden");
  }
}

// ------------ DASHBOARD DATA ------------
async function refreshAllDashboardData() {
  await loadDashboardStats();
}

async function loadDashboardStats() {
  if (!token) return;

  try {
    const res = await fetch(`${API_BASE_URL}/dashboard-stats`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await safeJson(res);
    if (!res.ok) return;

    setText("dashTotal", data.total ?? "--");
    setText("dashLastResult", data.last_result ?? "--");

    // Prefer ISO -> local time
    setText(
      "dashLastTime",
      data.last_time_iso ? formatLocalDateTime(data.last_time_iso) : (data.last_time ?? "--")
    );

    setText("dashNextText", data.next_text ?? "--");
    setText(
      "dashNextDate",
      data.next_date_iso ? formatLocalDateTime(data.next_date_iso) : (data.next_date ?? "--")
    );

    const list = document.getElementById("recentActivityList");
    if (!list) return;

    list.innerHTML = "";
    let activity = Array.isArray(data.activity) ? data.activity : [];
    activity = activity.slice(0, 3);

    if (activity.length === 0) {
      list.innerHTML = `<p class="text-warm-500">No activity yet. Upload an ECG to get started.</p>`;
      return;
    }

    activity.forEach((act) => {
      const timeText = act.timestamp ? formatLocalDateTime(act.timestamp) : (act.date || "--");
      list.innerHTML += `
        <div class="flex items-center gap-4 p-4 rounded-xl bg-warm-dark border border-warm">
          <div class="w-11 h-11 rounded-full bg-sage-soft flex items-center justify-center">
            <svg class="w-5 h-5 text-sage" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                    d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
            </svg>
          </div>
          <div class="flex-1">
            <p class="font-medium text-cream-soft">ECG Analysis Complete</p>
            <p class="text-sm text-warm-500">${escapeHtml(act.condition || "--")}</p>
          </div>
          <span class="text-sm text-warm-600 font-medium">${escapeHtml(timeText)}</span>
        </div>
      `;
    });
  } catch {
    // ignore
  }
}

// ------------ UPLOAD HELPERS ------------
function handleDragOver(e) {
  e.preventDefault();
  document.getElementById("uploadArea")?.classList.add("border-rose-warm/50", "bg-rose-soft");
}

function handleDragLeave(e) {
  e.preventDefault();
  document.getElementById("uploadArea")?.classList.remove("border-rose-warm/50", "bg-rose-soft");
}

function handleDrop(e) {
  e.preventDefault();
  document.getElementById("uploadArea")?.classList.remove("border-rose-warm/50", "bg-rose-soft");
  const file = e.dataTransfer.files[0];
  if (file) processFile(file);
}

function handleFileSelect(e) {
  const file = e.target.files[0];
  if (file) processFile(file);
}

function processFile(file) {
  if (!file.type.startsWith("image/")) {
    alert("Please upload an image file (JPG/PNG).");
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    alert("File too large. Please upload an image up to 10MB.");
    return;
  }

  const reader = new FileReader();
  reader.onload = function (evt) {
    const src = evt.target.result;

    setAttr("previewImage", "src", src);
    setText("fileName", file.name);
    setText("fileSize", (file.size / 1024 / 1024).toFixed(2) + " MB");

    document.getElementById("filePreview")?.classList.remove("hidden");
    document.getElementById("uploadArea")?.classList.add("hidden");
    document.getElementById("analyzeBtn")?.classList.remove("hidden");

    const input = document.getElementById("fileInput");
    if (input && input.files.length === 0) {
      const dt = new DataTransfer();
      dt.items.add(file);
      input.files = dt.files;
    }
  };
  reader.readAsDataURL(file);
}

function clearSelectedFileUI() {
  document.getElementById("filePreview")?.classList.add("hidden");
  document.getElementById("uploadArea")?.classList.remove("hidden");
  document.getElementById("analyzeBtn")?.classList.add("hidden");

  const input = document.getElementById("fileInput");
  if (input) input.value = "";

  const preview = document.getElementById("previewImage");
  if (preview) preview.src = "";

  const age = document.getElementById("patientAge");
  const type = document.getElementById("ecgType");
  if (age) age.value = "";
  if (type) type.value = "";
}

function removeFile() {
  clearSelectedFileUI();
}

function resetUpload() {
  clearSelectedFileUI();
}

// ------------ ANALYSIS ------------
async function startAnalysis() {
  if (!token) {
    alert("Please sign in first.");
    showAuthScreen();
    return;
  }

  const input = document.getElementById("fileInput");
  const file = input?.files?.[0];
  if (!file) {
    alert("Please select an ECG image first.");
    return;
  }

  document.getElementById("uploadSection")?.classList.add("hidden");
  document.getElementById("resultsSection")?.classList.add("hidden");
  document.getElementById("analyzingSection")?.classList.remove("hidden");

  const startedAt = Date.now();

  const form = new FormData();
  form.append("file", file);

  const age = document.getElementById("patientAge")?.value;
  const ecgType = document.getElementById("ecgType")?.value;
  if (age) form.append("patient_age", age);
  if (ecgType) form.append("ecg_type", ecgType);

  try {
    const res = await fetch(`${API_BASE_URL}/predict`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    });

    const data = await safeJson(res);

    if (!res.ok) {
      document.getElementById("analyzingSection")?.classList.add("hidden");
      showSection("upload");
      alert(data?.detail || "Prediction failed.");
      return;
    }

    const elapsed = Date.now() - startedAt;
    const waitMore = Math.max(0, EXTRA_ANALYZE_DELAY_MS - elapsed);
    if (waitMore > 0) await sleep(waitMore);

    lastReportId = data.id || null;
    analysisCompleted = true;

    clearSelectedFileUI();

    const pred = data.prediction || "--";
    const conf = typeof data.confidence === "number" ? data.confidence : parseFloat(data.confidence || "0");
    const sev = data.severity || "--";
    const summary = data.summary || "--";
    const suggestions = Array.isArray(data.suggestions) ? data.suggestions : [];

    setText("resultCondition", pred);
    setText("resultFilename", data.filename ? `File: ${data.filename}` : "");
    setText("resultConfidence", `${conf.toFixed(2)}%`);
    setText("resultConfidenceText", confidenceLabel(conf));

    const bar = document.getElementById("confidenceBar");
    if (bar) {
      bar.style.width = `${Math.max(0, Math.min(100, conf))}%`;
      bar.className = "h-3 rounded-full " + confidenceBarColor(sev);
    }

    setSeverityBadge(document.getElementById("resultSeverityBadge"), sev);
    setText("resultSummaryText", summary);

    const ul = document.getElementById("suggestionList");
    if (ul) {
      ul.innerHTML = "";
      if (suggestions.length === 0) {
        ul.innerHTML = `<li class="text-warm-400">No suggestions available.</li>`;
      } else {
        suggestions.forEach((s) => {
          ul.innerHTML += `
            <li class="flex items-start gap-3">
              <svg class="w-5 h-5 text-sage mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/>
              </svg>
              <span>${escapeHtml(s)}</span>
            </li>
          `;
        });
      }
    }

    const downloadBtn = document.getElementById("downloadReportBtn");
    if (downloadBtn) {
      downloadBtn.onclick = () => {
        if (!lastReportId) return;
        window.open(`${API_BASE_URL}/reports/${lastReportId}/download?token=${encodeURIComponent(token)}`, "_blank");
      };
    }

    document.getElementById("analyzingSection")?.classList.add("hidden");
    document.getElementById("resultsSection")?.classList.remove("hidden");

    await loadDashboardStats();
  } catch (err) {
    document.getElementById("analyzingSection")?.classList.add("hidden");
    showSection("upload");
    alert(err?.message || "Network error during analysis.");
  }
}

// ------------ REPORTS (FIXED TIME HERE) ------------
async function loadReports() {
  if (!token) return;

  const list = document.getElementById("reportsList");
  if (list) list.innerHTML = `<p class="text-warm-500">Loading...</p>`;

  try {
    const res = await fetch(`${API_BASE_URL}/reports`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await safeJson(res);

    if (!res.ok) {
      if (list) list.innerHTML = `<p class="text-warm-500">Failed to load reports.</p>`;
      return;
    }

    let reports = Array.isArray(data) ? data : [];
    reports = reports.filter((r) => {
      const hasPrediction = !!(r?.prediction && String(r.prediction).trim());
      const hasSummary = !!(r?.summary && String(r.summary).trim());
      const hasSuggestions = Array.isArray(r?.suggestions) && r.suggestions.length > 0;
      return hasPrediction && hasSummary && hasSuggestions;
    });

    if (!list) return;

    if (reports.length === 0) {
      list.innerHTML = `<p class="text-warm-500">No complete reports yet. Upload an ECG to generate your first report.</p>`;
      return;
    }

    list.innerHTML = "";
    reports.forEach((rep) => {
      const sevClass = severityPillClasses(rep.severity);

      // IMPORTANT: prefer ISO timestamp -> local time
      const timeText = rep.timestamp ? formatLocalDateTime(rep.timestamp) : (rep.date || "--");

      list.innerHTML += `
        <div class="bg-warm-card rounded-2xl p-6 border border-warm hover:border-rose/50 transition-all duration-300">
          <div class="flex flex-col md:flex-row md:items-center gap-4">
            <div class="flex items-center gap-4 flex-1">
              <div class="w-14 h-14 rounded-xl bg-warm-dark flex items-center justify-center border border-warm">
                <svg class="w-6 h-6 text-warm-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                        d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
              </div>
              <div>
                <p class="font-semibold text-cream">${escapeHtml(rep.filename || "--")}</p>
                <p class="text-sm text-warm-500">${escapeHtml(timeText)}</p>
              </div>
            </div>

            <div class="flex items-center gap-4 md:gap-8">
              <div class="text-left md:text-center">
                <p class="text-sm text-warm-500 uppercase tracking-wide">Summary</p>
                <p class="font-bold text-white text-lg">${escapeHtml(rep.prediction || "--")}</p>
              </div>

              <span class="${sevClass}">
                <span class="w-2 h-2 rounded-full ${severityDotColor(rep.severity)}"></span>
                ${escapeHtml(severityLabel(rep.severity))}
              </span>

              <button type="button"
                      class="text-rose-warm hover:text-rose-300 text-sm font-semibold transition-colors"
                      onclick="openReportModalById('${rep.id}')">
                View →
              </button>
            </div>
          </div>
        </div>
      `;
    });
  } catch {
    if (list) list.innerHTML = `<p class="text-warm-500">Error loading reports.</p>`;
  }
}

async function openReportModalById(reportId) {
  if (!token || !reportId) return;

  try {
    const res = await fetch(`${API_BASE_URL}/reports/${reportId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const rep = await safeJson(res);
    if (!res.ok) {
      alert(rep?.detail || "Failed to load report.");
      return;
    }
    openReportModal(rep);
  } catch {
    alert("Network error.");
  }
}

function openReportModal(report) {
  const modal = document.getElementById("reportModal");
  if (!modal) return;

  setText("modalCondition", report.prediction || "--");

  // IMPORTANT: prefer ISO timestamp -> local time in modal too
  const modalDate = report.timestamp ? formatLocalDateTime(report.timestamp) : (report.date || "--");
  setText("modalDate", modalDate);

  const conf = typeof report.confidence === "number" ? report.confidence : parseFloat(report.confidence || "0");
  setText("modalConfidence", `${conf.toFixed(2)}%`);

  setText("modalSummary", report.summary || "No summary.");
  setSeverityBadge(document.getElementById("modalSeverityBadge"), report.severity || "--");

  const ul = document.getElementById("modalSuggestions");
  if (ul) {
    ul.innerHTML = "";
    const suggestions = Array.isArray(report.suggestions) ? report.suggestions : [];
    if (suggestions.length === 0) ul.innerHTML = `<li>No suggestions.</li>`;
    else suggestions.forEach((s) => (ul.innerHTML += `<li>${escapeHtml(s)}</li>`));
  }

  const downloadBtn = document.getElementById("modalDownloadBtn");
  if (downloadBtn) {
    downloadBtn.onclick = () => {
      window.open(`${API_BASE_URL}/reports/${report.id}/download?token=${encodeURIComponent(token)}`, "_blank");
    };
  }

  modal.classList.remove("hidden");
}

function closeReportModal() {
  document.getElementById("reportModal")?.classList.add("hidden");
}

// ------------ LOGOUT ------------
function clearSession() {
  token = null;
  currentUser = null;
  currentEmail = null;
  lastReportId = null;
  analysisCompleted = false;

  localStorage.removeItem("heart_ai_token");
  localStorage.removeItem("heart_ai_user");
  localStorage.removeItem("heart_ai_email");
}

function logoutUser() {
  clearSession();

  if (clockInterval) {
    clearInterval(clockInterval);
    clockInterval = null;
  }

  resetUpload();
  closeSidebar();
  closeReportModal();
  showAuthScreen();
  prefillLogin();
}

// ------------ CLOCK ------------
function startClock() {
  const target = document.getElementById("currentDateTimeValue");
  if (!target) return;

  if (clockInterval) clearInterval(clockInterval);

  const formatter = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const tick = () => (target.textContent = formatter.format(new Date()));
  tick();
  clockInterval = setInterval(tick, 1000);
}

// ------------ LOCAL TIME FORMAT (FIXED) ------------
function formatLocalDateTime(isoString) {
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return "--";

  const datePart = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "2-digit",
    year: "numeric",
  }).format(d); // e.g., "Jan 20, 2026"

  const timePart = new Intl.DateTimeFormat("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(d); // e.g., "06:01 AM"

  return `${datePart} ${timePart}`; // "Jan 20, 2026 06:01 AM"
}

// ------------ UI HELPERS ------------
function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function setAttr(id, attr, value) {
  const el = document.getElementById(id);
  if (el) el.setAttribute(attr, value);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function confidenceLabel(conf) {
  if (conf >= 90) return "High Confidence";
  if (conf >= 70) return "Good Confidence";
  if (conf >= 50) return "Moderate";
  return "Low";
}

function confidenceBarColor(severity) {
  const s = (severity || "").toLowerCase();
  if (s.includes("high")) return "bg-rose-warm";
  if (s.includes("healthy")) return "bg-sage";
  return "bg-amber-warm";
}

function severityLabel(severity) {
  if (!severity) return "Unknown";
  if (severity === "Healthy") return "Normal";
  if (severity === "Low Risk") return "Attention";
  if (severity === "High Risk") return "High Risk";
  return severity;
}

function severityDotColor(severity) {
  if (severity === "Healthy") return "bg-sage";
  if (severity === "Low Risk") return "bg-amber-warm";
  if (severity === "High Risk") return "bg-rose-warm";
  return "bg-warm-500";
}

function severityPillClasses(severity) {
  if (severity === "Healthy") {
    return "inline-flex items-center gap-2 px-4 py-2 bg-sage-soft text-sage rounded-full text-sm font-semibold border border-sage";
  }
  if (severity === "Low Risk") {
    return "inline-flex items-center gap-2 px-4 py-2 bg-amber-soft text-amber-warm rounded-full text-sm font-semibold";
  }
  if (severity === "High Risk") {
    return "inline-flex items-center gap-2 px-4 py-2 bg-rose-soft text-rose-warm rounded-full text-sm font-semibold border border-rose";
  }
  return "inline-flex items-center gap-2 px-4 py-2 bg-warm-dark text-warm-400 rounded-full text-sm font-semibold border border-warm";
}

function setSeverityBadge(el, severity) {
  if (!el) return;

  const label = severityLabel(severity);

  if (severity === "Healthy") {
    el.className = "inline-flex items-center gap-2 px-5 py-2.5 bg-sage-soft text-sage rounded-full text-base font-bold border border-sage";
    el.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-sage"></span>${escapeHtml(label)}`;
  } else if (severity === "Low Risk") {
    el.className = "inline-flex items-center gap-2 px-5 py-2.5 bg-amber-soft text-amber-warm rounded-full text-base font-bold border border-warm";
    el.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-amber-warm"></span>${escapeHtml(label)}`;
  } else if (severity === "High Risk") {
    el.className = "inline-flex items-center gap-2 px-5 py-2.5 bg-rose-soft text-rose-warm rounded-full text-base font-bold border border-rose";
    el.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-rose-warm"></span>${escapeHtml(label)}`;
  } else {
    el.className = "inline-flex items-center gap-2 px-5 py-2.5 bg-warm-dark text-warm-400 rounded-full text-base font-bold border border-warm";
    el.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-warm-500"></span>${escapeHtml(label)}`;
  }
}

async function safeJson(res) {
  try {
    return await res.json();
  } catch {
    return null;
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// expose to inline handlers
window.toggleAuth = toggleAuth;
window.showSection = showSection;
window.handleDragOver = handleDragOver;
window.handleDragLeave = handleDragLeave;
window.handleDrop = handleDrop;
window.handleFileSelect = handleFileSelect;
window.removeFile = removeFile;
window.resetUpload = resetUpload;
window.startAnalysis = startAnalysis;
window.openSidebar = openSidebar;
window.closeSidebar = closeSidebar;
window.logoutUser = logoutUser;
window.closeReportModal = closeReportModal;
window.openReportModalById = openReportModalById;