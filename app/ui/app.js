"use strict";

// The window opens this page at /#<token>; every API call carries it.
const TOKEN = decodeURIComponent(location.hash.slice(1));
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const SIZES = [
  ["SIZE_1_10", "1"], ["SIZE_11_50", "11"], ["SIZE_51_200", "51"], ["SIZE_201_500", "201"],
  ["SIZE_501_1000", "501"], ["SIZE_1001_5000", "1,001"], ["SIZE_5000_PLUS", "5,000+"],
];
const SIZE_TOP = { SIZE_1_10: "10", SIZE_11_50: "50", SIZE_51_200: "200", SIZE_201_500: "500", SIZE_501_1000: "1,000", SIZE_1001_5000: "5,000", SIZE_5000_PLUS: "any size" };
const STAGES = ["discover", "websites", "emails", "excel"];
const SITE_NAME = { wellfound: "Wellfound", apollo: "Apollo" };

const state = {
  view: "home",
  status: null,
  settings: null,
  capCredits: 0,
  lastStage: "",
  logSeen: 0,
  events: [],
  startupOffset: 0,
  pollTimer: 0,
};

/* ------------------------------------------------------------------ api */
async function api(method, path, body) {
  const init = { method, headers: { "X-App-Token": TOKEN } };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, init);
  } catch {
    throw new Error("Startup Finder stopped responding. Close the window and open the app again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(readDetail(data.detail) || `Something went wrong (${res.status}).`);
  return data;
}

function readDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const d = detail[0];
    const field = (d.loc || []).slice(-1)[0];
    return field ? `${String(field).replace(/_/g, " ")}: ${d.msg}` : d.msg;
  }
  return "";
}

// Runs fn with the button disabled, so a double click never sends twice.
async function busy(button, fn) {
  if (button.getAttribute("aria-busy") === "true") return;
  button.setAttribute("aria-busy", "true");
  button.disabled = true;
  try {
    return await fn();
  } finally {
    button.removeAttribute("aria-busy");
    button.disabled = false;
  }
}

let toastTimer = 0;
function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4200);
}

function showError(el, message) {
  el.textContent = message;
  el.hidden = !message;
}

function setStatus(el, message, kind = "") {
  el.textContent = message;
  el.classList.toggle("is-ok", kind === "ok");
  el.classList.toggle("is-bad", kind === "bad");
}

const fmt = (n) => Number(n || 0).toLocaleString("en-US");
const pad2 = (n) => String(Math.max(0, n | 0)).padStart(2, "0");
const plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
const clock = () => new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  for (const c of children) if (c != null) node.append(c);
  return node;
}

/* ---------------------------------------------------------------- views */
function go(view) {
  state.view = view;
  for (const section of $$(".view")) section.hidden = section.id !== `view-${view}`;
  for (const item of $$(".nav-item")) {
    if (item.dataset.view === view) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  $("#main").scrollTop = 0;
  window.scrollTo(0, 0);
  if (view === "startups") loadStartups(true);
  if (view === "runs") loadRuns();
  if (view === "settings") fillSettings();
}

$$(".nav-item").forEach((b) => b.addEventListener("click", () => go(b.dataset.view)));
$$("[data-go]").forEach((b) => b.addEventListener("click", () => go(b.dataset.go)));

/* ------------------------------------------------------------ status/home */
function stageStates(s) {
  const scan = s.scan || {};
  const emails = s.emails || {};
  const hasScan = Object.keys(scan).length > 0;
  const hasEmails = Object.keys(emails).length > 0;
  const states = {};
  const at = STAGES.indexOf(s.stage);
  let reached = -1;
  if (at >= 0) reached = at;
  else if (s.stage === "done") reached = STAGES.length;
  else if (s.stage === "stopped" || s.stage === "error") reached = hasEmails ? 2 : hasScan && scan.discovered > 0 ? 1 : 0;

  STAGES.forEach((name, i) => {
    if (s.stage === "idle") states[name] = "waiting";
    else if (i < reached) states[name] = "done";
    else if (i === reached) states[name] = at >= 0 ? "active" : "attention";
    else states[name] = "waiting";
  });
  if (s.stage !== "idle" && !hasScan && hasEmails) states.discover = states.websites = "skipped";
  if ((s.stage === "excel" || s.stage === "done") && !hasEmails) states.emails = "skipped";
  if (s.needs_attention) states[s.needs_attention.site === "apollo" ? "emails" : "discover"] = "attention";
  return states;
}

function stageDetail(name, st, s) {
  const scan = s.scan || {};
  const em = s.emails || {};
  const num = (n) => el("span", { className: "n", textContent: fmt(n) });
  const line = (...parts) => { const f = document.createDocumentFragment(); f.append(...parts); return f; };
  if (st === "waiting") return line("Waiting");
  if (st === "skipped") return line("Skipped");
  if (st === "attention") return line(s.needs_attention ? "Needs you" : s.stage === "error" ? "Failed here" : "Stopped here");
  const active = st === "active";
  switch (name) {
    case "discover":
      if (active) return line(num(scan.discovered), ` of ${fmt(scan.max_profiles)} found`);
      return line(num(scan.discovered), scan.duplicates_skipped ? ` found, ${fmt(scan.duplicates_skipped)} already seen` : " found");
    case "websites":
      if (active) return line(num(scan.inspected), ` of ${fmt(scan.discovered)} checked`);
      return line(num(scan.new_verified), " new startups");
    case "emails":
      if (active) return line(num(em.handled), ` of ${plural(em.planned, "company", "companies")}`);
      return line(num(em.verified), " verified, ", num(em.guessed), " guessed");
    default:
      return line(active ? "Writing the file" : "Ready");
  }
}

function stageProgress(name, s) {
  const scan = s.scan || {};
  const em = s.emails || {};
  const frac = (a, b) => (b > 0 ? Math.min(1, a / b) : 0);
  if (name === "discover") return frac(scan.discovered, scan.max_profiles);
  if (name === "websites") return frac(scan.inspected, scan.discovered);
  if (name === "emails") return frac(em.handled, em.planned);
  return 0.5;
}

function renderMeter(s) {
  const meter = $("#meter");
  const mode = s.running ? "running" : s.stage === "done" ? "done" : s.stage === "stopped" || s.stage === "error" ? s.stage : "idle";
  meter.dataset.state = mode;
  const states = stageStates(s);
  for (const li of $$(".stage", meter)) {
    const name = li.dataset.stage;
    li.dataset.state = states[name];
    li.style.setProperty("--progress", `${Math.round(stageProgress(name, s) * 100)}%`);
    $(".stage-detail", li).replaceChildren(stageDetail(name, states[name], s));
  }
  const now = new Date();
  $("#pm-date").textContent = `${now.getDate()} ${now.toLocaleString("en-GB", { month: "short" })}`;
  $("#pm-state").textContent = s.needs_attention ? "Needs you"
    : { running: "Working", done: "Done", stopped: "Stopped", error: "Failed", idle: "Ready" }[mode];
  const used = (s.emails || {}).credits || 0;
  $("#reg-used").textContent = pad2(used);
  $("#reg-cap").textContent = pad2(Math.max(state.capCredits, used));
}

function renderAttention(s) {
  const box = $("#attention");
  const need = s.needs_attention;
  box.hidden = !need;
  if (!need) return;
  const name = SITE_NAME[need.site] || need.site;
  $("#attention-title").textContent = `${name} needs you before the run can go on`;
  $("#attention-message").textContent = `${need.message} Open the ${name} window, finish the check there, then press Continue.`;
  $("#attention-open").textContent = `Show the ${name} window`;
  $("#attention-open").dataset.site = need.site;
}

function renderResult(s) {
  const box = $("#result");
  const show = !s.running && ["done", "stopped", "error"].includes(s.stage);
  box.hidden = !show;
  if (!show) return;
  const scan = s.scan || {};
  const em = s.emails || {};
  box.classList.toggle("is-error", s.stage === "error");
  const line = $("#result-line");
  if (s.stage === "done") {
    const parts = [];
    if (Object.keys(scan).length) parts.push(plural(scan.new_verified || 0, "new startup", "new startups"));
    if (Object.keys(em).length) parts.push(`${plural((em.verified || 0) + (em.guessed || 0), "email", "emails")} (${fmt(em.verified)} verified)`);
    line.textContent = parts.length ? `Found ${parts.join(" and ")}.` : "The run finished.";
  } else if (s.stage === "stopped") {
    line.textContent = "The run stopped. Everything it found is saved.";
  } else {
    line.textContent = `The run failed: ${s.error || "unknown error"}. Everything found before this is saved.`;
  }
  const hasFile = Boolean(s.output_path);
  $("#result-open").hidden = !hasFile;
  $("#result-folder").hidden = !hasFile;
}

function renderControls(s) {
  $("#run-controls").hidden = !s.running;
  $("#run-start").disabled = s.running;
  $("#file-start").disabled = s.running;
  $("#resume-banner").hidden = s.running || !s.resumable_scan_id;
  if (!s.running) return;
  const em = s.emails || {};
  const scan = s.scan || {};
  const now = $("#now-line");
  if (s.needs_attention) now.textContent = "Waiting for you";
  else if (s.stage === "emails" && em.current_company) now.replaceChildren("Looking up ", el("b", { textContent: em.current_company }));
  else if (scan.last_profile) now.replaceChildren("Reading ", el("b", { textContent: scan.last_profile.replace(/^https?:\/\/(www\.)?/, "") }));
  else now.textContent = "Starting";
}

const STAGE_EVENT = {
  discover: "Looking for new startups on Wellfound",
  websites: "Checking each startup's website",
  emails: "Finding emails in Apollo",
  excel: "Writing the Excel file",
  done: "Run finished",
  stopped: "Run stopped",
  error: "Run failed",
};

function trackEvents(s) {
  if (s.stage !== state.lastStage && state.lastStage !== "" && STAGE_EVENT[s.stage]) {
    state.events.unshift({ time: clock(), text: STAGE_EVENT[s.stage] });
  }
  state.lastStage = s.stage;
  const logs = (s.emails || {}).logs || [];
  if (logs.length < state.logSeen) state.logSeen = 0;
  for (const raw of logs.slice(state.logSeen)) {
    const m = /^\[(\d\d:\d\d:\d\d)\]\s*(.*)$/.exec(raw);
    state.events.unshift({ time: m ? m[1] : clock(), text: m ? m[2] : raw });
  }
  state.logSeen = logs.length;
  state.events.length = Math.min(state.events.length, 60);
}

function renderLog() {
  if (!state.events.length) return;
  $("#log").replaceChildren(...state.events.map((e) =>
    el("li", {}, el("time", { textContent: e.time }), el("span", { textContent: e.text }))));
}

function render(s) {
  state.status = s;
  trackEvents(s);
  renderMeter(s);
  renderAttention(s);
  renderResult(s);
  renderControls(s);
  renderLog();
}

async function poll() {
  clearTimeout(state.pollTimer);
  try {
    render(await api("GET", "/api/status"));
  } catch (err) {
    showError($("#run-error"), err.message);
  }
  const fast = state.status && state.status.running;
  state.pollTimer = setTimeout(poll, fast ? 1000 : 5000);
}

$("#run-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const newN = Number($("#run-new").value);
  const credits = Number($("#run-credits").value);
  const findEmails = $("#run-emails").checked;
  if (!(newN >= 1 && newN <= 200)) return showError($("#run-error"), "New startups must be between 1 and 200.");
  if (findEmails && !(credits >= 0 && credits <= 100)) return showError($("#run-error"), "Credits must be between 0 and 100.");
  showError($("#run-error"), "");
  busy($("#run-start"), async () => {
    try {
      await api("POST", "/api/run", { new_startups: newN, find_emails: findEmails, credits: findEmails ? credits : 0 });
      startedRun(findEmails ? credits : 0, `Started: up to ${plural(newN, "new startup", "new startups")}`);
    } catch (err) {
      showError($("#run-error"), err.message);
    }
  });
});

function startedRun(cap, text) {
  state.capCredits = cap;
  state.events = [{ time: clock(), text }];
  state.lastStage = "";
  state.logSeen = 0;
  poll();
}

$("#run-emails").addEventListener("change", () => { $("#run-credits").disabled = !$("#run-emails").checked; });

$("#run-stop").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/stop");
    state.events.unshift({ time: clock(), text: "Stopping after the current page" });
    poll();
  } catch (err) { toast(err.message); }
}));

$("#resume-btn").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/resume");
    startedRun(state.settings ? state.settings.credits_per_run : 0, "Resumed the last run");
  } catch (err) { toast(err.message); }
}));

$("#attention-open").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try { await api("POST", `/api/login/${ev.currentTarget.dataset.site}/open`); }
  catch (err) { toast(err.message); }
}));

$("#attention-continue").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/continue");
    state.events.unshift({ time: clock(), text: "Continuing" });
    poll();
  } catch (err) { toast(err.message); }
}));

async function openOutput(runId, what) {
  try { await api("POST", "/api/open", { run_id: runId, what }); }
  catch (err) { toast(err.message); }
}
$("#result-open").addEventListener("click", () => openOutput(state.status.run_id, "file"));
$("#result-folder").addEventListener("click", () => openOutput(state.status.run_id, "folder"));

$("#file-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const file = $("#file-input").files[0];
  const credits = Number($("#file-credits").value);
  if (!file) return showError($("#file-error"), "Choose a file first.");
  if (!(credits >= 0 && credits <= 100)) return showError($("#file-error"), "Credits must be between 0 and 100.");
  showError($("#file-error"), "");
  const form = new FormData();
  form.append("file", file);
  form.append("credits", String(credits));
  busy($("#file-start"), async () => {
    try {
      await api("POST", "/api/run/file", form);
      $("#file-input").value = "";
      startedRun(credits, `Started: emails for ${file.name}`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      showError($("#file-error"), err.message);
    }
  });
});

/* -------------------------------------------------------------- startups */
const WEBSITE_LABEL = { verified: ["Checked", "is-good"], "": ["Not checked", ""] };
const EMAIL_LABEL = {
  processed: ["Looked up", "is-good"],
  no_candidate: ["No one to look up", ""],
  attempting: ["Interrupted", "is-mark"],
  unknown: ["Interrupted", "is-mark"],
  stopped: ["Not looked up", ""],
  "": ["Not yet", ""],
};
// Websites come from scraped pages and uploads: link only real http(s) URLs.
function webUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : "";
  } catch {
    return "";
  }
}

const statusCell = (map, value) => {
  const [text, cls] = map[value] || [String(value).replace(/_/g, " "), ""];
  return el("td", {}, el("span", { className: `status ${cls}`, textContent: text }));
};

let searchTimer = 0;
$("#startup-search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadStartups(true), 250);
});

async function loadStartups(reset) {
  if (reset) state.startupOffset = 0;
  const q = $("#startup-search").value.trim();
  const body = $("#startup-table tbody");
  try {
    const data = await api("GET", `/api/startups?q=${encodeURIComponent(q)}&offset=${state.startupOffset}&limit=50`);
    const rows = data.items.map((c) => {
      const href = webUrl(c.website);
      const shown = (c.website || "").replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      const site = href ? el("a", { href, textContent: shown, target: "_blank", rel: "noopener noreferrer" }) : shown;
      return el("tr", {},
        el("td", { className: "name", textContent: c.name }),
        el("td", {}, site),
        el("td", { textContent: (c.team_size || "").replace(/\s*employees/i, "") }),
        statusCell(WEBSITE_LABEL, c.website_status || ""),
        statusCell(EMAIL_LABEL, c.email_status || ""),
        el("td", { className: "num", textContent: c.found }));
    });
    if (reset) body.replaceChildren(...rows); else body.append(...rows);
    state.startupOffset += data.items.length;
    const none = reset && !data.items.length;
    $("#startups-empty").hidden = !none;
    $("#startups-empty").textContent = q ? `No startups match "${q}".` : "No startups yet. Run a search from Home and they will appear here.";
    $("#startup-table").closest(".table-wrap").hidden = none;
    $("#startup-more").hidden = data.items.length < data.limit;
  } catch (err) {
    toast(err.message);
  }
}
$("#startup-more").addEventListener("click", () => loadStartups(false));
$("#startup-export").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    const data = await api("POST", "/api/startups/export");
    toast(`Saved ${data.path.split(/[\\/]/).pop()} in your Excel folder.`);
  } catch (err) { toast(err.message); }
}));

/* ------------------------------------------------------------------ runs */
const RUN_LABEL = { done: ["Finished", "is-good"], running: ["Running", "is-mark"], stopped: ["Stopped", ""], error: ["Failed", "is-mark"] };
async function loadRuns() {
  try {
    const { items } = await api("GET", "/api/runs");
    $("#runs-empty").hidden = items.length > 0;
    $("#runs-table").closest(".table-wrap").hidden = !items.length;
    $("#runs-table tbody").replaceChildren(...items.map((r) => {
      const actions = el("td", { className: "actions" });
      if (r.output_path) {
        const open = el("button", { className: "btn", type: "button", textContent: "Open Excel" });
        open.addEventListener("click", () => openOutput(r.run_id, "file"));
        const folder = el("button", { className: "btn btn-quiet", type: "button", textContent: "Folder" });
        folder.addEventListener("click", () => openOutput(r.run_id, "folder"));
        actions.append(open, " ", folder);
      }
      const result = statusCell(RUN_LABEL, r.status || "");
      if (r.error) result.title = r.error;
      const emails = r.find_emails === false ? "None" : fmt((r.emails_verified || 0) + (r.emails_guessed || 0));
      return el("tr", {},
        el("td", { textContent: r.started_at || "" }),
        result,
        el("td", { className: "num", textContent: r.status === "running" ? "" : fmt(r.new_startups) }),
        el("td", { className: "num", textContent: r.status === "running" ? "" : emails }),
        el("td", { className: "num", textContent: `${fmt(r.credits_used)} of ${fmt(r.credits_cap)}` }),
        actions);
    }));
  } catch (err) { toast(err.message); }
}

/* -------------------------------------------------------------- settings */
const form = $("#settings-form");
const fields = (name) => form.elements[name];

for (const name of ["size_from", "size_to"]) {
  fields(name).replaceChildren(...SIZES.map(([value, low]) =>
    el("option", { value, textContent: name === "size_from" ? low : SIZE_TOP[value] })));
}

function fillSettings() {
  const s = state.settings;
  if (!s) return;
  for (const [key, value] of Object.entries(s)) {
    const input = fields(key);
    if (!input || key === "telegram_token") continue;
    if (input.type === "checkbox") input.checked = Boolean(value);
    else input.value = value;
  }
  const tokenInput = fields("telegram_token");
  tokenInput.value = "";
  tokenInput.placeholder = s.telegram_token === "set" ? "Saved. Paste a new token to replace it" : "123456789:ABC...";
  showError($("#settings-error"), "");
  setStatus($("#settings-status"), "");
}

function readSettings() {
  const out = {};
  for (const key of Object.keys(state.settings)) {
    const input = fields(key);
    if (!input) continue;
    if (input.type === "checkbox") out[key] = input.checked;
    else if (input.type === "number") out[key] = input.value === "" ? NaN : Number(input.value);
    else out[key] = input.value.trim();
  }
  if (!out.telegram_token && state.settings.telegram_token === "set") out.telegram_token = "set";
  return out;
}

function clientCheck(data) {
  for (const input of $$("input[type=number]", form)) input.removeAttribute("aria-invalid");
  for (const input of $$("input[type=number]", form)) {
    const v = Number(input.value);
    if (input.value === "" || v < Number(input.min) || v > Number(input.max)) {
      input.setAttribute("aria-invalid", "true");
      input.focus();
      const label = input.closest(".setting").querySelector(".setting-label").firstChild.textContent.trim();
      return `${label} must be between ${input.min} and ${input.max}.`;
    }
  }
  if (SIZES.findIndex(([v]) => v === data.size_from) > SIZES.findIndex(([v]) => v === data.size_to)) {
    return "The smallest team size must not be bigger than the largest.";
  }
  if (data.telegram_chat_id && !/^-?\d+$/.test(data.telegram_chat_id)) return "The chat id is a number. Use Find my chat to fill it in.";
  return "";
}

form.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const data = readSettings();
  const problem = clientCheck(data);
  showError($("#settings-error"), problem);
  if (problem) return;
  busy($("#settings-save"), async () => {
    try {
      state.settings = await api("PUT", "/api/settings", data);
      fillSettings();
      applyRunDefaults();
      setStatus($("#settings-status"), "Saved. The next run uses these settings.", "ok");
    } catch (err) {
      showError($("#settings-error"), err.message);
    }
  });
});

function tokenForTelegram() {
  return fields("telegram_token").value.trim() || (state.settings.telegram_token === "set" ? "set" : "");
}

$("#tg-test").addEventListener("click", (ev) => {
  const token = tokenForTelegram();
  const out = $("#tg-status");
  if (!token) return setStatus(out, "Paste your bot token first.", "bad");
  busy(ev.currentTarget, async () => {
    setStatus(out, "Checking the token...");
    try {
      const data = await api("POST", "/api/telegram/test", { token });
      setStatus(out, `Connected to @${data.username}. Press Save settings to keep it.`, "ok");
    } catch (err) { setStatus(out, err.message, "bad"); }
  });
});

$("#tg-detect").addEventListener("click", (ev) => {
  const token = tokenForTelegram();
  const out = $("#tg-status");
  if (!token) return setStatus(out, "Paste your bot token first.", "bad");
  busy(ev.currentTarget, async () => {
    setStatus(out, "Now open your bot in Telegram and send /start. Waiting up to one minute...");
    try {
      const data = await api("POST", "/api/telegram/detect", { token, wait_seconds: 60 });
      fields("telegram_chat_id").value = data.chat_id;
      setStatus(out, "Found your chat. Press Save settings to keep it.", "ok");
    } catch (err) { setStatus(out, err.message, "bad"); }
  });
});

$("#choose-exports").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    const { path } = await api("POST", "/api/choose-folder");
    if (!path) return;
    // Save only the folder so other unsaved edits on this page stay as they are.
    state.settings = await api("PUT", "/api/settings", { ...state.settings, exports_dir: path });
    fields("exports_dir").value = state.settings.exports_dir;
    toast("Excel files will be saved in the new folder.");
  } catch (err) { toast(err.message); }
}));

$("#open-exports").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try { await api("POST", "/api/open-exports"); } catch (err) { toast(err.message); }
}));

$("#reset-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const out = $("#reset-status");
  const domain = $("#reset-domain").value.trim();
  if (!domain) return setStatus(out, "Enter the company's website, like company.com.", "bad");
  busy($("#reset-form button"), async () => {
    try {
      const data = await api("POST", "/api/reset-company", { domain, confirm: $("#reset-confirm").value.trim() });
      setStatus(out, data.removed ? `${data.domain} can be looked up again on a later run.` : `${data.domain} was not in the list, so nothing changed.`, "ok");
      $("#reset-confirm").value = "";
    } catch (err) { setStatus(out, err.message, "bad"); }
  });
});

/* -------------------------------------------------------------- sign-ins */
async function signIn(site, button, onDone) {
  return busy(button, async () => {
    try {
      await api("POST", `/api/login/${site}/open`);
      onDone(true);
    } catch (err) { toast(err.message); }
  });
}

function renderSetupStep(step, phase, message = "") {
  const site = step.dataset.site;
  const box = $(".setup-actions", step);
  step.dataset.done = String(phase === "done");
  if (phase === "done") {
    box.replaceChildren(el("span", { className: "signed", innerHTML: '<svg viewBox="0 0 20 20" aria-hidden="true"><use href="#i-check"/></svg>' }, "Signed in"));
    return;
  }
  if (phase === "idle") {
    const open = el("button", { className: "btn", type: "button", textContent: `Open ${SITE_NAME[site]}` });
    open.addEventListener("click", () => signIn(site, open, () => renderSetupStep(step, "open")));
    // The sign-in lives in the app's own browser profile, so this checks it straight away.
    const already = el("button", { className: "btn btn-quiet", type: "button", textContent: "I'm already signed in" });
    already.addEventListener("click", () => busy(already, async () => {
      try {
        const { signed_in } = await api("POST", `/api/login/${site}/check`);
        if (signed_in) {
          await api("POST", `/api/login/${site}/close`);
          renderSetupStep(step, "done");
        } else {
          renderSetupStep(step, "open", `Not signed in yet. Sign in to ${SITE_NAME[site]} in the window that opened, then press I have signed in.`);
        }
      } catch (err) { renderSetupStep(step, "idle", err.message); }
    }));
    box.replaceChildren(already, open);
    if (message) box.prepend(el("p", { className: "inline-status is-bad", textContent: message }));
    return;
  }
  const check = el("button", { className: "btn btn-primary", type: "button", textContent: "I have signed in" });
  const close = el("button", { className: "btn btn-quiet", type: "button", textContent: "Cancel" });
  check.addEventListener("click", () => busy(check, async () => {
    try {
      const { signed_in } = await api("POST", `/api/login/${site}/check`);
      if (signed_in) {
        await api("POST", `/api/login/${site}/close`);
        renderSetupStep(step, "done");
      } else {
        renderSetupStep(step, "open", "Not signed in yet. Finish signing in in that window, then press the button again.");
      }
    } catch (err) { renderSetupStep(step, "open", err.message); }
  }));
  close.addEventListener("click", () => busy(close, async () => {
    try { await api("POST", `/api/login/${site}/close`); } catch (err) { toast(err.message); }
    renderSetupStep(step, "idle");
  }));
  box.replaceChildren(close, check);
  if (message) box.prepend(el("p", { className: "inline-status is-bad", textContent: message }));
}

$$("[data-signin]").forEach((button) => {
  const site = button.dataset.signin;
  const label = button.textContent;
  button.addEventListener("click", () => busy(button, async () => {
    try {
      if (button.dataset.phase !== "open") {
        await api("POST", `/api/login/${site}/open`);
        button.dataset.phase = "open";
        button.textContent = "I have signed in";
        return;
      }
      const { signed_in } = await api("POST", `/api/login/${site}/check`);
      if (!signed_in) return toast("Not signed in yet. Finish signing in in that window, then press the button again.");
      await api("POST", `/api/login/${site}/close`);
      button.dataset.phase = "";
      button.textContent = label;
      toast(`Signed in to ${SITE_NAME[site]}.`);
    } catch (err) { toast(err.message); }
  }));
});

$("#setup-done").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/setup/dismiss");
    go("home");
  } catch (err) { toast(err.message); }
}));

/* ------------------------------------------------------------------ quit */
const quitDialog = $("#quit-dialog");
window.app = {
  askQuit() {
    if (!quitDialog.open) quitDialog.showModal();
  },
};
$("#quit-cancel").addEventListener("click", () => quitDialog.close());
$("#quit-confirm").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/stop").catch(() => {});
    await api("POST", "/api/quit");
  } catch (err) {
    quitDialog.close();
    toast(err.message);
  }
}));

/* ------------------------------------------------------------------ boot */
function applyRunDefaults() {
  const s = state.settings;
  $("#run-new").value = s.new_per_run;
  $("#run-credits").value = s.credits_per_run;
  $("#run-emails").checked = s.find_emails;
  $("#run-credits").disabled = !s.find_emails;
  $("#file-credits").value = s.credits_per_run;
}

async function boot() {
  try {
    const [settings, status, runs] = await Promise.all([
      api("GET", "/api/settings"), api("GET", "/api/status"), api("GET", "/api/runs"),
    ]);
    state.settings = settings;
    applyRunDefaults();
    const current = runs.items[0];
    if (status.running && current) state.capCredits = current.credits_cap || 0;
    state.lastStage = status.stage;
    render(status);
    const setup = status.setup || {};
    for (const step of $$(".setup-step[data-site]")) renderSetupStep(step, setup[step.dataset.site] ? "done" : "idle");
    go(setup.dismissed ? "home" : "setup");
  } catch (err) {
    go("home");
    showError($("#run-error"), err.message);
  }
  state.pollTimer = setTimeout(poll, 1000);
}

boot();
