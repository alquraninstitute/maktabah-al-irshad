/* Maktabah Al-Irshad — Admin Panel
   Wired to the real API (see backend/API.md). No fake data.
   Token lives in sessionStorage only. */
"use strict";

const API = "/api/v1";
const TOKEN_KEY = "mi_admin_token";
const STATUSES = [
  { v: "draft", ur: "مسودہ", en: "Draft" },
  { v: "review", ur: "زیرِ جائزہ", en: "Under Review" },
  { v: "published", ur: "شائع شدہ", en: "Published" },
  { v: "archived", ur: "محفوظ شدہ", en: "Archived" },
];
const statusLabel = (s) => {
  const f = STATUSES.find((x) => x.v === s);
  return f ? `${f.ur} · ${f.en}` : s;
};

/* ---------------- section definitions ----------------
   field types: text, textarea, date, number, select(status), checkbox, file
   file fields carry uploadType (POST /uploads type) and are stored as
   file_path (+ file_size/mime) on the item. */
const SECTIONS = {
  biography: {
    title: "سوانح حیات", titleEn: "Biography", endpoint: "biography",
    addLabel: "نیا باب شامل کریں", editLabel: "باب میں ترمیم",
    fields: [
      { name: "chapter_no", label: "باب نمبر", en: "Chapter no.", type: "number", required: true },
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "description", label: "مختصر تعارف", en: "Short description", type: "textarea" },
      { name: "body", label: "متن", en: "Body text", type: "textarea" },
      { name: "photo_path", label: "تصویر (باب کی)", en: "Chapter photo", type: "file", uploadType: "biography_photo" },
      { name: "sort_order", label: "ترتیب (sort order)", en: "Sort order", type: "number", hint: "کم نمبر پہلے دکھایا جاتا ہے۔ Lower numbers appear first." },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `باب ${it.chapter_no ?? "—"} · ترتیب ${it.sort_order ?? 0} · ${fmtDate(it.created_at)}`,
    titleOf: (it) => it.title,
  },
  "biography-attachments": {
    title: "سوانح حیات — منسلکات", titleEn: "Biography Attachments", endpoint: "biography-attachments",
    addLabel: "نیا منسلک شامل کریں", editLabel: "منسلک میں ترمیم",
    fields: [
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "file_path", label: "پی ڈی ایف فائل", en: "PDF file", type: "file", uploadType: "biography_pdf", mainFile: true },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.file_path ? "📄 " + baseName(it.file_path) + " · " : ""}${fmtSize(it.file_size)} · ${fmtDate(it.created_at)}`,
    titleOf: (it) => it.title,
  },
  audio: {
    title: "آڈیو", titleEn: "Audio", endpoint: "audio",
    addLabel: "نیا آڈیو شامل کریں", editLabel: "آڈیو میں ترمیم",
    fields: [
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "topic", label: "موضوع", en: "Topic", type: "text" },
      { name: "file_path", label: "آڈیو فائل (MP3 / M4A / WAV)", en: "Audio file", type: "file", uploadType: "audio", mainFile: true },
      { name: "duration_seconds", label: "مدت (سیکنڈ)", en: "Duration (seconds)", type: "number", hint: "اپ لوڈ سے مدت خودکار نہیں نکلتی — یہاں درج کریں۔ Duration is not auto-detected; enter it here." },
      { name: "published_date", label: "اشاعت کی تاریخ", en: "Published date", type: "date" },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.topic ? "موضوع: " + it.topic + " · " : ""}${it.duration_seconds ? fmtDuration(it.duration_seconds) + " · " : ""}${it.file_path ? "🎵 " + baseName(it.file_path) + " · " + fmtSize(it.file_size) + " · " : ""}${fmtDate(it.published_date || it.created_at)}`,
    titleOf: (it) => it.title,
  },
  video: {
    title: "ویڈیو", titleEn: "Video", endpoint: "videos",
    addLabel: "نیا ویڈیو شامل کریں", editLabel: "ویڈیو میں ترمیم",
    fields: [
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "file_path", label: "ویڈیو فائل (MP4 / WebM)", en: "Video file (upload)", type: "file", uploadType: "video", mainFile: true },
      { name: "stream_url", label: "یا اسٹریمنگ لنک (YouTube وغیرہ)", en: "or streaming URL", type: "text", hint: "فائل اپ لوڈ کریں یا اسٹریمنگ لنک دیں۔ Upload a file OR paste a streaming URL." },
      { name: "thumbnail_path", label: "تھمب نیل (تصویر)", en: "Thumbnail image", type: "file", uploadType: "cover" },
      { name: "duration_seconds", label: "مدت (سیکنڈ)", en: "Duration (seconds)", type: "number", hint: "اپ لوڈ سے مدت خودکار نہیں نکلتی — یہاں درج کریں۔" },
      { name: "published_date", label: "اشاعت کی تاریخ", en: "Published date", type: "date" },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.stream_url ? "🔗 اسٹریمنگ · " : ""}${it.file_path ? "🎬 " + baseName(it.file_path) + " · " + fmtSize(it.file_size) + " · " : ""}${it.duration_seconds ? fmtDuration(it.duration_seconds) + " · " : ""}${fmtDate(it.published_date || it.created_at)}`,
    titleOf: (it) => it.title,
  },
  books: {
    title: "کتب", titleEn: "Books", endpoint: "books",
    addLabel: "نئی کتاب شامل کریں", editLabel: "کتاب میں ترمیم",
    fields: [
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "author", label: "مصنف", en: "Author", type: "text" },
      { name: "intro", label: "تعارف", en: "Intro", type: "textarea" },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "cover_path", label: "سرورق (تصویر)", en: "Cover image", type: "file", uploadType: "cover" },
      { name: "published_info", label: "اشاعت کی معلومات", en: "Publication info", type: "text" },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.author ? "مصنف: " + it.author + " · " : ""}${(it.volumes || []).length} جلد(یں) · ${fmtDate(it.created_at)}`,
    titleOf: (it) => it.title,
    hasVolumes: true,
  },
  articles: {
    title: "مضامین", titleEn: "Articles", endpoint: "articles",
    addLabel: "نیا مضمون شامل کریں", editLabel: "مضمون میں ترمیم",
    extraFilters: [
      { name: "category", placeholder: "زمرہ · Category" },
      { name: "source", placeholder: "ماخذ · Source" },
    ],
    fields: [
      { name: "title", label: "عنوان", en: "Title", type: "text", required: true },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "body", label: "مضمون کا متن", en: "Article text", type: "textarea" },
      { name: "category", label: "زمرہ", en: "Category", type: "text" },
      { name: "source", label: "ماخذ", en: "Source", type: "text" },
      { name: "issue_no", label: "شمارہ", en: "Issue no.", type: "text" },
      { name: "page_no", label: "صفحہ", en: "Page no.", type: "text" },
      { name: "pdf_path", label: "اسکین شدہ صفحات / پی ڈی ایف", en: "Scanned pages / PDF", type: "file", uploadType: "article_pdf" },
      { name: "allow_download", label: "ڈاؤن لوڈ کی اجازت", en: "Allow download", type: "checkbox" },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.category ? "زمرہ: " + it.category + " · " : ""}${it.source ? "ماخذ: " + it.source + " · " : ""}${it.issue_no ? "شمارہ " + it.issue_no + " · " : ""}${it.page_no ? "صفحہ " + it.page_no + " · " : ""}${it.pdf_path ? "📄 " + baseName(it.pdf_path) + " · " : ""}${fmtDate(it.created_at)}`,
    titleOf: (it) => it.title,
  },
  testimonials: {
    title: "تاثرات", titleEn: "Testimonials", endpoint: "testimonials",
    addLabel: "نیا تاثر شامل کریں", editLabel: "تاثر میں ترمیم",
    fields: [
      { name: "person_name", label: "نام", en: "Person name", type: "text", required: true },
      { name: "designation", label: "عہدہ / تعارف", en: "Designation", type: "text" },
      { name: "text", label: "تاثر کا متن", en: "Testimonial text", type: "textarea", required: true },
      { name: "title", label: "عنوان", en: "Title", type: "text" },
      { name: "description", label: "تفصیل", en: "Description", type: "textarea" },
      { name: "photo_path", label: "تصویر", en: "Photo", type: "file", uploadType: "testimonial_photo" },
      { name: "approved", label: "منظور شدہ", en: "Approved", type: "checkbox" },
      { name: "status", label: "حالت", en: "Status", type: "status" },
    ],
    meta: (it) => `${it.designation ? it.designation + " · " : ""}${fmtDate(it.created_at)}`,
    titleOf: (it) => `${it.person_name}${it.title ? " — " + it.title : ""}`,
  },
};

/* ---------------- helpers ---------------- */
const $ = (s) => document.querySelector(s);
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const baseName = (p) => String(p || "").split("/").pop();
const fmtDate = (d) => (d ? String(d).slice(0, 10) : "—");
const fmtSize = (n) => (n == null ? "" : n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`);
const fmtDuration = (s) => {
  s = Number(s) || 0;
  const m = Math.floor(s / 60), sec = s % 60;
  return `${m}:${String(sec).padStart(2, "0")}`;
};
/* Section folders (bulk uploads) are served at /media/files/<section>/...;
   single-upload type folders at /media/<type>/... . */
const MEDIA_SECTIONS = new Set(["audio", "video", "books", "articles", "biography", "testimonials"]);
const mediaUrl = (p) => {
  if (!p) return "";
  const s = String(p);
  if (/^https?:\/\//i.test(s) || s.startsWith("blob:") || s.startsWith("data:")) return s;
  if (s.startsWith("/")) return s;
  const rest = s.replace(/^uploads\//, "");
  const first = rest.split("/")[0];
  return MEDIA_SECTIONS.has(first) ? `/media/files/${rest}` : `/media/${rest}`;
};

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(t._tm);
  t._tm = setTimeout(() => (t.hidden = true), 3500);
}

class ApiError extends Error {
  constructor(status, detail) { super(detail); this.status = status; }
}
function parseDetail(data) {
  if (!data) return "Unknown error";
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail))
    return data.detail.map((e) => `${(e.loc || []).slice(-1)[0] || "field"}: ${e.msg}`).join("\n");
  return JSON.stringify(data);
}

async function apiFetch(path, opts = {}) {
  const token = sessionStorage.getItem(TOKEN_KEY);
  const headers = { ...(opts.headers || {}) };
  if (!(opts.body instanceof FormData)) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(API + path, { ...opts, headers });
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    // A 401 from the login endpoint itself means bad credentials — show the
    // server's message, don't treat it as an expired session.
    if (res.status === 401 && path !== "/auth/login") {
      sessionStorage.removeItem(TOKEN_KEY);
      showLogin();
      throw new ApiError(401, "Session expired — please log in again.");
    }
    throw new ApiError(res.status, parseDetail(data));
  }
  return data;
}

/* Upload with XMLHttpRequest so we can show real progress. */
function uploadFile(file, type, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", API + "/uploads");
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new ApiError(xhr.status, parseDetail(data) || `Upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new ApiError(0, "Upload failed — network error"));
    const fd = new FormData();
    fd.append("file", file);
    fd.append("type", type);
    xhr.send(fd);
  });
}

/* ---------------- auth / views ---------------- */
let currentUser = null; // {id, username, role}
const isEditor = () => currentUser && currentUser.role === "editor";

function applyRole() {
  const badge = $("#role-badge");
  const usersNav = $("#nav-users");
  if (!currentUser) { badge.hidden = true; if (usersNav) usersNav.hidden = true; return; }
  badge.hidden = false;
  badge.textContent = currentUser.role === "admin" ? "ایڈمن · Admin" : "ایڈیٹر · Editor";
  badge.className = "badge " + (currentUser.role === "admin" ? "approved" : "pending");
  if (usersNav) usersNav.hidden = currentUser.role !== "admin";
  document.body.classList.toggle("is-editor", currentUser.role === "editor");
  if (currentUser.role !== "admin" && currentSection === "users") navigate("dashboard");
}

function showLogin() {
  $("#login-view").hidden = false;
  $("#app-view").hidden = true;
  $("#login-error").hidden = true;
}
function showApp() {
  $("#login-view").hidden = true;
  $("#app-view").hidden = false;
}

async function checkSession() {
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (!token) { showLogin(); return; }
  try {
    const me = await apiFetch("/auth/me");
    currentUser = me;
    $("#whoami-user").textContent = `${me.username} (${me.role})`;
    applyRole();
    showApp();
    navigate("dashboard");
  } catch { currentUser = null; showLogin(); }
}

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = $("#login-error");
  err.hidden = true;
  const btn = $("#login-btn");
  btn.disabled = true;
  try {
    const data = await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: $("#login-username").value.trim(),
        password: $("#login-password").value,
      }),
    });
    sessionStorage.setItem(TOKEN_KEY, data.access_token);
    $("#login-password").value = "";
    await checkSession();
  } catch (ex) {
    err.textContent = ex.message || "Login failed";
    err.hidden = false;
  } finally { btn.disabled = false; }
});

$("#logout-btn").addEventListener("click", () => {
  sessionStorage.removeItem(TOKEN_KEY);
  currentUser = null;
  showLogin();
  toast("لاگ آؤٹ ہو گیا · Logged out");
});

$("#hamburger").addEventListener("click", () => {
  document.querySelector(".sidebar").classList.toggle("open");
});
document.querySelectorAll(".nav-item").forEach((b) =>
  b.addEventListener("click", () => document.querySelector(".sidebar").classList.remove("open")));

/* ---------------- navigation ---------------- */
let currentSection = "dashboard";
let bioSub = "biography"; // biography | biography-attachments
const listState = {}; // per-section: {page, q, status, extras}

function navState(key) {
  if (!listState[key]) listState[key] = { page: 1, q: "", status: "", extras: {} };
  return listState[key];
}

function navigate(section) {
  if (section === "users" && isEditor()) { toast("صرف ایڈمن · Admins only"); return; }
  currentSection = section;
  document.querySelectorAll(".nav-item").forEach((b) =>
    b.classList.toggle("active", b.dataset.section === section));
  const isList = !["dashboard", "settings", "upload", "files", "users"].includes(section);
  $("#section-dashboard").hidden = section !== "dashboard";
  $("#section-settings").hidden = section !== "settings";
  $("#section-upload").hidden = section !== "upload";
  $("#section-files").hidden = section !== "files";
  $("#section-users").hidden = section !== "users";
  $("#section-list").hidden = !isList;
  if (section === "dashboard") {
    $("#page-title").textContent = "ڈیش بورڈ";
    $("#page-title-en").textContent = "Dashboard";
    loadDashboard();
  } else if (section === "settings") {
    $("#page-title").textContent = "ترتیبات";
    $("#page-title-en").textContent = "Settings";
  } else if (section === "upload") {
    $("#page-title").textContent = "اپ لوڈ";
    $("#page-title-en").textContent = "Bulk / Folder Upload";
    initUploadSection();
  } else if (section === "files") {
    $("#page-title").textContent = "فائلز";
    $("#page-title-en").textContent = "File Manager";
    loadFiles();
  } else if (section === "users") {
    $("#page-title").textContent = "صارفین";
    $("#page-title-en").textContent = "Users";
    loadUsers();
  } else {
    const key = section === "biography" ? bioSub : section;
    const cfg = SECTIONS[key];
    $("#page-title").textContent = cfg.title;
    $("#page-title-en").textContent = cfg.titleEn;
    $("#bio-subtabs").hidden = section !== "biography";
    document.querySelectorAll("#bio-subtabs .subtab").forEach((b) =>
      b.classList.toggle("active", b.dataset.bio === bioSub));
    $("#add-btn").textContent = `＋ ${cfg.addLabel} · Add new`;
    renderExtraFilters(cfg);
    loadList(key);
  }
}

document.querySelectorAll(".nav-item").forEach((b) =>
  b.addEventListener("click", () => navigate(b.dataset.section)));
document.querySelectorAll("#bio-subtabs .subtab").forEach((b) =>
  b.addEventListener("click", () => { bioSub = b.dataset.bio; navigate("biography"); }));

function renderExtraFilters(cfg) {
  const box = $("#extra-filters");
  box.innerHTML = "";
  (cfg.extraFilters || []).forEach((f) => {
    const inp = document.createElement("input");
    inp.type = "text";
    inp.placeholder = f.placeholder;
    inp.value = navState(currentSectionKey()).extras[f.name] || "";
    inp.addEventListener("input", () => {
      navState(currentSectionKey()).extras[f.name] = inp.value.trim();
      navState(currentSectionKey()).page = 1;
      debounceLoad();
    });
    box.appendChild(inp);
  });
}
const currentSectionKey = () => (currentSection === "biography" ? bioSub : currentSection);

/* ---------------- dashboard ---------------- */
async function loadDashboard() {
  const grid = $("#stats-grid");
  grid.innerHTML = '<div class="card">لوڈ ہو رہا ہے… Loading…</div>';
  try {
    const s = await apiFetch("/admin/stats");
    const cards = [
      ["audio", "آڈیو", "Audio"], ["videos", "ویڈیو", "Video"], ["books", "کتب", "Books"],
      ["articles", "مضامین", "Articles"], ["testimonials", "تاثرات", "Testimonials"],
      ["biography_chapters", "سوانح حیات — ابواب", "Biography chapters"],
      ["biography_attachments", "سوانح حیات — منسلکات", "Biography attachments"],
    ];
    grid.innerHTML = cards.map(([k, ur, en]) => {
      const c = s[k] || {};
      return `<div class="stat-card"><h3>${ur} <span class="en">${en}</span></h3>
        <div class="stat-total">${c.total ?? 0} <small>کل · total</small></div>
        <div class="stat-break">شائع شدہ Published: <b>${c.published ?? 0}</b> ·
        مسودہ Draft: <b>${c.draft ?? 0}</b> · زیرِ جائزہ Review: <b>${c.review ?? 0}</b> ·
        محفوظ Archived: <b>${c.archived ?? 0}</b></div></div>`;
    }).join("");
    // extra cards: uploaded files + totals by status (extended /admin/stats)
    const extra = [];
    if (s.files) extra.push(`<div class="stat-card"><h3>اپ لوڈ شدہ فائلز <span class="en">Uploaded files</span></h3><div class="stat-total">${s.files.total ?? 0} <small>کل · total</small></div><div class="stat-break">${s.files.unused != null ? `غیر استعمال شدہ Unused: <b>${s.files.unused}</b>` : ""}</div></div>`);
    if (s.by_status) extra.push(`<div class="stat-card"><h3>تمام مواد — حالت کے مطابق <span class="en">All content by status</span></h3><div class="stat-break">شائع شدہ Published: <b>${s.by_status.published ?? 0}</b> · مسودہ Draft: <b>${s.by_status.draft ?? 0}</b> · زیرِ جائزہ Review: <b>${s.by_status.review ?? 0}</b> · محفوظ Archived: <b>${s.by_status.archived ?? 0}</b></div></div>`);
    if (s.pending_approval != null) extra.push(`<div class="stat-card"><h3>منظوری کے منتظر <span class="en">Pending approval</span></h3><div class="stat-total">${s.pending_approval} <small>آئٹم · items</small></div></div>`);
    grid.innerHTML += extra.join("");
    // storage usage vs the R2 free allowance (10 GB) — warning at >=80%,
    // uploads are rejected at 100%. Local backend shows disk usage.
    if (s.storage) {
      const st = s.storage;
      const fmtGB = (n) => (n == null ? "—" : n >= 1073741824 ? `${(n / 1073741824).toFixed(1)} GB` : fmtSize(n));
      const used = fmtGB(st.used_bytes ?? 0);
      const limit = st.limit_bytes ? fmtGB(st.limit_bytes) : "—";
      const pct = st.used_percent ?? 0;
      const warn = st.warning ? `<div class="form-error">⚠️ اسٹوریج ${pct}% بھر چکی ہے · Storage ${pct}% full — جلد جگہ خالی کریں۔</div>` : "";
      const full = st.full ? `<div class="form-error">⛔ اسٹوریج مکمل بھر چکی ہے · Storage is full — نئی اپ لوڈ بند ہے۔</div>` : "";
      grid.innerHTML += `<div class="stat-card"><h3>اسٹوریج <span class="en">Storage (${esc(st.backend || "")})</span></h3><div class="stat-total">${used} <small>/ ${limit}</small></div><div class="stat-break">${pct}% استعمال شدہ · used</div>${warn}${full}</div>`;
    }
    const pb = $("#pending-box");
    if ((s.testimonials_pending ?? 0) > 0) {
      pb.hidden = false;
      pb.innerHTML = `⏳ <b>${s.testimonials_pending}</b> تاثرات منظوری کے منتظر ہیں · testimonials awaiting approval.`;
    } else pb.hidden = true;
    loadRecentUploads();
    loadRecentActivity();
  } catch (ex) {
    grid.innerHTML = `<div class="form-error">${esc(ex.message)}</div>`;
  }
}

/* Recent uploads + recent activity on the dashboard. Both endpoints are
   optional (backend adds them in parallel) — a 404 shows an honest note
   instead of fake numbers. */
async function loadRecentUploads() {
  const box = $("#recent-uploads");
  try {
    const data = await apiFetch("/admin/files?sort=desc&limit=10");
    const items = data.items || data || [];
    if (!items.length) { box.innerHTML = '<p class="muted">ابھی کوئی اپ لوڈ نہیں · No uploads yet.</p>'; return; }
    box.innerHTML = items.map((f) => {
      const name = f.original_path || f.filename || baseName(f.file_path || "");
      const sec = f.section || f.content_type || "";
      return `<div class="recent-row"><span>📄 ${esc(name)}</span><span class="muted">${esc(sec)} · ${fmtSize(f.size ?? f.file_size)} · ${fmtDate(f.created_at || f.uploaded_at)}</span></div>`;
    }).join("");
  } catch (ex) {
    box.innerHTML = `<p class="muted">حالیہ اپ لوڈز دستیاب نہیں (سرور: ${esc(ex.message)}) · Recent uploads not available yet.</p>`;
  }
}

async function loadRecentActivity() {
  const box = $("#recent-activity");
  try {
    const data = await apiFetch("/admin/activity?limit=10");
    const items = data.items || data || [];
    if (!items.length) { box.innerHTML = '<p class="muted">ابھی کوئی سرگرمی نہیں · No activity yet.</p>'; return; }
    box.innerHTML = items.map((a) => {
      const what = a.action || a.event || a.type || "action";
      const who = a.username || a.user || "";
      const detail = a.detail || a.description || a.item_title || "";
      return `<div class="recent-row"><span>${esc(what)}${detail ? " — " + esc(detail) : ""}</span><span class="muted">${esc(who)} · ${fmtDate(a.created_at)}</span></div>`;
    }).join("");
  } catch (ex) {
    box.innerHTML = `<p class="muted">حالیہ سرگرمی دستیاب نہیں (سرور: ${esc(ex.message)}) · Recent activity not available yet.</p>`;
  }
}

/* ---------------- lists ---------------- */
let loadTimer = null;
function debounceLoad() { clearTimeout(loadTimer); loadTimer = setTimeout(() => loadList(currentSectionKey()), 400); }

$("#search-input").addEventListener("input", (e) => {
  const st = navState(currentSectionKey());
  st.q = e.target.value.trim(); st.page = 1; debounceLoad();
});
$("#status-filter").addEventListener("change", (e) => {
  const st = navState(currentSectionKey());
  st.status = e.target.value; st.page = 1; loadList(currentSectionKey());
});
$("#prev-page").addEventListener("click", () => {
  const st = navState(currentSectionKey());
  if (st.page > 1) { st.page--; loadList(currentSectionKey()); }
});
$("#next-page").addEventListener("click", () => {
  const st = navState(currentSectionKey());
  st.page++; loadList(currentSectionKey());
});
$("#add-btn").addEventListener("click", () => openForm(currentSectionKey(), null));

async function loadList(key) {
  const cfg = SECTIONS[key];
  const st = navState(key);
  // keep toolbar in sync when switching sections
  $("#search-input").value = st.q;
  $("#status-filter").value = st.status;
  const body = $("#list-body");
  const errBox = $("#list-error");
  errBox.hidden = true;
  body.innerHTML = '<div class="card">لوڈ ہو رہا ہے… Loading…</div>';
  const params = new URLSearchParams({ page: st.page, per_page: 10 });
  if (st.q) params.set("q", st.q);
  if (st.status) params.set("status", st.status);
  for (const [k, v] of Object.entries(st.extras)) if (v) params.set(k, v);
  try {
    const data = await apiFetch(`/admin/${cfg.endpoint}?${params}`);
    renderList(key, data);
  } catch (ex) {
    body.innerHTML = "";
    errBox.textContent = ex.message || "Failed to load";
    errBox.hidden = false;
  }
}

function renderList(key, data) {
  const cfg = SECTIONS[key];
  const st = navState(key);
  const body = $("#list-body");
  body.innerHTML = "";
  if (!data.items || data.items.length === 0) {
    body.innerHTML = '<div class="empty">کچھ نہیں ملا · Nothing here yet. Use “Add new” to create the first item.</div>';
  }
  (data.items || []).forEach((it) => {
    const row = document.createElement("div");
    row.className = "list-item";
    const approvedBadge = key === "testimonials"
      ? `<span class="badge ${it.approved ? "approved" : "pending"}">${it.approved ? "✓ منظور · Approved" : "⏳ منظوری باقی · Pending"}</span>` : "";
    row.innerHTML = `
      <div class="item-main">
        <div class="item-title">${esc(cfg.titleOf(it))}
          <span class="badge ${it.status}">${esc(statusLabel(it.status))}</span>${approvedBadge}</div>
        <div class="item-meta">${esc(cfg.meta(it))}</div>
      </div>
      <div class="item-actions"></div>`;
    const actions = row.querySelector(".item-actions");
    const addBtn = (label, cls, fn, disabled) => {
      const b = document.createElement("button");
      b.className = `btn btn-sm ${cls || "btn-outline"}`;
      b.textContent = label;
      if (disabled) { b.disabled = true; b.title = "ایڈیٹر شائع شدہ آئٹم حذف نہیں کر سکتا · Editors cannot delete published items"; }
      b.addEventListener("click", fn);
      actions.appendChild(b);
    };
    // Preview (every row): pick the item's main file, else text preview
    const previewPath = it.file_path || it.pdf_path || it.cover_path || it.photo_path || it.thumbnail_path || null;
    const previewMime = it.mime || guessMime(previewPath);
    addBtn("پیش نظارہ · Preview", "btn-outline", () => openPreview({
      title: cfg.titleOf(it), path: previewPath, mime: previewMime,
      text: it.body || it.text || it.description || it.intro || "", isPdf: !!previewPath,
    }));
    addBtn("ترمیم · Edit", "btn-outline", () => openForm(key, it));
    if (key === "biography") {
      addBtn("↑ اوپر", "btn-outline", () => moveChapter(it, -1));
      addBtn("↓ نیچے", "btn-outline", () => moveChapter(it, 1));
    }
    if (key === "testimonials") {
      if (!it.approved) addBtn("منظور کریں · Approve", "btn-gold", () => moderateTestimonial(it.id, "approve"));
      else addBtn("مسترد کریں · Reject", "", () => moderateTestimonial(it.id, "reject"));
    }
    // Editors must not delete published items
    const canDelete = !(isEditor() && it.status === "published");
    addBtn("حذف کریں · Delete", "btn-danger", () => deleteItem(key, it), !canDelete);
    body.appendChild(row);
  });
  $("#page-info").textContent = `صفحہ ${data.page} از ${Math.max(data.pages, 1)} · Page ${data.page} of ${Math.max(data.pages, 1)}`;
  $("#total-info").textContent = `کل ${data.total} آئٹم · ${data.total} item(s)`;
  $("#prev-page").disabled = data.page <= 1;
  $("#next-page").disabled = data.page >= data.pages;
  // clamp: if we paged past the end (e.g. after a delete), go back one page
  if (data.page > data.pages && data.pages > 0) {
    st.page = data.pages;
    loadList(key);
  }
}

function guessMime(p) {
  const ext = String(p || "").split(".").pop().toLowerCase();
  return { pdf: "application/pdf", mp3: "audio/mpeg", m4a: "audio/mp4", wav: "audio/wav", ogg: "audio/ogg", mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime", jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp", txt: "text/plain", md: "text/plain" }[ext] || "";
}

/* Biography chapter reorder: uses POST /admin/biography/reorder when the
   backend provides it; falls back to swapping sort_order via PUT. */
async function moveChapter(item, dir) {
  const key = "biography";
  try {
    const data = await apiFetch(`/admin/${SECTIONS[key].endpoint}?per_page=100`);
    const items = (data.items || []).slice().sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0) || (a.chapter_no ?? 0) - (b.chapter_no ?? 0));
    const idx = items.findIndex((x) => x.id === item.id);
    const swapIdx = idx + dir;
    if (idx < 0 || swapIdx < 0 || swapIdx >= items.length) { toast("اس سمت مزید نہیں · No further in that direction"); return; }
    const reordered = items.slice();
    [reordered[idx], reordered[swapIdx]] = [reordered[swapIdx], reordered[idx]];
    try {
      await apiFetch("/admin/biography/reorder", { method: "POST", body: JSON.stringify({ chapter_ids: reordered.map((x) => x.id) }) });
    } catch (ex) {
      if (ex.status === 404 || ex.status === 405) {
        // fallback: swap sort_order values
        const a = items[idx], b = items[swapIdx];
        await apiFetch(`/admin/biography/${a.id}`, { method: "PUT", body: JSON.stringify({ sort_order: b.sort_order ?? 0 }) });
        await apiFetch(`/admin/biography/${b.id}`, { method: "PUT", body: JSON.stringify({ sort_order: a.sort_order ?? 0 }) });
      } else throw ex;
    }
    toast("ترتیب بدل دی گئی · Order changed");
    loadList(key);
  } catch (ex) { toast("خرابی: " + ex.message); }
}

async function deleteItem(key, it) {
  const cfg = SECTIONS[key];
  if (!confirm(`کیا آپ واقعی حذف کرنا چاہتے ہیں؟\n“${cfg.titleOf(it)}”\nDelete this item permanently?`)) return;
  try {
    await apiFetch(`/admin/${cfg.endpoint}/${it.id}`, { method: "DELETE" });
    toast("حذف کر دیا گیا · Deleted");
    loadList(key);
  } catch (ex) { toast("خرابی: " + ex.message); }
}

async function moderateTestimonial(id, action) {
  try {
    await apiFetch(`/admin/testimonials/${id}/${action}`, { method: "POST" });
    toast(action === "approve" ? "منظور کر دیا گیا · Approved (now public)" : "مسترد کر دیا گیا · Rejected");
    loadList("testimonials");
  } catch (ex) { toast("خرابی: " + ex.message); }
}

/* ---------------- item form (modal) ---------------- */
let editingKey = null, editingId = null, formFiles = {};

function openForm(key, item) {
  const cfg = SECTIONS[key];
  editingKey = key;
  editingId = item ? item.id : null;
  formFiles = {};
  $("#modal-title").textContent = item ? cfg.editLabel : cfg.addLabel;
  $("#form-error").hidden = true;
  const box = $("#form-fields");
  box.innerHTML = "";
  cfg.fields.forEach((f) => {
    const wrap = document.createElement("div");
    wrap.className = "form-field";
    const label = document.createElement("label");
    label.htmlFor = "f-" + f.name;
    label.innerHTML = `${esc(f.label)} <span class="en">${esc(f.en)}${f.required ? " *" : ""}</span>`;
    wrap.appendChild(label);
    let input;
    if (f.type === "textarea") {
      input = document.createElement("textarea");
    } else if (f.type === "status") {
      input = document.createElement("select");
      STATUSES.forEach((s) => {
        const o = document.createElement("option");
        o.value = s.v; o.textContent = `${s.ur} · ${s.en}`;
        input.appendChild(o);
      });
    } else if (f.type === "checkbox") {
      input = document.createElement("input");
      input.type = "checkbox";
      input.style.width = "auto";
    } else if (f.type === "file") {
      input = buildUploadRow(f, item);
      wrap.appendChild(input);
      if (f.hint) { const h = document.createElement("div"); h.className = "field-hint"; h.textContent = f.hint; wrap.appendChild(h); }
      box.appendChild(wrap);
      return;
    } else {
      input = document.createElement("input");
      input.type = f.type === "number" ? "number" : f.type === "date" ? "date" : "text";
    }
    input.id = "f-" + f.name;
    input.name = f.name;
    if (f.required) input.required = true;
    if (item && item[f.name] != null) {
      if (f.type === "checkbox") input.checked = !!item[f.name];
      else if (f.type === "date") input.value = String(item[f.name]).slice(0, 10);
      else input.value = item[f.name];
    } else if (f.type === "status") input.value = "draft";
    else if (f.type === "checkbox") input.checked = f.name === "allow_download";
    wrap.appendChild(input);
    if (f.hint) { const h = document.createElement("div"); h.className = "field-hint"; h.textContent = f.hint; wrap.appendChild(h); }
    box.appendChild(wrap);
  });
  // volumes box (books, edit only)
  const vb = $("#volumes-box");
  if (cfg.hasVolumes && item) {
    vb.hidden = false;
    loadVolumes(item.id);
  } else vb.hidden = true;
  $("#modal").hidden = false;
}

function buildUploadRow(field, item) {
  const row = document.createElement("div");
  row.className = "upload-row";
  const input = document.createElement("input");
  input.type = "file";
  input.id = "f-" + field.name;
  input.name = field.name;
  const prog = document.createElement("div");
  prog.className = "upload-progress";
  prog.innerHTML = "<div></div>";
  prog.style.display = "none";
  const status = document.createElement("div");
  status.className = "upload-status";
  const existing = item && item[field.name];
  if (existing) {
    formFiles[field.name] = { file_path: item[field.name], file_size: item.file_size || null, mime: item.mime || null };
    const a = document.createElement("a");
    a.href = mediaUrl(item[field.name]);
    a.target = "_blank";
    a.textContent = "موجودہ فائل: " + baseName(item[field.name]);
    status.appendChild(a);
  }
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    prog.style.display = "block";
    prog.firstElementChild.style.width = "0%";
    status.textContent = "اپ لوڈ ہو رہا ہے… Uploading…";
    try {
      const res = await uploadFile(file, field.uploadType, (pct) => {
        prog.firstElementChild.style.width = pct + "%";
      });
      formFiles[field.name] = { file_path: res.file_path, file_size: res.file_size, mime: res.mime };
      status.innerHTML = "";
      const a = document.createElement("a");
      a.href = res.url; a.target = "_blank";
      a.textContent = `✓ اپ لوڈ مکمل: ${res.filename} (${fmtSize(res.file_size)})`;
      status.appendChild(a);
    } catch (ex) {
      status.textContent = "خرابی: " + ex.message;
      prog.style.display = "none";
    }
  });
  row.appendChild(input);
  row.appendChild(prog);
  row.appendChild(status);
  return row;
}

$("#item-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const cfg = SECTIONS[editingKey];
  const errBox = $("#form-error");
  errBox.hidden = true;
  const saveBtn = $("#form-save");
  saveBtn.disabled = true;
  const body = {};
  cfg.fields.forEach((f) => {
    if (f.type === "file") {
      const up = formFiles[f.name];
      if (up) {
        body[f.name] = up.file_path;
        // only the section's main file carries size/mime on the item
        if (f.mainFile) {
          if (up.file_size != null) body.file_size = up.file_size;
          if (up.mime) body.mime = up.mime;
        }
      }
      return;
    }
    const el = document.getElementById("f-" + f.name);
    if (!el) return;
    if (f.type === "checkbox") body[f.name] = el.checked;
    else if (f.type === "number") body[f.name] = el.value === "" ? null : Number(el.value);
    else body[f.name] = el.value === "" ? null : el.value;
  });
  // drop nulls on create so server defaults apply; keep explicit nulls out on update too
  for (const k of Object.keys(body)) if (body[k] === null) delete body[k];
  try {
    let saved;
    if (editingId) saved = await apiFetch(`/admin/${cfg.endpoint}/${editingId}`, { method: "PUT", body: JSON.stringify(body) });
    else saved = await apiFetch(`/admin/${cfg.endpoint}`, { method: "POST", body: JSON.stringify(body) });
    $("#modal").hidden = true;
    toast(editingId ? "محفوظ کر دیا گیا · Saved" : "شامل کر دیا گیا · Created");
    // if it was a new book, reopen in edit mode so volumes can be added
    if (!editingId && cfg.hasVolumes && saved && saved.id) {
      openForm(editingKey, saved);
      toast("کتاب بن گئی — اب جلدیں شامل کریں · Book created — now add volumes");
    }
    loadList(editingKey);
  } catch (ex) {
    errBox.textContent = ex.message || "Save failed";
    errBox.hidden = false;
  } finally { saveBtn.disabled = false; }
});

$("#modal-close").addEventListener("click", () => { $("#modal").hidden = true; });
$("#form-cancel").addEventListener("click", () => { $("#modal").hidden = true; });
$("#modal").addEventListener("click", (e) => { if (e.target === $("#modal")) $("#modal").hidden = true; });

/* ---------------- book volumes ---------------- */
let volUpload = null;
async function loadVolumes(bookId) {
  const list = $("#volumes-list");
  list.innerHTML = "لوڈ ہو رہا ہے…";
  try {
    const data = await apiFetch(`/admin/books/${bookId}/volumes?per_page=100`);
    list.innerHTML = "";
    if (!data.items.length) list.innerHTML = '<p class="muted">ابھی کوئی جلد نہیں · No volumes yet.</p>';
    data.items.forEach((v) => {
      const row = document.createElement("div");
      row.className = "vol-item";
      row.innerHTML = `<div class="item-main"><b>جلد ${v.volume_no} — ${esc(v.title)}</b>
        <div class="item-meta">${v.file_path ? "📄 " + esc(baseName(v.file_path)) + " · " + fmtSize(v.file_size) + " · " : ""}${v.pages ? v.pages + " صفحات · pages · " : ""}${fmtDate(v.created_at)}</div></div>`;
      const del = document.createElement("button");
      del.className = "btn btn-sm btn-danger";
      del.textContent = "حذف · Delete";
      del.addEventListener("click", async () => {
        if (isEditor()) { toast("ایڈیٹر جلد حذف نہیں کر سکتا · Editors cannot delete volumes"); return; }
        if (!confirm("یہ جلد حذف کر دی جائے؟ Delete this volume?")) return;
        await apiFetch(`/admin/volumes/${v.id}`, { method: "DELETE" });
        loadVolumes(bookId);
      });
      row.appendChild(del);
      list.appendChild(row);
    });
  } catch (ex) { list.innerHTML = `<div class="form-error">${esc(ex.message)}</div>`; }
}

// volume PDF upload row
(function initVolumeUpload() {
  const row = $("#vol-upload-row");
  const input = document.createElement("input");
  input.type = "file";
  input.accept = ".pdf";
  const prog = document.createElement("div");
  prog.className = "upload-progress"; prog.innerHTML = "<div></div>"; prog.style.display = "none";
  const status = document.createElement("div");
  status.className = "upload-status";
  status.textContent = "پی ڈی ایف منتخب کریں · Choose a PDF (optional)";
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    prog.style.display = "block";
    status.textContent = "اپ لوڈ ہو رہا ہے… Uploading…";
    try {
      const res = await uploadFile(file, "book_pdf", (p) => (prog.firstElementChild.style.width = p + "%"));
      volUpload = res;
      status.textContent = `✓ ${res.filename} (${fmtSize(res.file_size)})`;
    } catch (ex) { status.textContent = "خرابی: " + ex.message; prog.style.display = "none"; }
  });
  row.appendChild(input); row.appendChild(prog); row.appendChild(status);
})();

$("#volume-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errBox = $("#vol-error");
  errBox.hidden = true;
  const body = {
    volume_no: Number($("#vol-no").value),
    title: $("#vol-title").value.trim(),
    pages: $("#vol-pages").value === "" ? null : Number($("#vol-pages").value),
  };
  if (volUpload) {
    body.file_path = volUpload.file_path;
    body.file_size = volUpload.file_size;
    body.mime = volUpload.mime;
  }
  try {
    await apiFetch(`/admin/books/${editingId}/volumes`, { method: "POST", body: JSON.stringify(body) });
    $("#vol-no").value = ""; $("#vol-title").value = ""; $("#vol-pages").value = "";
    volUpload = null;
    loadVolumes(editingId);
    toast("جلد شامل کر دی گئی · Volume added");
  } catch (ex) {
    errBox.textContent = ex.message || "Failed to add volume";
    errBox.hidden = false;
  }
});

/* ---------------- confirm modal ---------------- */
let confirmResolve = null;
function askConfirm(title, textHtml) {
  return new Promise((resolve) => {
    confirmResolve = resolve;
    $("#confirm-title").textContent = title;
    $("#confirm-text").innerHTML = textHtml;
    $("#confirm-modal").hidden = false;
  });
}
$("#confirm-cancel").addEventListener("click", () => { $("#confirm-modal").hidden = true; if (confirmResolve) confirmResolve(false); });
$("#confirm-ok").addEventListener("click", () => { $("#confirm-modal").hidden = true; if (confirmResolve) confirmResolve(true); });
$("#confirm-modal").addEventListener("click", (e) => { if (e.target === $("#confirm-modal")) { $("#confirm-modal").hidden = true; if (confirmResolve) confirmResolve(false); } });

/* ---------------- preview modal ---------------- */
let previewFontSize = 20, previewZoom = 1;
function closePreview() { $("#preview-modal").hidden = true; $("#preview-body").innerHTML = ""; }
$("#preview-close").addEventListener("click", closePreview);
$("#preview-close2").addEventListener("click", closePreview);
$("#preview-modal").addEventListener("click", (e) => { if (e.target === $("#preview-modal")) closePreview(); });
$("#preview-font-minus").addEventListener("click", () => { previewFontSize = Math.max(12, previewFontSize - 2); applyTextSize(); });
$("#preview-font-plus").addEventListener("click", () => { previewFontSize = Math.min(36, previewFontSize + 2); applyTextSize(); });
$("#preview-zoom-out").addEventListener("click", () => { previewZoom = Math.max(0.5, previewZoom - 0.25); applyZoom(); });
$("#preview-zoom-in").addEventListener("click", () => { previewZoom = Math.min(3, previewZoom + 0.25); applyZoom(); });
function applyTextSize() { const el = $("#preview-text"); if (el) el.style.fontSize = previewFontSize + "px"; }
function applyZoom() { const el = $("#preview-img"); if (el) el.style.transform = `scale(${previewZoom})`; }

function openPreview({ title, path, mime, text, isPdf }) {
  const body = $("#preview-body");
  const tools = $("#preview-tools");
  const reader = $("#preview-reader");
  const dl = $("#preview-download");
  previewZoom = 1; previewFontSize = 20;
  $("#preview-title").textContent = title || "پیش نظارہ · Preview";
  tools.hidden = true;
  reader.hidden = true;
  body.innerHTML = "";
  const url = path ? mediaUrl(path) : "";
  dl.href = url || "#";
  dl.style.display = url ? "" : "none";
  const m = (mime || "").toLowerCase();
  if (path && (m === "application/pdf" || String(path).toLowerCase().endsWith(".pdf"))) {
    // PDF: native embed + link out to the existing PDF.js book reader
    // (pages/book-reader.html supports ?src=<pdf url>).
    body.innerHTML = `<iframe src="${esc(url)}" class="preview-pdf" title="PDF preview"></iframe>`;
    reader.hidden = false;
    reader.href = `../pages/book-reader.html?src=${encodeURIComponent(url)}`;
  } else if (path && m.startsWith("audio/")) {
    body.innerHTML = `<audio controls preload="metadata" src="${esc(url)}" class="preview-media"></audio><p class="muted">آڈیو پریویو — play / pause / seek / duration نیچے کنٹرول سے۔</p>`;
  } else if (path && m.startsWith("video/")) {
    body.innerHTML = `<video controls preload="metadata" src="${esc(url)}" class="preview-media"></video><p class="muted">ویڈیو پریویو — fullscreen اور volume کنٹرول دستیاب ہیں۔</p>`;
  } else if (path && m.startsWith("image/")) {
    tools.hidden = false;
    body.innerHTML = `<div class="preview-img-wrap"><img id="preview-img" src="${esc(url)}" alt="preview"></div>`;
  } else if (text) {
    tools.hidden = false;
    body.innerHTML = `<div id="preview-text" class="preview-text" dir="rtl" style="font-size:${previewFontSize}px">${esc(text).replace(/\n/g, "<br>")}</div>`;
  } else if (path && (m.startsWith("text/") || /\.(txt|md|csv)$/i.test(path))) {
    tools.hidden = false;
    body.innerHTML = `<div id="preview-text" class="preview-text" dir="rtl" style="font-size:${previewFontSize}px">متن فائل — ڈاؤن لوڈ کر کے دیکھیں۔<br><span class="en">Text file — use Download to view the full text.</span></div>`;
  } else {
    body.innerHTML = '<p class="muted">اس آئٹم کے لیے کوئی پریویو دستیاب نہیں · No preview available for this item.</p>';
  }
  $("#preview-modal").hidden = false;
}

/* ---------------- bulk / folder upload ---------------- */
const UPLOAD_SECTIONS = [
  { key: "biography", ur: "سوانح حیات", en: "Biography" },
  { key: "audio", ur: "آڈیو بیانات", en: "Audio" },
  { key: "video", ur: "ویڈیو بیانات", en: "Video" },
  { key: "books", ur: "کتب", en: "Books" },
  { key: "articles", ur: "مضامین", en: "Articles" },
  { key: "testimonials", ur: "تاثرات", en: "Testimonials" },
];
let bulkSection = null;
let bulkFiles = []; // [{file, relPath, status, message, contentId, contentType}]
let bulkInitDone = false;

function initUploadSection() {
  const box = $("#upload-sections");
  box.innerHTML = "";
  UPLOAD_SECTIONS.forEach((s) => {
    const b = document.createElement("button");
    b.className = "btn btn-outline section-pick" + (bulkSection === s.key ? " picked" : "");
    b.type = "button";
    b.textContent = `${s.ur} · ${s.en}`;
    b.addEventListener("click", () => { bulkSection = s.key; initUploadSection(); refreshBulkState(); });
    box.appendChild(b);
  });
  refreshBulkState();
  if (bulkInitDone) return;
  bulkInitDone = true;
  const dz = $("#dropzone");
  ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("dragging"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("dragging"); }));
  dz.addEventListener("drop", (e) => { addBulkFiles(e.dataTransfer.files); });
  dz.addEventListener("keydown", (e) => { if (e.key === "Enter") $("#bulk-files").click(); });
  $("#bulk-files").addEventListener("change", (e) => { addBulkFiles(e.target.files); e.target.value = ""; });
  $("#bulk-folder").addEventListener("change", (e) => { addBulkFiles(e.target.files); e.target.value = ""; });
  $("#bulk-clear").addEventListener("click", () => { bulkFiles = []; renderBulkList(); refreshBulkState(); $("#bulk-results").innerHTML = ""; $("#bulk-error").hidden = true; });
  $("#bulk-start").addEventListener("click", startBulkUpload);
}

function addBulkFiles(fileList) {
  const err = $("#bulk-error");
  if (!bulkSection) {
    err.textContent = "پہلے سیکشن منتخب کریں — فائلیں منتخب کرنے سے پہلے اوپر سے ایک سیکشن چنیں۔\nPlease pick a section first.";
    err.hidden = false;
    return;
  }
  err.hidden = true;
  for (const f of fileList) {
    bulkFiles.push({ file: f, relPath: f.webkitRelativePath || f.name, status: "queued", message: "" });
  }
  renderBulkList();
  refreshBulkState();
}

function refreshBulkState() {
  const hasSection = !!bulkSection;
  const count = bulkFiles.length;
  $("#bulk-count").textContent = hasSection
    ? (count ? `${count} فائل(یں) منتخب · ${count} file(s) selected — سیکشن: ${UPLOAD_SECTIONS.find((s) => s.key === bulkSection).ur}` : "کوئی فائل منتخب نہیں · No files selected yet.")
    : "⚠️ پہلے اوپر سے سیکشن منتخب کریں · Pick a section above first.";
  $("#bulk-start").disabled = !hasSection || count === 0 || bulkFiles.some((x) => x.status === "uploading");
  document.querySelectorAll(".section-pick").forEach((b, i) => b.classList.toggle("picked", UPLOAD_SECTIONS[i].key === bulkSection));
}

function renderBulkList() {
  const box = $("#bulk-list");
  box.innerHTML = "";
  bulkFiles.forEach((item, i) => {
    const row = document.createElement("div");
    row.className = "bulk-row";
    const statusLabel = { queued: "⏳ قطار میں · Queued", uploading: "⬆️ اپ لوڈ ہو رہا ہے… · Uploading…", done: "✓ مکمل · Done", duplicate: "⚠️ ڈپلیکیٹ · Duplicate", failed: "✗ ناکام · Failed" }[item.status];
    row.innerHTML = `<div class="item-main"><b>${esc(item.relPath)}</b> <span class="muted">(${fmtSize(item.file.size)})</span>
      <div class="item-meta">${esc(statusLabel)}${item.message ? " — " + esc(item.message) : ""}</div>
      <div class="upload-progress"><div style="width:${item.progress || 0}%"></div></div></div>
      <div class="item-actions"></div>`;
    const actions = row.querySelector(".item-actions");
    if (item.status === "failed") {
      const rb = document.createElement("button");
      rb.className = "btn btn-sm btn-gold"; rb.textContent = "دوبارہ کوشش کریں · Retry";
      rb.addEventListener("click", () => retryBulkFile(i));
      actions.appendChild(rb);
    }
    if (item.status === "done" && item.contentId) {
      const eb = document.createElement("button");
      eb.className = "btn btn-sm btn-outline"; eb.textContent = "ترمیم کریں · Edit draft";
      eb.addEventListener("click", async () => {
        try {
          const data = await apiFetch(`/admin/${bulkSectionEndpoint(item.contentType)}/${item.contentId}`);
          navigate(item.contentType === "biography" ? "biography" : item.contentType);
          openForm(currentSectionKey(), data);
        } catch (ex) { toast("خرابی: " + ex.message); }
      });
      actions.appendChild(eb);
    }
    box.appendChild(row);
  });
}

function bulkSectionEndpoint(contentType) {
  return { biography: "biography", audio: "audio", video: "videos", books: "books", articles: "articles", testimonials: "testimonials" }[contentType] || contentType;
}

/* Upload one file via XHR (real per-file progress) to the bulk endpoint. */
function bulkUploadOne(item) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", API + "/admin/uploads/bulk");
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) { item.progress = Math.round((e.loaded / e.total) * 100); renderBulkList(); updateBulkOverall(); }
    };
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) {
        const r = data && Array.isArray(data.results) ? data.results[0] : null;
        if (!r) {
          item.status = "failed";
          item.message = "سرور سے غیر متوقع جواب · Unexpected server response";
        } else if (r.status === "duplicate") {
          item.status = "duplicate";
          item.message = r.message || "یہ فائل پہلے سے موجود ہے · Already uploaded";
          item.contentId = r.content_id;
          item.contentType = r.content_type || bulkSection;
          item.progress = 100;
        } else if (r.status === "stored") {
          item.status = "done";
          item.message = r.message || "مسودہ بن گیا · Draft created";
          item.contentId = r.content_id;
          item.contentType = r.content_type || bulkSection;
          item.progress = 100;
        } else {
          item.status = "failed";
          item.message = r.message || "اپ لوڈ ناکام · Upload failed";
        }
      } else {
        item.status = "failed";
        item.message = (data && parseDetail(data)) || `اپ لوڈ ناکام (${xhr.status}) · Upload failed (${xhr.status})`;
      }
      resolve();
    };
    xhr.onerror = () => { item.status = "failed"; item.message = "نیٹ ورک خرابی · Network error"; resolve(); };
    const fd = new FormData();
    fd.append("section", bulkSection);
    fd.append("files", item.file);
    fd.append("original_paths", item.relPath);
    xhr.send(fd);
  });
}

function updateBulkOverall() {
  const total = bulkFiles.length;
  if (!total) return;
  const done = bulkFiles.filter((x) => x.status === "done" || x.status === "duplicate").length;
  const avg = Math.round(bulkFiles.reduce((a, x) => a + (x.progress || 0), 0) / total);
  $("#bulk-overall").style.display = "block";
  $("#bulk-overall").firstElementChild.style.width = avg + "%";
  $("#bulk-overall-label").textContent = `${done}/${total} مکمل · done — ${avg}%`;
}

async function startBulkUpload() {
  if (!bulkSection) return;
  const err = $("#bulk-error");
  err.hidden = true;
  $("#bulk-results").innerHTML = "";
  const queue = bulkFiles.filter((x) => x.status === "queued" || x.status === "failed");
  for (const item of queue) {
    item.status = "uploading"; item.progress = 0; item.message = "";
    renderBulkList(); refreshBulkState();
    await bulkUploadOne(item);
    renderBulkList(); updateBulkOverall();
  }
  refreshBulkState();
  const done = bulkFiles.filter((x) => x.status === "done").length;
  const dup = bulkFiles.filter((x) => x.status === "duplicate").length;
  const failed = bulkFiles.filter((x) => x.status === "failed").length;
  const res = $("#bulk-results");
  res.innerHTML = `<div class="card"><h3>نتیجہ · Result</h3>
    <p>✓ مکمل: <b>${done}</b> · ⚠️ ڈپلیکیٹ: <b>${dup}</b> · ✗ ناکام: <b>${failed}</b></p>
    <p class="muted">تمام کامیاب اپ لوڈز <strong>مسودہ (Draft)</strong> ہیں — شائع کرنے کے لیے متعلقہ سیکشن میں جا کر ہر آئٹم کی حالت Published کریں۔</p>
    ${failed ? '<p class="muted">ناکام فائلوں کے لیے ہر قطار پر “دوبارہ کوشش کریں · Retry” بٹن موجود ہے۔</p>' : ""}</div>`;
  if (done || dup) toast("اپ لوڈ مکمل · Upload finished");
}

async function retryBulkFile(i) {
  const item = bulkFiles[i];
  item.status = "uploading"; item.progress = 0; item.message = "";
  renderBulkList();
  await bulkUploadOne(item);
  renderBulkList(); updateBulkOverall(); refreshBulkState();
}

/* ---------------- file manager ---------------- */
const filesState = { page: 1, q: "", section: "", type: "", sort: "created_at_desc" };
let filesInitDone = false;

function loadFiles() {
  if (!filesInitDone) {
    filesInitDone = true;
    const reload = () => { filesState.page = 1; loadFiles(); };
    $("#files-search").addEventListener("input", (e) => { filesState.q = e.target.value.trim(); clearTimeout(loadFiles._t); loadFiles._t = setTimeout(reload, 400); });
    $("#files-section-filter").addEventListener("change", (e) => { filesState.section = e.target.value; reload(); });
    $("#files-type-filter").addEventListener("change", (e) => { filesState.type = e.target.value; reload(); });
    $("#files-sort").addEventListener("change", (e) => { filesState.sort = e.target.value; reload(); });
    $("#files-prev").addEventListener("click", () => { if (filesState.page > 1) { filesState.page--; loadFiles(); } });
    $("#files-next").addEventListener("click", () => { filesState.page++; loadFiles(); });
  }
  const body = $("#files-body");
  const errBox = $("#files-error");
  errBox.hidden = true;
  body.innerHTML = '<div class="card">لوڈ ہو رہا ہے… Loading…</div>';
  const params = new URLSearchParams({ page: filesState.page, limit: 20, sort: filesState.sort });
  if (filesState.q) params.set("search", filesState.q);
  if (filesState.section) params.set("section", filesState.section);
  if (filesState.type) params.set("type", filesState.type);
  apiFetch(`/admin/files?${params}`).then((data) => renderFiles(data)).catch((ex) => {
    body.innerHTML = "";
    errBox.textContent = ex.status === 404
      ? "فائل مینیجر سرور پر ابھی دستیاب نہیں (endpoint /api/v1/admin/files نہیں ملا) · File manager endpoint not on the server yet."
      : (ex.message || "Failed to load files");
    errBox.hidden = false;
  });
}

function renderFiles(data) {
  const body = $("#files-body");
  body.innerHTML = "";
  const items = data.items || [];
  if (!items.length) {
    body.innerHTML = '<div class="empty">کوئی فائل نہیں · No files yet. Use the Upload page to add files.</div>';
  }
  items.forEach((f) => {
    const id = f.id;
    const name = f.original_path || f.filename || baseName(f.file_path || "");
    const linked = f.content_title || f.linked_title || f.content_id || f.linked_item;
    const unused = f.unused === true || f.used === false;
    const row = document.createElement("div");
    row.className = "list-item";
    row.innerHTML = `<div class="item-main">
        <div class="item-title">${esc(name)} ${unused ? '<span class="badge pending">غیر استعمال شدہ · Unused</span>' : ""}</div>
        <div class="item-meta">سیکشن: ${esc(f.section || f.content_type || "—")} · قسم: ${esc(f.content_type || f.mime || f.type || "—")} · سائز: ${fmtSize(f.size ?? f.file_size)} · اپ لوڈ: ${fmtDate(f.created_at || f.uploaded_at)}${linked ? ` · منسلک: ${esc(String(linked))}` : " · منسلک: —"}</div>
      </div><div class="item-actions"></div>`;
    const actions = row.querySelector(".item-actions");
    const addBtn = (label, cls, fn) => {
      const b = document.createElement("button");
      b.className = `btn btn-sm ${cls || "btn-outline"}`; b.textContent = label;
      b.addEventListener("click", fn); actions.appendChild(b);
    };
    const url = f.file_path ? mediaUrl(f.file_path) : (f.url || "");
    addBtn("پیش نظارہ · Preview", "btn-outline", () => openPreview({ title: name, path: f.file_path, mime: f.mime || f.content_type, text: "", isPdf: true }));
    if (url) {
      const dl = document.createElement("a");
      dl.className = "btn btn-sm btn-outline"; dl.textContent = "ڈاؤن لوڈ · Download";
      dl.href = url; dl.download = ""; actions.appendChild(dl);
    }
    addBtn("تبدیل کریں · Replace", "btn-outline", () => replaceFile(id));
    addBtn("حذف کریں · Delete", "btn-danger", () => deleteFile(id, linked));
    body.appendChild(row);
  });
  $("#files-page-info").textContent = `صفحہ ${data.page || filesState.page} از ${Math.max(data.pages || 1, 1)}`;
  $("#files-total").textContent = `کل ${data.total ?? items.length} فائل(یں) · ${data.total ?? items.length} file(s)`;
  $("#files-prev").disabled = (data.page || filesState.page) <= 1;
  $("#files-next").disabled = (data.page || filesState.page) >= (data.pages || 1);
}

function replaceFile(id) {
  const input = document.createElement("input");
  input.type = "file";
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    try {
      const fd = new FormData();
      fd.append("file", file);
      const token = sessionStorage.getItem(TOKEN_KEY);
      const res = await fetch(`${API}/admin/files/${id}/replace`, { method: "POST", headers: token ? { Authorization: `Bearer ${token}` } : {}, body: fd });
      if (!res.ok) { let d = null; try { d = await res.json(); } catch { /* ignore */ } throw new ApiError(res.status, parseDetail(d) || `Replace failed (${res.status})`); }
      toast("فائل تبدیل کر دی گئی · File replaced");
      loadFiles();
    } catch (ex) { toast("خرابی: " + ex.message); }
  });
  input.click();
}

async function deleteFile(id, linked) {
  const ok = await askConfirm("فائل حذف کریں؟ · Delete file?",
    `کیا آپ واقعی یہ فائل حذف کرنا چاہتے ہیں؟<br><span class="en">Delete this file permanently?</span>${linked ? `<br><br>⚠️ یہ فائل منسلک ہے: <b>${esc(String(linked))}</b>` : ""}`);
  if (!ok) return;
  await doDeleteFile(id, false, linked);
}

async function doDeleteFile(id, force, linked) {
  try {
    await apiFetch(`/admin/files/${id}${force ? "?force=true" : ""}`, { method: "DELETE" });
    toast("فائل حذف کر دی گئی · File deleted");
    loadFiles();
  } catch (ex) {
    if (ex.status === 409) {
      // Backend says it is linked to published content — show WHICH item and offer force delete
      const ref = linked || "شائع شدہ مواد · published content";
      const ok = await askConfirm("فائل شائع شدہ مواد سے منسلک ہے · File is linked to published content",
        `یہ فائل شائع شدہ مواد سے منسلک ہے: <b>${esc(String(ref))}</b><br>حذف کرنے سے عوامی ایپ میں وہ مواد ٹوٹ سکتا ہے۔<br><span class="en">Deleting it may break that published item. Delete anyway?</span>`);
      if (ok) await doDeleteFile(id, true, linked);
    } else toast("خرابی: " + ex.message);
  }
}

/* ---------------- users (admin only) ---------------- */
let usersInitDone = false;
function loadUsers() {
  if (isEditor()) { navigate("dashboard"); return; }
  if (!usersInitDone) {
    usersInitDone = true;
    $("#user-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const err = $("#user-error");
      err.hidden = true;
      const body = { username: $("#new-username").value.trim(), password: $("#new-password").value, role: $("#new-role").value };
      try {
        await apiFetch("/admin/users", { method: "POST", body: JSON.stringify(body) });
        e.target.reset();
        toast("صارف بن گیا · User created");
        loadUsers();
      } catch (ex) { err.textContent = ex.message || "Failed to create user"; err.hidden = false; }
    });
  }
  const body = $("#users-body");
  body.innerHTML = '<div class="card">لوڈ ہو رہا ہے… Loading…</div>';
  apiFetch("/admin/users").then((data) => {
    const items = data.items || data || [];
    body.innerHTML = "";
    if (!items.length) body.innerHTML = '<div class="empty">کوئی صارف نہیں · No users.</div>';
    items.forEach((u) => {
      const row = document.createElement("div");
      row.className = "list-item";
      const isSelf = currentUser && u.username === currentUser.username;
      row.innerHTML = `<div class="item-main"><div class="item-title">${esc(u.username)} <span class="badge ${u.role === "admin" ? "approved" : "pending"}">${esc(u.role)}</span>${isSelf ? ' <span class="badge">آپ · You</span>' : ""}</div>
        <div class="item-meta">بنایا گیا: ${fmtDate(u.created_at)}</div></div><div class="item-actions"></div>`;
      const actions = row.querySelector(".item-actions");
      const roleBtn = document.createElement("button");
      roleBtn.className = "btn btn-sm btn-outline";
      roleBtn.textContent = u.role === "admin" ? "ایڈیٹر بنائیں · Make editor" : "ایڈمن بنائیں · Make admin";
      roleBtn.addEventListener("click", async () => {
        try {
          await apiFetch(`/admin/users/${u.id}`, { method: "PUT", body: JSON.stringify({ role: u.role === "admin" ? "editor" : "admin" }) });
          toast("کردار بدل دیا گیا · Role changed");
          loadUsers();
        } catch (ex) { toast("خرابی: " + ex.message); }
      });
      actions.appendChild(roleBtn);
      if (!isSelf) {
        const del = document.createElement("button");
        del.className = "btn btn-sm btn-danger"; del.textContent = "حذف کریں · Delete";
        del.addEventListener("click", async () => {
          const ok = await askConfirm("صارف حذف کریں؟ · Delete user?", `صارف <b>${esc(u.username)}</b> حذف کر دیا جائے؟<br><span class="en">Delete user ${esc(u.username)}?</span>`);
          if (!ok) return;
          try { await apiFetch(`/admin/users/${u.id}`, { method: "DELETE" }); toast("صارف حذف کر دیا گیا · User deleted"); loadUsers(); }
          catch (ex) { toast("خرابی: " + ex.message); }
        });
        actions.appendChild(del);
      }
      body.appendChild(row);
    });
  }).catch((ex) => {
    body.innerHTML = `<div class="form-error">${ex.status === 404 ? "صارفین کا انتظام سرور پر ابھی دستیاب نہیں (endpoint /api/v1/admin/users نہیں ملا) · User management endpoint not on the server yet." : esc(ex.message)}</div>`;
  });
}

/* ---------------- change password ---------------- */
$("#change-pw-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = $("#pw-error"), ok = $("#pw-ok");
  err.hidden = true; ok.hidden = true;
  const cur = $("#pw-current").value, nw = $("#pw-new").value, nw2 = $("#pw-new2").value;
  if (nw !== nw2) { err.textContent = "نیا پاس ورڈ دونوں جگہ ایک جیسا ہونا چاہیے · New passwords do not match."; err.hidden = false; return; }
  if (nw.length < 8) { err.textContent = "نیا پاس ورڈ کم از کم 8 حروف کا ہو · New password must be at least 8 characters."; err.hidden = false; return; }
  try {
    await apiFetch("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: cur, new_password: nw }),
    });
    ok.textContent = "پاس ورڈ تبدیل کر دیا گیا · Password changed.";
    ok.hidden = false;
    e.target.reset();
  } catch (ex) {
    err.textContent = ex.message || "Failed to change password";
    err.hidden = false;
  }
});

/* ---------------- boot ---------------- */
checkSession();
