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
  lastRun: null,      // the run history entry of the latest run, for Try again
  openRun: null,      // the run shown on the details page
  stopping: false,    // Stop run was pressed and the run has not ended yet
};
const calm = matchMedia("(prefers-reduced-motion: reduce)");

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
  if (!res.ok) throw new Error(readDetail(data.detail) || `Something went wrong (error ${res.status}). Try again.`);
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

const fmt = (n) => Number(n || 0).toLocaleString("en-US");
const plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
const clock = () => new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  for (const c of children) if (c != null) node.append(c);
  return node;
}
function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

// A tick over the button's text for a moment, after its work is saved.
function showDone(button) {
  button.dataset.done = "";
  setTimeout(() => delete button.dataset.done, 1200);
}

// Counts from the number on screen to the new one, so a change is seen.
function setCount(node, value) {
  const from = node.dataset.count === undefined ? value : Number(node.dataset.count);
  if (from === value && node.dataset.count !== undefined) return;
  node.dataset.count = value;
  if (from === value || calm.matches || document.hidden) { node.textContent = fmt(value); return; }
  const start = performance.now();
  const step = (now) => {
    if (Number(node.dataset.count) !== value) return;  // a newer number took over
    const t = Math.min(1, Math.max(0, now - start) / 500);
    node.textContent = fmt(Math.round(from + (value - from) * (1 - (1 - t) ** 3)));
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---------------------------------------------------------- feedback */
const TOAST_ICON = { success: "done", error: "alert", info: "info" };
function toast(message, kind = "info") {
  const close = el("button", { type: "button", className: "icon-btn", ariaLabel: "Dismiss" }, icon("close"));
  const node = el("div", { className: "toast", role: kind === "error" ? "alert" : "status" },
    icon(TOAST_ICON[kind] || "info"), el("p", { textContent: message }), close);
  node.dataset.kind = kind;
  const leave = () => {
    node.classList.add("is-leaving");
    setTimeout(() => node.remove(), 160);
  };
  close.addEventListener("click", leave);
  $("#toasts").append(node);
  setTimeout(leave, kind === "error" ? 8000 : 4500);
}

function showError(node, message) {
  node.textContent = message;
  node.hidden = !message;
}

function showRunError(message) {
  $("#run-error").textContent = message;
  $("#run-error-box").hidden = !message;
}

function setStatus(node, message, kind = "") {
  node.textContent = message;
  node.classList.toggle("is-ok", kind === "ok");
  node.classList.toggle("is-bad", kind === "bad");
}

// Turns an engine error into what happened and what to do; the raw text stays in Technical details.
function explainError(raw) {
  const text = String(raw || "");
  const plain = text.replace(/^[A-Za-z]*(Error|Exception|Required|Detected):\s*/, "");
  const rules = [
    [/api rate limit/i,
      "Apollo's API is busy",
      "Wait a while, then start the run again. Companies not checked yet stay for the next run."],
    [/could not reach apollo/i,
      "Apollo could not be reached",
      "Check your internet connection, then start the run again. Emails already found are in the Excel file."],
    [/insufficient credits|not enough credits|out of credits|credit limit|no credits/i,
      "Your Apollo credits have run out",
      "Free credits renew every month. See how many are left in Apollo under Settings > Credits."],
    [/add your apollo api key/i,
      "No Apollo API key yet",
      "Open Settings, paste your Apollo API key and press Test key."],
    [/api key|cannot search people/i,
      "Apollo did not accept the API key",
      "Open Settings, paste the key again and press Test key. No credit was spent."],
    [/browser closed right after starting|another edge or chrome window/i,
      "The browser could not start",
      "Close any browser window that Startup Finder opened, then start the run again."],
    [/window was closed|has been closed|target closed/i,
      "The Wellfound window was closed during the run",
      "Leave the Wellfound window open until the run finishes, then start the run again."],
    [/debugging port did not become ready|could not open the browser/i,
      "The browser took too long to start",
      "Close other browser windows to free up memory, then start the run again."],
    [/sign in|login|logged out/i,
      "You need to sign in again",
      "Open Settings, sign in to the site, then start the run again."],
    [/timeout|timed out|net::err|connection|network|getaddrinfo/i,
      "The site did not respond in time",
      "Check your internet connection, then start the run again."],
    [/permission denied|being used by another process|winerror 32|errno 13/i,
      "The Excel file could not be saved",
      "Close the Excel file if it is open, or choose another folder in Settings, then start the run again."],
  ];
  for (const [pattern, title, action] of rules) {
    if (pattern.test(text)) return { title, action, detail: text };
  }
  return { title: "The run stopped because of a problem", action: plain ? `${plain} Start the run again to retry.` : "Start the run again to retry.", detail: text };
}

/* ------------------------------------------------------- validation */
function fieldError(input) {
  const holder = input.closest(".field, .setting-control");
  return holder ? $(".field-error", holder) : null;
}

// Checks a number input against its own min, max and step. Returns the message, or "".
function checkNumber(input, { quiet = false } = {}) {
  const min = Number(input.min);
  const max = Number(input.max);
  const step = Number(input.step || 1);
  const raw = input.value.trim();
  const value = Number(raw);
  let message = "";
  if (input.disabled) message = "";
  else if (raw === "" || Number.isNaN(value)) message = `Enter a number from ${fmt(min)} to ${fmt(max)}.`;
  else if (value < min || value > max) message = `Use a number from ${fmt(min)} to ${fmt(max)}.`;
  else if (step === 1 && !Number.isInteger(value)) message = "Use a whole number.";
  else if (step !== 1 && Math.abs(Math.round(value / step) * step - value) > 1e-9) message = `Use steps of ${step}.`;
  if (!quiet) {
    if (message) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    const out = fieldError(input);
    if (out) showError(out, message);
  }
  return message;
}

// Live feedback: clear an error as soon as the value is fixed; show it when leaving the field.
for (const input of $$("input[type=number]")) {
  input.addEventListener("input", () => { if (input.getAttribute("aria-invalid") === "true") checkNumber(input); });
  input.addEventListener("blur", () => { if (input.value !== "") checkNumber(input); });
}

/* -------------------------------------------------------------- controls */
// Minus and plus beside every number field. Like the built-in ones they keep the focus in the field
// and go on counting while held. Arrow keys still work, so Tab skips the buttons.
function rollDigits(input, before, up) {
  const after = input.value;
  $(".roll", input.parentNode)?.remove();
  input.classList.remove("is-rolling");
  if (calm.matches || before === after) return;
  const old = before.padStart(after.length);
  const roll = el("div", { className: "roll", ariaHidden: "true" }, ...[...after.padStart(before.length)].map((digit, i) => {
    const cell = el("span", {}, el("i", { textContent: old[i] }), el("i", { textContent: digit }));
    if (old[i] !== digit) cell.dataset.turn = "";
    else cell.firstChild.remove();
    return cell;
  }));
  roll.style.setProperty("--way", up ? "1" : "-1");
  input.classList.add("is-rolling");
  input.after(roll);
  setTimeout(() => {
    if (!roll.isConnected) return;
    roll.remove();
    input.classList.remove("is-rolling");
  }, 260);
}

for (const input of $$("input[type=number]")) {
  const button = (name, word, up) => {
    const b = el("button", { type: "button", tabIndex: -1, ariaLabel: word }, icon(name));
    const step = () => {
      const before = input.value;
      if (up) input.stepUp(); else input.stepDown();
      if (input.dataset.size === "lg") rollDigits(input, before, up);
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    };
    let timer = 0;
    const hold = (wait) => { step(); timer = setTimeout(hold, wait, 60); };
    b.addEventListener("mousedown", (ev) => {
      if (ev.button) return;
      ev.preventDefault();
      input.focus();
      hold(400);
    });
    for (const end of ["mouseup", "mouseleave"]) b.addEventListener(end, () => clearTimeout(timer));
    b.addEventListener("click", (ev) => { if (!ev.detail) step(); });  // pressed without a mouse
    return b;
  };
  const box = el("div", { className: `stepper${input.dataset.size === "lg" ? " stepper-lg" : ""}` });
  input.replaceWith(box);
  box.append(button("minus", "Decrease", false), input, button("plus", "Increase", true));
}

// The styled list opens on an arrow key. On Windows a closed list has always stepped instead: keep that.
const STYLED_LIST = CSS.supports("appearance", "base-select");
const listOpen = (select) => STYLED_LIST && select.matches(":open");
if (STYLED_LIST && !/Mac/.test(navigator.userAgent)) {
  document.addEventListener("keydown", (ev) => {
    const select = ev.target;
    if (!(select instanceof HTMLSelectElement) || listOpen(select) || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const at = select.selectedIndex, last = select.options.length - 1;
    const to = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1, Home: 0, End: last }[ev.key];
    if (to === undefined) return;
    ev.preventDefault();
    if (to < 0 || to > last || to === at) return;
    select.selectedIndex = to;
    select.dispatchEvent(new Event("input", { bubbles: true }));
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

// One tooltip for the app: names a button that is only an icon, and shows text that ends in "...".
const tip = $("#tip");
let tipTimer = 0;
function showTip(target) {
  const text = target.dataset.tip || (target.scrollWidth > target.clientWidth ? target.textContent : "");
  if (!text || !target.isConnected) return;
  tip.textContent = text;
  tip.hidden = false;
  const r = target.getBoundingClientRect();
  const left = Math.max(8, Math.min(r.left + r.width / 2 - tip.offsetWidth / 2, innerWidth - tip.offsetWidth - 8));
  const top = r.bottom + 6 + tip.offsetHeight > innerHeight ? r.top - 6 - tip.offsetHeight : r.bottom + 6;
  tip.style.left = `${left}px`;
  tip.style.top = `${top}px`;
}
function hideTip() {
  clearTimeout(tipTimer);
  tip.hidden = true;
}
document.addEventListener("pointerover", (ev) => {
  hideTip();
  const target = ev.target.closest("[data-tip], .clip");
  if (target) tipTimer = setTimeout(showTip, 500, target);
});
document.addEventListener("focusin", (ev) => {
  hideTip();
  const target = ev.target.matches(":focus-visible") && ev.target.closest("[data-tip], .clip");
  if (target) showTip(target);
});
for (const name of ["pointerdown", "keydown", "scroll"]) addEventListener(name, hideTip, true);
document.documentElement.addEventListener("pointerleave", hideTip);

/* ---------------------------------------------------------------- views */
// Puts the marker behind (or beside) the current item; CSS slides it there.
function placeMarker(marker, item) {
  marker.hidden = !item;
  if (item) marker.style.transform = `translateY(${item.offsetTop}px)`;
}
const placeGlide = () => placeMarker($("#nav-glide"), $('.nav-item[aria-current="page"]'));
addEventListener("resize", placeGlide);
for (const item of $$(".nav-item")) item.dataset.name = item.textContent.trim();
const iconRail = matchMedia("(max-width: 1100px)");
function nameIcons() {
  for (const item of $$(".nav-item")) {
    if (iconRail.matches) item.dataset.tip = item.dataset.name; else delete item.dataset.tip;
  }
}
iconRail.addEventListener("change", nameIcons);
nameIcons();

function go(view) {
  state.view = view;
  for (const section of $$(".view")) section.hidden = section.id !== `view-${view}`;
  const navView = view === "run" ? "runs" : view;
  for (const item of $$(".nav-item")) {
    if (item.dataset.view === navView) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  placeGlide();
  window.scrollTo(0, 0);
  if (view === "startups") loadStartups(true);
  if (view === "runs") loadRuns();
  if (view === "emails") {
    if (!fillProfile()) $("#profile").open = true;
    loadEmails();
  }
  if (view === "settings") {
    fillSettings();
    setDirty(false);
    markSection($(".settings-nav button"));
  }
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
    else if (i === reached) states[name] = at >= 0 ? "active" : s.stage === "stopped" ? "stopped" : "attention";
    else states[name] = "waiting";
  });
  if (s.stage !== "idle" && !hasScan && hasEmails) states.discover = states.websites = "skipped";
  if ((s.stage === "excel" || s.stage === "done") && !hasEmails) states.emails = "skipped";
  if (s.needs_attention) states.discover = "attention";
  return states;
}

function stageDetail(name, st, s) {
  const scan = s.scan || {};
  const em = s.emails || {};
  const num = (n) => el("span", { className: "n", textContent: fmt(n) });
  const line = (...parts) => { const f = document.createDocumentFragment(); f.append(...parts); return f; };
  if (st === "waiting") return line("Waiting");
  if (st === "skipped") return line("Skipped");
  if (st === "stopped") return line("Stopped here");
  if (st === "attention") return line(s.needs_attention ? "Needs you" : "Stopped by a problem");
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
      return line(num(em.verified), " emails found");
    default:
      return line(active ? "Writing the file" : "Ready");
  }
}

function stageProgress(name, s) {
  const scan = s.scan || {};
  const em = s.emails || {};
  const frac = (a, b) => (b > 0 ? Math.min(1, (a || 0) / b) : 0);
  if (name === "discover") return frac(scan.discovered, scan.max_profiles);
  if (name === "websites") return frac(scan.inspected, scan.discovered);
  if (name === "emails") return frac(em.handled, em.planned);
  return 0.5;
}

function runMode(s) {
  return s.running ? "running" : s.stage === "done" ? "done" : s.stage === "stopped" || s.stage === "error" ? s.stage : "idle";
}

const STATUS_ICON = { "is-good": "done", "is-warn": "warn", "is-bad": "alert", "is-live": "ring", "": "ring" };
const PILL = {
  running: ["Working", "is-live"], done: ["Finished", "is-good"], stopped: ["Stopped", ""],
  error: ["Failed", "is-bad"], idle: ["Ready", ""], needs: ["Needs you", "is-warn"],
};
function setPill(node, key) {
  if (node.dataset.key === key) return;  // redrawn every second during a run: keep its spinner turning
  node.dataset.key = key;
  const [text, cls] = PILL[key] || [key, ""];
  node.className = `pill status ${cls}`;
  node.replaceChildren(icon(STATUS_ICON[cls]), text);
}

function renderMeter(s) {
  const meter = $("#meter");
  const mode = runMode(s);
  meter.dataset.state = mode;
  meter.dataset.needs = s.needs_attention ? "1" : "";
  const states = stageStates(s);
  for (const li of $$(".stage", meter)) {
    const name = li.dataset.stage;
    li.dataset.state = states[name];
    li.style.setProperty("--progress", String(stageProgress(name, s)));
    $(".stage-detail", li).replaceChildren(stageDetail(name, states[name], s));
    $(`[data-step=${name}]`, launchDialog).dataset.state = states[name];
  }
  meter.hidden = mode === "idle";
  const started = runStart(s.run_id);
  $("#meter-title").textContent = s.running
    ? (state.capCredits ? `Finding ${plural(state.capCredits, "email", "emails")}` : "Finding new startups")
    : "Last run";
  $("#pm-date").textContent = started ? `${started.getDate()} ${started.toLocaleString("en-GB", { month: "short" })}, ${started.toTimeString().slice(0, 5)}` : "";
  $("#pm-elapsed").textContent = s.running && started ? `Running for ${duration(Date.now() - started)}` : "";
  setPill($("#pm-state"), s.needs_attention ? "needs" : mode);
  const scan = s.scan || {};
  const em = s.emails || {};
  setCount($("#t-found"), scan.discovered || 0);
  setCount($("#t-checked"), scan.inspected || 0);
  setCount($("#t-emails"), em.verified || 0);
  const used = em.credits || 0;
  setCount($("#reg-used"), used);
  $("#reg-cap").textContent = fmt(Math.max(state.capCredits, used));
}

// run_id is the local start time, "YYYYMMDD-HHMMSS".
function runStart(runId) {
  const m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)/.exec(runId || "");
  return m ? new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : null;
}
function duration(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const sec = total % 60;
  return h ? `${h}h ${m}m` : m ? `${m}m ${String(sec).padStart(2, "0")}s` : `${sec}s`;
}

function renderRail(s) {
  const box = $("#rail-status");
  const started = runStart(s.run_id);
  box.dataset.state = s.needs_attention ? "needs" : s.running ? "running" : "idle";
  const title = s.needs_attention ? "Run needs you" : s.running ? "Running" : "Ready";
  // Read out by screen readers, so touch it only when it changes.
  if ($("#rail-status-title").textContent !== title) $("#rail-status-title").textContent = title;
  $("#rail-status-sub").textContent = s.running && !s.needs_attention && started ? duration(Date.now() - started) : "";
}

function renderAttention(s) {
  const box = $("#attention");
  const need = s.needs_attention;
  box.hidden = !need;
  if (!need) return;
  const name = SITE_NAME[need.site] || need.site;
  $("#attention-title").textContent = `${name} needs you before the run can go on`;
  // need.auto: the run is still going and carries on once the box is ticked, so there is nothing to press.
  const how = need.auto || /press continue/i.test(need.message) ? "" : ` Show the ${name} window, finish what it asks there, then press Continue.`;
  $("#attention-message").textContent = `${need.message}${how}`;
  $("#attention-continue").hidden = Boolean(need.auto);
  $("#attention-open").textContent = `Show the ${name} window`;
  $("#attention-open").dataset.site = need.site;
}

const RESULT_TONE = { done: ["callout-success", "done"], stopped: ["", "info"], error: ["callout-error", "alert"] };
const fileName = (path) => (path || "").split(/[\\/]/).pop();
const failedText = (n) => `${plural(n, "company", "companies")} could not be checked because of an error. They will be tried again on the next run.`;

function renderResult(s) {
  const box = $("#result");
  const show = !s.running && ["done", "stopped", "error"].includes(s.stage);
  box.hidden = !show;
  if (!show) return;
  const scan = s.scan || {};
  const em = s.emails || {};
  const note = $("#result-note");
  const [cls, ic] = RESULT_TONE[s.stage];
  note.className = `callout ${cls}`;
  $("#result-icon").setAttribute("href", `#i-${ic}`);
  const tech = $("#result-tech");
  let title, line;
  tech.hidden = true;
  if (s.stage === "done") {
    const parts = [];
    if (Object.keys(scan).length) parts.push(plural(scan.new_verified || 0, "new startup", "new startups"));
    if (Object.keys(em).length) parts.push(plural(em.verified || 0, "email", "emails"));
    title = "Run finished";
    line = parts.length ? `Found ${parts.join(" and ")}.` : "Nothing new this time. Every startup found was already in your list.";
    if (s.filters && !s.output_path) {
      title = scan.new_verified ? "No verified emails" : "No matching startups";
      line = "No Excel file was created. Try fewer filters or check more profiles.";
    }
    if (s.already_known) line += ` Skipped ${plural(s.already_known, "startup", "startups")} from your list that you already have; see Emails.`;
    if (em.errors) {
      note.className = "callout";
      $("#result-icon").setAttribute("href", "#i-info");
      title = "Run finished, but some companies were not checked";
      line += ` ${failedText(em.errors)}`;
    }
  } else if (s.stage === "stopped") {
    title = "Run stopped";
    line = "Everything it found is saved.";
  } else {
    const why = explainError(s.error);
    title = why.title;
    line = `${why.action} Everything found before this is saved.`;
    $("#result-tech-text").textContent = why.detail;
    tech.hidden = !why.detail;
  }
  const hasFile = Boolean(s.output_path);
  $("#result-file").hidden = !hasFile;
  // Screen readers announce this block, and it is drawn on every poll: write only what changed.
  for (const [id, text] of [["title", title], ["line", line], ["file-name", fileName(s.output_path)]]) {
    const node = $(`#result-${id}`);
    if (node.textContent !== text) node.textContent = text;
  }
  const canRetry = s.stage !== "done" && state.lastRun && !state.lastRun.input_file;
  $("#result-retry").hidden = !canRetry;
}

function renderStop(running) {
  if (!running) state.stopping = false;
  const stop = $("#run-stop");
  stop.hidden = !running;
  stop.disabled = state.stopping;
  stop.textContent = state.stopping ? "Stopping" : "Stop run";
  if (state.stopping) stop.dataset.loading = ""; else delete stop.dataset.loading;
}

function renderControls(s) {
  $("#source-notice").hidden = !s.source_notice;
  $("#source-notice-text").textContent = s.source_notice || "";
  $("#run-controls").hidden = !s.running;
  renderStop(s.running);
  if (!s.running || s.needs_attention) launchDialog.close();
  $("#run-form").hidden = s.running;
  $("#run-start").disabled = s.running;
  $("#file-start").disabled = s.running;
  $("#resume-banner").hidden = s.running || !s.resumable_scan_id || state.resumeDismissed === s.resumable_scan_id;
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
  discover: "Looking for new startups",
  websites: "Checking each startup's website",
  emails: "Finding emails in Apollo",
  excel: "Writing the Excel file",
  done: "Run finished",
  stopped: "Run stopped",
  error: "Run stopped by a problem",
};

function trackEvents(s) {
  // Apollo's own lines first, so "Run finished" lands after the last company, not before it.
  const logs = (s.emails || {}).logs || [];
  if (logs.length < state.logSeen) state.logSeen = 0;
  for (const raw of logs.slice(state.logSeen)) state.events.unshift(parseLogLine(raw));
  state.logSeen = logs.length;
  if (s.stage !== state.lastStage && state.lastStage !== "" && STAGE_EVENT[s.stage]) {
    state.events.unshift({ time: clock(), text: STAGE_EVENT[s.stage] });
    if (s.stage === "done") $("#result").classList.add("is-fresh");  // draws its tick once
    if (s.stage === "done" && s.exhausted) showExhausted();
  }
  state.lastStage = s.stage;
  state.events.length = Math.min(state.events.length, 80);
}

function parseLogLine(raw) {
  const m = /^\[(\d\d:\d\d:\d\d)\]\s*(.*)$/.exec(raw);
  return { time: m ? m[1] : "", text: m ? m[2] : raw };
}

// The first match names the line's icon.
const LOG_ICON = [
  [/^(looking for|started|resumed)/i, "search"],
  [/^error|failed|problem|could not/i, "alert", "bad"],
  [/^run (finished|complete)/i, "done", "good"],
  [/stop/i, "dash"],
  [/excel|workbook/i, "sheet"],
  [/^saved: verified/i, "mail", "good"],
  [/website/i, "globe"],
  [/email|apollo|credit/i, "mail"],
];
function logItem({ time, text }) {
  const [, name, tone] = LOG_ICON.find(([pattern]) => pattern.test(text)) || [null, "ring"];
  const mark = icon(name);
  if (tone) mark.dataset.tone = tone;
  return el("li", {}, mark, el("span", { textContent: text }), el("time", { textContent: time }));
}

// Adds only the new lines, so the list does not jump or flash while a run goes on.
function renderLog() {
  const log = $("#log");
  $("#activity").hidden = !state.events.length;
  let fresh = state.events.findIndex((e) => e.shown);
  if (fresh < 0) { log.replaceChildren(); fresh = state.events.length; }
  const items = state.events.slice(0, fresh).map((e) => {
    e.shown = true;
    const item = logItem(e);
    item.className = "is-new";
    return item;
  });
  log.prepend(...items);
  while (log.children.length > state.events.length) log.lastChild.remove();
}

function render(s) {
  state.status = s;
  $("#app-version").textContent = `Version ${s.version}`;
  trackEvents(s);
  renderMeter(s);
  renderAttention(s);
  renderResult(s);
  renderControls(s);
  renderRail(s);
  renderLog();
}

async function poll() {
  clearTimeout(state.pollTimer);
  try {
    const before = state.status && state.status.running;
    render(await api("GET", "/api/status"));
    if (before && !state.status.running) refreshLastRun();
  } catch (err) {
    showRunError(err.message);
  }
  const fast = state.status && state.status.running;
  state.pollTimer = setTimeout(poll, fast ? 1000 : 5000);
}

async function refreshLastRun() {
  try {
    const { items } = await api("GET", "/api/runs");
    state.lastRun = items[0] || null;
    if (state.status) renderResult(state.status);
  } catch { /* the history is a nicety here; the run itself is shown already */ }
}

const filterDialog = $("#filter-dialog");
const filterOptions = $("#filter-options");
const filterSearch = $("#filter-search");
const selectedFilters = { "company-type": [], "job-role": [] };
let activeFilter;

function filterCount() {
  const n = $$("input:checked", filterOptions).length;
  $("#filter-apply").textContent = n ? `Apply (${n})` : "Apply";
  $("#filter-clear").disabled = !n;
}

function setupFilter(id, title, options) {
  const button = $("#" + id);
  button.dataset.empty = button.textContent;
  button.addEventListener("click", () => {
    activeFilter = id;
    $("#filter-title").textContent = title;
    filterSearch.value = "";
    $("#filter-empty").hidden = true;
    filterOptions.replaceChildren();
    for (const name of options) {
      const label = document.createElement("label");
      const check = document.createElement("input");
      check.type = "checkbox";
      check.value = name;
      check.checked = selectedFilters[id].includes(name);
      label.append(check, name);
      filterOptions.append(label);
    }
    filterCount();
    filterDialog.showModal();
    filterOptions.scrollTop = 0;
  });
}

filterSearch.addEventListener("input", () => {
  const query = filterSearch.value.trim().toLowerCase();
  for (const label of $$("label", filterOptions)) {
    label.hidden = !label.textContent.toLowerCase().includes(query);
  }
  $("#filter-empty").hidden = !!$("label:not([hidden])", filterOptions);
});
filterOptions.addEventListener("change", filterCount);
$("#filter-clear").addEventListener("click", () => {
  for (const check of $$("input", filterOptions)) check.checked = false;
  filterCount();
});
$("#filter-cancel").addEventListener("click", () => filterDialog.close());
$("#filter-apply").addEventListener("click", () => {
  const values = $$("input:checked", filterOptions).map(check => check.value);
  selectedFilters[activeFilter] = values;
  const button = $("#" + activeFilter);
  button.textContent = values.length > 2 ? `${values[0]} +${values.length - 1} more` :
    values.join(", ") || button.dataset.empty;
  button.title = values.join(", ");
  button.classList.toggle("has-values", values.length > 0);
  filterDialog.close();
});

$("#run-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const newInput = $("#run-new");
  const findEmails = $("#run-emails").checked;
  if (checkNumber(newInput)) {
    newInput.focus();
    return;
  }
  const newN = Number(newInput.value);
  const role = $("#run-role").value;
  showRunError("");
  busy($("#run-start"), async () => {
    try {
      if (findEmails && role !== state.settings.contact_role) {
        state.settings = await api("PUT", "/api/settings", { contact_role: role });
      }
      await api("POST", "/api/run", {
        new_startups: newN, find_emails: findEmails,
        company_type: selectedFilters["company-type"], job_role: selectedFilters["job-role"],
      });
      state.lastRun = { new_startups: newN };
      startedRun(findEmails ? newN : 0, findEmails ? `Started: looking for ${plural(newN, "email", "emails")}` : `Started: up to ${plural(newN, "new startup", "new startups")}`);
    } catch (err) {
      showRunError(err.message);
    }
  });
});

function startedRun(cap, text) {
  state.capCredits = cap;
  state.events = [{ time: clock(), text }];
  state.lastStage = "";
  state.logSeen = 0;
  state.stopping = false;
  $("#result").classList.remove("is-fresh");
  showLaunch(cap ? `Finding ${plural(cap, "email", "emails")}` : "Finding new startups");
  poll();
}

/* A short popup while the run gets going. It closes by itself; Esc or a click closes it sooner. */
const launchDialog = $("#launch-dialog");
let launchTimer = 0;
$$(".launch-blocks i").forEach((block, i) => block.style.setProperty("--i", i));
function showLaunch(title) {
  if (calm.matches || launchDialog.open) return;
  $("#launch-title").textContent = title;
  for (const step of $$("[data-step]", launchDialog)) step.dataset.state = "waiting";
  launchDialog.showModal();
  clearTimeout(launchTimer);
  launchTimer = setTimeout(() => launchDialog.close(), 2500);
}
launchDialog.addEventListener("click", () => launchDialog.close());

$("#apollo-key-remove").addEventListener("click", (ev) => {
  state.removeApolloKey = true;
  fields("apollo_api_key").placeholder = "Removed when you save. Runs then only find startups.";
  ev.currentTarget.hidden = true;
  setDirty(true);
});

// A free one-person search: tells the user now, not mid-run, whether Apollo takes the key.
async function testApolloKey(key) {
  return api("POST", "/api/apollo/test-key", { key });
}

$("#apollo-key-test").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  const out = $("#apollo-key-status");
  setStatus(out, "Checking with Apollo...");
  try {
    const { ok, message } = await testApolloKey(fields("apollo_api_key").value.trim());
    setStatus(out, ok && fields("apollo_api_key").value.trim() ? `${message} Press Save to keep it.` : message, ok ? "ok" : "bad");
  } catch (err) { setStatus(out, err.message, "bad"); }
}));

const syncRunLabel = () => {
  $("label[for=run-new]").textContent = $("#run-emails").checked ? "Emails to find" : "New startups";
  $("#run-role-field").hidden = !$("#run-emails").checked;
};
$("#run-emails").addEventListener("change", syncRunLabel);

$("#run-stop").addEventListener("click", async () => {
  state.stopping = true;
  renderStop(true);
  try {
    await api("POST", "/api/stop");
    state.events.unshift({ time: clock(), text: "Stopping after the current page" });
    poll();
  } catch (err) {
    state.stopping = false;
    renderStop(true);
    toast(err.message, "error");
  }
});

$("#resume-dismiss").addEventListener("click", () => {
  state.resumeDismissed = state.status.resumable_scan_id;
  $("#resume-banner").hidden = true;
});
$("#resume-btn").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/resume");
    state.lastRun = {};
    startedRun(state.settings && state.settings.find_emails ? state.settings.new_per_run : 0, "Resumed the last run");
  } catch (err) { toast(err.message, "error"); }
}));

$("#result-retry").addEventListener("click", () => {
  window.scrollTo({ top: 0, behavior: "smooth" });
  $("#run-form").requestSubmit();
});

$("#attention-open").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try { await api("POST", `/api/login/${ev.currentTarget.dataset.site}/open`); }
  catch (err) { toast(err.message, "error"); }
}));

$("#attention-continue").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    await api("POST", "/api/continue");
    state.events.unshift({ time: clock(), text: "Continuing" });
    poll();
  } catch (err) { toast(err.message, "error"); }
}));

async function openOutput(runId, what) {
  try { await api("POST", "/api/open", { run_id: runId, what }); }
  catch (err) { toast(err.message, "error"); }
}
$("#result-open").addEventListener("click", () => openOutput(state.status.run_id, "file"));
$("#result-folder").addEventListener("click", () => openOutput(state.status.run_id, "folder"));

$("#file-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const file = $("#file-input").files[0];
  const creditInput = $("#file-credits");
  showError($("#file-error"), file ? "" : "Choose a spreadsheet first.");
  if (checkNumber(creditInput) || !file) return;
  const credits = Number(creditInput.value);
  const form = new FormData();
  form.append("file", file);
  form.append("credits", String(credits));
  busy($("#file-start"), async () => {
    try {
      await api("POST", "/api/run/file", form);
      $("#file-input").value = "";
      state.lastRun = { input_file: file.name };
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
  attempting: ["Interrupted", "is-warn"],
  unknown: ["Interrupted", "is-warn"],
  duplicate: ["Founder already found", ""],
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

// Grey placeholder rows while a table loads for the first time.
function skeleton(body, cols) {
  body.replaceChildren(...Array.from({ length: 5 }, () =>
    el("tr", { className: "skeleton", ariaHidden: "true" }, ...Array.from({ length: cols }, () => el("td", {}, el("span"))))));
}

const statusCell = (map, value) => {
  const [text, cls] = map[value] || [String(value).replace(/_/g, " "), ""];
  return el("td", { className: "clip" }, el("span", { className: `status ${cls}` }, icon(STATUS_ICON[cls]), text));
};
const clipCell = (text, className = "") => el("td", { className: `clip ${className}`, textContent: text });
// A short day; its tooltip has the full date.
function dayCell(iso) {
  const cell = el("td", { className: "num", textContent: iso ? dayText(iso) : "" });
  if (iso) cell.dataset.tip = iso.slice(0, 10);
  return cell;
}

$("#startup-search-clear").addEventListener("click", () => {
  $("#startup-search").value = "";
  $("#startup-search").focus();
  loadStartups(true);
});
let searchTimer = 0;
$("#startup-search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadStartups(true), 250);
});

function showStartupsEmpty(query) {
  $("#startups-empty-title").textContent = query ? `No startups match "${query}"` : "No startups yet";
  $("#startups-empty-text").textContent = query
    ? "Check the spelling, or search for part of the name."
    : "Run a search from Home and every startup it finds will be listed here.";
  const action = $("#startups-empty-action");
  action.textContent = query ? "Clear search" : "Go to Home";
  action.onclick = () => {
    if (query) { $("#startup-search").value = ""; $("#startup-search").focus(); loadStartups(true); } else go("home");
  };
}

async function loadStartups(reset) {
  if (reset) state.startupOffset = 0;
  const q = $("#startup-search").value.trim();
  const body = $("#startup-table tbody");
  if (reset && !body.children.length) skeleton(body, 7);
  try {
    const data = await api("GET", `/api/startups?q=${encodeURIComponent(q)}&offset=${state.startupOffset}&limit=50`);
    const rows = data.items.map((c) => {
      const href = webUrl(c.website);
      const shown = (c.website || "").replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
      const site = href ? el("a", { href, target: "_blank", rel: "noopener noreferrer", textContent: shown }) : shown;
      return el("tr", {},
        clipCell(c.name, "name"),
        el("td", { className: "clip" }, site),
        clipCell((c.team_size || "").replace(/\s*employees/i, "")),
        clipCell(c.source || ""),
        statusCell(WEBSITE_LABEL, c.website_status || ""),
        statusCell(EMAIL_LABEL, c.email_status || ""),
        dayCell(c.found));
    });
    if (reset) body.replaceChildren(...rows); else body.append(...rows);
    state.startupOffset += data.items.length;
    const none = reset && !data.items.length;
    $("#startups-empty").hidden = !none;
    if (none) showStartupsEmpty(q);
    $("#startup-table").closest(".table-wrap").hidden = none;
    $("#startup-more").hidden = data.items.length < data.limit;
  } catch (err) {
    toast(err.message, "error");
  }
}
$("#startup-more").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  await loadStartups(false);
  if ($("#startup-more").hidden) $("#startup-search").focus();  // the button just left; keep keyboard focus in the view
}));
$("#startup-export").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    const data = await api("POST", "/api/startups/export");
    toast(`Opened ${fileName(data.path)}. It is saved in your Excel folder.`, "success");
  } catch (err) { toast(err.message, "error"); }
}));

/* ------------------------------------------------------------------ runs */
const RUN_STATUS = { done: ["Finished", "is-good"], running: ["Running", "is-live"], stopped: ["Stopped", "is-warn"], error: ["Failed", "is-bad"] };
const RUN_PILL = { done: "done", running: "running", stopped: "stopped", error: "error" };
const emailsText = (r) => (r.find_emails === false && !r.input_file ? "None" : fmt(r.emails_verified || 0));

// "2026-12-29 18:28" as "29 Dec 2026, 18:28".
const whenText = (stamp) => (stamp ? `${dayText(stamp.slice(0, 10))} ${stamp.slice(0, 4)}, ${stamp.slice(11)}` : "");

async function loadRuns() {
  try {
    if (!$("#runs-table tbody").children.length) skeleton($("#runs-table tbody"), 6);
    const { items } = await api("GET", "/api/runs");
    $("#runs-empty").hidden = items.length > 0;
    $("#runs-table").closest(".table-wrap").hidden = !items.length;
    $("#runs-table tbody").replaceChildren(...items.map((r) => {
      const view = el("button", { className: "btn btn-quiet btn-sm", type: "button", textContent: "Details" });
      const actions = el("td", { className: "cell-action" }, view);
      const running = r.status === "running";
      const row = el("tr", { tabIndex: 0 },
        clipCell(whenText(r.started_at)),
        statusCell(RUN_STATUS, r.status || ""),
        el("td", { className: "num", textContent: running ? "" : r.input_file ? "Own list" : fmt(r.new_startups) }),
        el("td", { className: "num", textContent: running ? "" : emailsText(r) }),
        el("td", { className: "num", textContent: `${fmt(r.credits_used)} of ${fmt(r.credits_cap)}` }),
        actions);
      const open = () => showRun(r.run_id);
      row.addEventListener("click", open);
      row.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); open(); } });
      return row;
    }));
  } catch (err) { toast(err.message, "error"); }
}

function stat(label, value, note = "") {
  return el("div", { className: "stat" }, el("dt", { textContent: label }),
    el("dd", {}, String(value), note ? el("small", { textContent: note }) : null));
}

async function showRun(runId) {
  let r;
  try {
    r = await api("GET", `/api/runs/${encodeURIComponent(runId)}`);
  } catch (err) { toast(err.message, "error"); return; }
  state.openRun = r;
  go("run");
  $("#run-title").textContent = r.input_file ? "Emails for your own list" : "Startup search";
  $("#run-sub").textContent = [
    r.started_at && `Started ${whenText(r.started_at)}`,
    r.finished_at && r.finished_at !== r.started_at && `ended ${r.finished_at.slice(-5)}`,
    r.input_file && r.input_file,
    r.source_notice && "Y Combinator was unavailable",
  ].filter(Boolean).join(", ");
  setPill($("#run-pill"), RUN_PILL[r.status] || "idle");

  const stats = [];
  if (!r.input_file) {
    stats.push(stat("New startups", fmt(r.new_startups)));
    stats.push(stat("Startups seen", fmt(r.found), r.already_seen ? `${fmt(r.already_seen)} known` : ""));
  }
  stats.push(stat("Emails", emailsText(r)));
  stats.push(stat("Credits used", fmt(r.credits_used), `of ${fmt(r.credits_cap)}`));
  $("#run-stats").replaceChildren(...stats);

  const problem = $("#run-problem");
  const showError = Boolean(r.error && r.status !== "done");
  problem.hidden = !showError && !r.companies_failed;
  if (!showError && r.companies_failed) {
    problem.className = "callout";
    $("#run-problem-title").textContent = "Some companies were not checked";
    $("#run-problem-text").textContent = failedText(r.companies_failed);
    $("#run-problem-tech").textContent = "";
    problem.querySelector(".tech").hidden = true;
  } else if (showError) {
    const why = explainError(r.error);
    problem.className = `callout ${r.status === "error" ? "callout-error" : ""}`;
    $("#run-problem-title").textContent = r.status === "error" ? why.title : "This run stopped early";
    $("#run-problem-text").textContent = r.status === "error" ? `${why.action} Everything found before this was saved.` : r.error;
    $("#run-problem-tech").textContent = why.detail;
    problem.querySelector(".tech").hidden = !why.detail;
  }

  const hasFile = Boolean(r.output_path);
  $("#run-file-name").textContent = hasFile ? fileName(r.output_path) : "This run did not write an Excel file.";
  $("#run-file-actions").hidden = !hasFile;

  const lines = (r.activity || []).map(parseLogLine);
  $("#run-activity").hidden = !lines.length;
  $("#run-activity").open = false;
  $("#run-activity-summary").textContent = `Activity log (${plural(lines.length, "line", "lines")})`;
  $("#run-log").replaceChildren(...lines.map(logItem));
}
$("#run-file-open").addEventListener("click", () => openOutput(state.openRun.run_id, "file"));
$("#run-file-folder").addEventListener("click", () => openOutput(state.openRun.run_id, "folder"));

/* -------------------------------------------------------------- settings */
const form = $("#settings-form");
const fields = (name) => form.elements[name];

for (const name of ["size_from", "size_to"]) {
  fields(name).replaceChildren(...SIZES.map(([value, low]) =>
    el("option", { value, textContent: name === "size_from" ? low : SIZE_TOP[value] })));
}

function clearSettingErrors() {
  for (const input of $$("[aria-invalid]", form)) input.removeAttribute("aria-invalid");
  for (const out of $$(".field-error", form)) showError(out, "");
}

function fillSettings() {
  const s = state.settings;
  if (!s) return;
  for (const [key, value] of Object.entries(s)) {
    const input = fields(key);
    if (!input || key === "telegram_token" || key === "apollo_api_key") continue;
    if (input.type === "checkbox") input.checked = Boolean(value);
    else input.value = value;
  }
  const tokenInput = fields("telegram_token");
  tokenInput.value = "";
  tokenInput.placeholder = s.telegram_token === "set" ? "Saved. Paste a new token to replace it" : "123456789:ABC...";
  const keyInput = fields("apollo_api_key");
  keyInput.value = "";
  state.removeApolloKey = false;
  keyInput.placeholder = s.apollo_api_key === "set" ? "Saved. Paste a new key to replace it" : "Paste your Apollo API key";
  setStatus($("#apollo-key-status"), "");
  $("#apollo-key-remove").hidden = s.apollo_api_key !== "set";
  clearSettingErrors();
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
  if (!out.apollo_api_key && state.settings.apollo_api_key === "set" && !state.removeApolloKey) out.apollo_api_key = "set";
  return out;
}

// Marks every problem on the page at once; returns how many there are and focuses the first.
function clientCheck(data) {
  clearSettingErrors();
  const bad = [];
  for (const input of $$("input[type=number]", form)) if (checkNumber(input)) bad.push(input);
  if (SIZES.findIndex(([v]) => v === data.size_from) > SIZES.findIndex(([v]) => v === data.size_to)) {
    fields("size_from").setAttribute("aria-invalid", "true");
    showError($("#size-error"), "The smallest size must not be bigger than the largest.");
    bad.push(fields("size_from"));
  }
  if (data.telegram_chat_id && !/^-?\d+$/.test(data.telegram_chat_id)) {
    fields("telegram_chat_id").setAttribute("aria-invalid", "true");
    showError($("#chat-error"), "The chat id is a number. Use Find my chat to fill it in.");
    bad.push(fields("telegram_chat_id"));
  }
  if (!data.exports_dir) {
    fields("exports_dir").setAttribute("aria-invalid", "true");
    showError($("#exports-error"), "Choose the folder for your Excel files.");
    bad.push(fields("exports_dir"));
  }
  if (bad.length) bad[0].focus();
  return bad.length;
}

function setDirty(dirty) {
  form.dataset.dirty = dirty ? "1" : "";
  clearTimeout(savedTimer);
  $("#settings-discard").hidden = !dirty;
  if (dirty) { $("#savebar").dataset.show = ""; setStatus($("#settings-status"), "Unsaved changes"); }
  else delete $("#savebar").dataset.show;
}
let savedTimer = 0;
form.addEventListener("input", () => setDirty(true));
form.addEventListener("change", () => setDirty(true));
$("#settings-discard").addEventListener("click", () => { fillSettings(); setDirty(false); });
// The line beside the section names follows the page. A click picks its section at once,
// and scrolling by hand takes over again.
const sections = $$(".settings-nav button");
let sectionPicked = false;
function markSection(button) {
  for (const b of sections) b.toggleAttribute("aria-current", false);
  button.setAttribute("aria-current", "true");
  placeMarker($("#settings-line"), button);
}
for (const b of sections) {
  b.addEventListener("click", () => {
    sectionPicked = true;
    markSection(b);
    $(`#${b.dataset.section}`).scrollIntoView({ behavior: calm.matches ? "auto" : "smooth", block: "start" });
  });
}
for (const name of ["wheel", "pointerdown", "keydown"]) addEventListener(name, () => { sectionPicked = false; }, { capture: true, passive: true });
addEventListener("scroll", () => {
  if (state.view !== "settings" || sectionPicked) return;
  const atEnd = scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
  const past = sections.filter((b) => $(`#${b.dataset.section}`).getBoundingClientRect().top < 140);
  markSection(atEnd && scrollY > 0 ? sections[sections.length - 1] : past[past.length - 1] || sections[0]);
}, { passive: true });

form.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const data = readSettings();
  const problems = clientCheck(data);
  setStatus($("#settings-status"), "");
  showError($("#settings-error"), problems ? `Fix ${plural(problems, "field", "fields")} marked in red, then save again.` : "");
  if (problems) return;
  busy($("#settings-save"), async () => {
    try {
      state.settings = await api("PUT", "/api/settings", data);
      fillSettings();
      applyRunDefaults();
      form.dataset.dirty = "";
      $("#settings-discard").hidden = true;
      setStatus($("#settings-status"), "Saved", "ok");
      showDone($("#settings-save"));
      clearTimeout(savedTimer);
      savedTimer = setTimeout(() => setDirty(false), 1600);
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
      setStatus(out, `Connected to @${data.username}.${fields("telegram_token").value.trim() ? " Press Save settings to keep it." : ""}`, "ok");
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
      showError($("#chat-error"), "");
      fields("telegram_chat_id").removeAttribute("aria-invalid");
      setDirty(true);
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
    fields("exports_dir").removeAttribute("aria-invalid");
    showError($("#exports-error"), "");
    toast("Excel files will be saved in the new folder.", "success");
  } catch (err) { toast(err.message, "error"); }
}));

$("#open-exports").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try { await api("POST", "/api/open-exports"); } catch (err) { toast(err.message, "error"); }
}));

$("#reset-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const out = $("#reset-status");
  const domain = $("#reset-domain").value.trim();
  if (!domain) {
    $("#reset-domain").setAttribute("aria-invalid", "true");
    return setStatus(out, "Enter the company's website, like company.com.", "bad");
  }
  $("#reset-domain").removeAttribute("aria-invalid");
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
    } catch (err) { toast(err.message, "error"); }
  });
}

function renderSetupStep(step, phase, message = "") {
  const site = step.dataset.site;
  const box = $(".setup-actions", step);
  step.dataset.done = String(phase === "done");
  if (phase === "done") {
    box.replaceChildren(el("span", { className: "signed" }, icon("check"), "Signed in"));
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
    try { await api("POST", `/api/login/${site}/close`); } catch (err) { toast(err.message, "error"); }
    renderSetupStep(step, "idle");
  }));
  box.replaceChildren(close, check);
  if (message) box.prepend(el("p", { className: "inline-status is-bad", textContent: message }));
}

function renderApolloStep(done, message = "") {
  const box = $("#setup-apollo .setup-actions");
  $("#setup-apollo").dataset.done = String(done);
  if (done) {
    box.replaceChildren(el("span", { className: "signed" }, icon("check"), "Key works"));
    return;
  }
  const input = el("input", { type: "password", autocomplete: "off", spellcheck: false, placeholder: "Paste your Apollo API key" });
  input.setAttribute("aria-label", "Apollo API key");
  const save = el("button", { className: "btn btn-primary", type: "button", textContent: "Test and save" });
  save.addEventListener("click", () => busy(save, async () => {
    const key = input.value.trim();
    if (!key) return renderApolloStep(false, "Paste the key first.");
    try {
      const { ok, message } = await testApolloKey(key);
      if (!ok) return renderApolloStep(false, message);
      state.settings = await api("PUT", "/api/settings", { apollo_api_key: key });
      renderApolloStep(true);
    } catch (err) { renderApolloStep(false, err.message); }
  }));
  box.replaceChildren(input, save);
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
      if (!signed_in) return toast("Not signed in yet. Finish signing in in that window, then press the button again.", "error");
      await api("POST", `/api/login/${site}/close`);
      button.dataset.phase = "";
      button.textContent = label;
      toast(`Signed in to ${SITE_NAME[site]}.`, "success");
    } catch (err) { toast(err.message, "error"); }
  }));
});

$("#setup-done").addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
  try {
    const setup = await api("POST", "/api/setup/dismiss");
    go("home");
    if (!setup.toured) startTour();
  } catch (err) { toast(err.message, "error"); }
}));

/* ----------------------------------------------------------------- tour */
// Shown once after setup (and from Settings > Take the tour): one spotlight per part of the app.
const TOUR = [
  { title: "Welcome to Startup Finder",
    text: "Here is a quick look at each part of the app. It takes under a minute, and Esc closes it at any time." },
  { target: "#run-form", title: "Start a run",
    text: "Choose how many work emails you want and whose email to find, then press Start run. It keeps finding new startups until it has that many." },
  { target: '.nav-item[data-view="startups"]', title: "Startups",
    text: "Every startup found on Wellfound and Y Combinator, with the result of its website check." },
  { target: '.nav-item[data-view="emails"]', title: "Emails",
    text: "Every email found. Write email drafts a short note and opens it in Gmail. Mark it as sent, and after 5 days a follow-up is ready for you." },
  { target: '.nav-item[data-view="runs"]', title: "Runs",
    text: "Each run, what it found and what it spent. Its Excel file is saved as Startup Finder.xlsx, the next one as Startup Finder (1).xlsx." },
  { target: '.nav-item[data-view="settings"]', title: "Settings",
    text: "Team size, your Apollo key, the Excel folder and Telegram messages. You can take this tour again from here." },
];
const tour = { step: 0, returnFocus: null };

function placeTour() {
  const card = $("#tour-card");
  const spot = $("#tour-spot");
  const el = TOUR[tour.step].target && $(TOUR[tour.step].target);
  const r = el && el.offsetParent !== null ? el.getBoundingClientRect() : null;
  const vw = innerWidth, vh = innerHeight, gap = 14, pad = 6;
  const w = card.offsetWidth, h = card.offsetHeight;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
  let left = (vw - w) / 2, top = (vh - h) / 2;
  if (r && r.width) {
    Object.assign(spot.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    delete spot.dataset.empty;
    if (r.right + pad + gap + w <= vw - 16) {
      left = r.right + pad + gap;
      top = r.top + r.height / 2 - h / 2;
    } else {
      left = r.left;
      top = r.bottom + pad + gap + h <= vh - 16 ? r.bottom + pad + gap : r.top - pad - gap - h;
    }
  } else {
    Object.assign(spot.style, { left: `${vw / 2}px`, top: `${vh / 2}px`, width: "0px", height: "0px" });
    spot.dataset.empty = "";
  }
  card.style.left = `${clamp(left, 16, vw - w - 16)}px`;
  card.style.top = `${clamp(top, 16, vh - h - 16)}px`;
}

function showTourStep(step) {
  tour.step = step;
  const last = step === TOUR.length - 1;
  $("#tour-title").textContent = TOUR[step].title;
  $("#tour-text").textContent = TOUR[step].text;
  $("#tour-count").textContent = `${step + 1} of ${TOUR.length}`;
  $("#tour-dots").replaceChildren(...TOUR.map((_, i) => {
    const dot = document.createElement("i");
    if (i === step) dot.dataset.on = "";
    return dot;
  }));
  $("#tour-figure").toggleAttribute("hidden", step !== 0);
  $("#tour-back").hidden = step === 0;
  $("#tour-next").textContent = step === 0 ? "Show me" : last ? "Done" : "Next";
  const card = $("#tour-card");
  card.dataset.moving = "";  // restart the entrance so each step reads as new
  void card.offsetWidth;
  delete card.dataset.moving;
  placeTour();
  $("#tour-next").focus();
}

function startTour() {
  tour.returnFocus = document.activeElement;
  go("home");
  $("#tour").hidden = false;
  drawFigure($("#tour-figure"), $("#tour"));
  showTourStep(0);
}

// The line drawing on the first card: a lens over a board of tiles. The tiles near the lens rise, and
// the lens follows the pointer. Drawn in the 2:1 view, x down to the right and y down to the left.
function drawFigure(svg, area) {
  if (svg.childElementCount) return;
  const N = 5, GAP = 27, HALF = 11, R = 4, HIGH = 26;
  const P = (x, y, z) => [150 + (x - y) * 0.98, 38 + (x + y) * 0.49 - z];
  const path = (points, closed = true) => `M${points.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L")}${closed ? "Z" : ""}`;
  const add = (name) => { const node = document.createElementNS(svg.namespaceURI, "path"); node.setAttribute("class", name); svg.append(node); return node; };
  // A rounded square, as points with the way each one faces. The near half faces the viewer.
  const square = (cx, cy, half) => [45, 135, 225, 315].flatMap((mid) => [-45, -22.5, 0, 22.5, 45].map((turn) => {
    const a = ((mid + turn) * Math.PI) / 180, m = (mid * Math.PI) / 180;
    return { x: cx + Math.sign(Math.cos(m)) * (half - R) + Math.cos(a) * R, y: cy + Math.sign(Math.sin(m)) * (half - R) + Math.sin(a) * R, near: Math.cos(a) + Math.sin(a) };
  }));
  const tiles = [];
  for (let i = 0; i < N * N; i++) {
    const x = (i % N) * GAP, y = Math.floor(i / N) * GAP;
    tiles.push({ x, y, z: 0, ring: square(x, y, HALF), inner: square(x, y, HALF - 1.6) });
  }
  tiles.sort((a, b) => a.x + a.y - b.x - b.y);  // far to near, so a near tile covers a far one
  for (const t of tiles) { t.side = add("side"); t.crease = add("crease"); }
  const rim = add("lens"), glass = add("lens"), handle = add("lens");
  const lens = { x: 2 * GAP, y: 2 * GAP };
  const goal = { ...lens };
  const circle = (r) => Array.from({ length: 40 }, (_, i) => P(lens.x + r * Math.cos(i * Math.PI / 20), lens.y + r * Math.sin(i * Math.PI / 20), HIGH));
  const draw = () => {
    let near = tiles[0];
    for (const t of tiles) {
      const d = Math.hypot(t.x - lens.x, t.y - lens.y);
      if (d < Math.hypot(near.x - lens.x, near.y - lens.y)) near = t;
      t.z = 15 * Math.exp(-((d / 24) ** 2));
      // The silhouette: top edge on the far half, foot on the near half.
      t.side.setAttribute("d", path(t.ring.flatMap((p) => (Math.abs(p.near) < 1e-6 ? [] : [P(p.x, p.y, p.near > 0 ? 0 : 5 + t.z)]))));
      t.crease.setAttribute("d", path(t.inner.filter((p) => p.near > -1e-6).map((p) => P(p.x, p.y, 5 + t.z)), false));
    }
    for (const t of tiles) t.side.classList.toggle("is-near", t === near);
    rim.setAttribute("d", path(circle(21)));
    glass.setAttribute("d", path(circle(18)));
    const arm = (r, side) => P(lens.x + r + side, lens.y + r - side, HIGH);
    handle.setAttribute("d", path([arm(15, -1.8), arm(33, -1.8), arm(33, 1.8), arm(15, 1.8)]));
  };
  draw();
  if (calm.matches) return;
  let frame = 0;
  const move = () => {
    lens.x += (goal.x - lens.x) * 0.16;
    lens.y += (goal.y - lens.y) * 0.16;
    draw();
    frame = Math.hypot(goal.x - lens.x, goal.y - lens.y) > 0.1 && svg.isConnected ? requestAnimationFrame(move) : 0;
  };
  area.addEventListener("pointermove", (ev) => {
    if (svg.hasAttribute("hidden")) return;
    const box = svg.getBoundingClientRect();
    const u = (ev.clientX - box.left - box.width / 2) / 0.98, v = (ev.clientY - box.top + HIGH - 38) / 0.49;
    const keep = (n) => Math.max(0, Math.min((N - 1) * GAP, n));
    goal.x = keep((v + u) / 2);
    goal.y = keep((v - u) / 2);
    if (!frame) frame = requestAnimationFrame(move);
  });
}

async function endTour() {
  if ($("#tour").hidden) return;
  $("#tour").hidden = true;
  if (tour.returnFocus && tour.returnFocus.isConnected) tour.returnFocus.focus();
  try { await api("POST", "/api/setup/tour"); } catch { /* shown again next start; nothing lost */ }
}

$("#tour-next").addEventListener("click", () => (tour.step === TOUR.length - 1 ? endTour() : showTourStep(tour.step + 1)));
$("#tour-back").addEventListener("click", () => showTourStep(Math.max(0, tour.step - 1)));
$("#tour-close").addEventListener("click", endTour);
$("#tour-replay").addEventListener("click", startTour);
addEventListener("resize", () => { if (!$("#tour").hidden) placeTour(); });
$("#tour").addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") { ev.preventDefault(); endTour(); return; }
  if (ev.key === "ArrowRight" && tour.step < TOUR.length - 1) showTourStep(tour.step + 1);
  if (ev.key === "ArrowLeft" && tour.step > 0) showTourStep(tour.step - 1);
  if (ev.key !== "Tab") return;
  const items = $$("button:not([hidden])", $("#tour-card"));
  const first = items[0], end = items[items.length - 1];
  if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); end.focus(); }
  else if (!ev.shiftKey && document.activeElement === end) { ev.preventDefault(); first.focus(); }
});

/* --------------------------------------------------------------- emails */
const PROFILE_FIELDS = ["profile_name", "profile_want", "profile_about", "profile_link"];
const dayText = (iso) => {
  // A bare day is read as midnight UTC, which is still the day before in America.
  const d = new Date(iso.length === 10 ? `${iso}T00:00` : iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
};
const draftDialog = $("#draft-dialog");
let draftContact = null;
let draftFollowUp = false;
let draftTurn = 0;  // goes up with every draft asked for, so a late reply can be told apart

function fillProfile() {
  const s = state.settings || {};
  for (const key of PROFILE_FIELDS) $(`#profile-form [name=${key}]`).value = s[key] || "";
  const groq = $("#p-groq");
  groq.value = "";
  groq.placeholder = s.groq_api_key === "set" ? "Saved. Paste a new key to replace it" : "gsk_...";
  const ready = Boolean((s.profile_name || "").trim());
  $("#profile-sum").textContent = ready
    ? `${s.profile_name}${s.profile_want ? `, looking for ${s.profile_want}` : ""}`
    : "Add your name and the job you want before writing emails";
  return ready;
}

const SENT_STATUS = [["sent", "Sent"], ["replied", "Replied"], ["interview", "Interview"], ["rejected", "Rejected"]];

// Saves what happened to an email, then shows the lists again from the saved state.
async function track(path, body, message) {
  try {
    await api("POST", path, body);
    toast(message, "success");
  } catch (err) {
    toast(err.message, "error");
  }
  await loadEmails(body.domain);
}

// Arrow keys on a closed list change it one step at a time, so they count only after Enter or on leaving.
function statusSelect(c) {
  const select = el("select", { className: "select-sm", ariaLabel: `Status of the email to ${c.startup}` },
    ...SENT_STATUS.map(([value, textContent]) => el("option", { value, textContent })));
  select.value = c.status;
  let byKeys = false;
  const save = () => {
    if (select.disabled || listOpen(select) || select.value === c.status) return;
    const [, label] = SENT_STATUS.find(([v]) => v === select.value);
    select.disabled = true;
    track("/api/tracker", { domain: c.domain, status: select.value }, `${c.startup}: ${label}.`);
  };
  select.addEventListener("pointerdown", () => { byKeys = false; });
  select.addEventListener("keydown", (ev) => {
    byKeys = ev.target === select;  // a key inside the open list picks one, like a click
    if (!byKeys) return;
    if (ev.key === "Enter") { ev.preventDefault(); save(); }
    if (ev.key === "Escape") select.value = c.status;
  });
  // The open list closes just after it reports the choice.
  select.addEventListener("change", () => { if (!byKeys) setTimeout(save); });
  select.addEventListener("blur", save);
  return select;
}

// Status and actions. Once an email is sent, both share one cell so its two controls sit together.
function sentCells(c) {
  if (!c.status) {
    return [el("td", { className: "clip" }, c.opened_at ? `Opened ${dayText(c.opened_at)}` : "Not sent"),
      el("td", { className: "cell-action" }, ...emailActions(c))];
  }
  const days = `Sent ${dayText(c.sent_on)}${c.followed_up_on ? `, followed up ${dayText(c.followed_up_on)}` : ""}`;
  const undo = asText(actionButton("close", "Not sent", () => askUnsent(c)));
  return [el("td", { colSpan: 2 }, el("div", { className: "cell-status" }, statusSelect(c), undo),
    el("span", { className: "cell-sub clip", textContent: days }))];
}

function actionButton(name, label, onClick) {
  const button = el("button", { type: "button", className: "btn btn-sm" }, icon(name), label);
  button.addEventListener("click", () => onClick(button));
  return button;
}

const unsentDialog = $("#unsent-dialog");
let unsentContact = null;
function askUnsent(c) {
  unsentContact = c;
  $("#unsent-title").textContent = `Mark ${c.startup} as not sent?`;
  unsentDialog.showModal();
}
$("#unsent-cancel").addEventListener("click", () => unsentDialog.close());
$("#unsent-confirm").addEventListener("click", () => {
  unsentDialog.close();
  track("/api/tracker", { domain: unsentContact.domain, status: "none" }, `${unsentContact.startup}: Not sent.`);
});

// Two buttons in one short row: the next step is in words, the other is an icon with a tooltip.
const asIcon = (button) => {
  const label = button.textContent;
  button.classList.add("btn-icon");
  button.lastChild.remove();
  button.ariaLabel = button.dataset.tip = label;
  return button;
};
const asText = (button) => { $("svg", button).remove(); return button; };

function emailActions(c) {
  const write = actionButton("mail", c.opened_at ? "Write again" : "Write email", (b) => openDraft(c, b));
  const sent = actionButton("check", "Mark as sent", (b) => busy(b, () =>
    track("/api/tracker", { domain: c.domain, status: "sent" }, `${c.startup}: marked as sent. A follow-up is ready in 5 days.`)));
  return c.opened_at ? [asIcon(write), asText(sent)] : [asText(write), asIcon(sent)];
}

function domainRow(tag, c, ...cells) {
  const row = el(tag, {}, ...cells);
  row.dataset.domain = c.domain;
  return row;
}

// The lists are built again after every change: puts the focus back on the same startup's control.
function keepFocus(domain) {
  const at = document.activeElement;
  const row = at.closest("[data-domain]");
  const index = row ? $$("select, button", row).indexOf(at) : 0;
  const list = row && row.closest("#due-list") ? "#due-list" : "#emails-table";
  const wanted = `[data-domain="${CSS.escape(row ? row.dataset.domain : domain)}"]`;
  return () => {
    if (document.activeElement !== document.body) return;
    const found = $(`${list} ${wanted}`) || $(`#emails-table ${wanted}`);
    const controls = found ? $$("select, button", found) : [];
    if (controls.length) (controls[index] || controls[0]).focus();
  };
}

function renderDue(items) {
  $("#due").hidden = !items.length;
  $("#due-title").textContent = `Follow-up due (${fmt(items.length)})`;
  $("#due-list").replaceChildren(...items.map((c) => domainRow("li", c,
    el("div", { className: "due-who" }, el("b", { textContent: c.startup }),
      el("span", { className: "cell-sub", textContent: `${c.name ? `${c.name}, ` : ""}sent ${dayText(c.sent_on)}` })),
    statusSelect(c),
    actionButton("mail", "Write follow-up", (b) => openDraft(c, b, true)),
    actionButton("check", "Follow-up sent", (b) => busy(b, () =>
      track("/api/tracker/follow-up", { domain: c.domain }, `${c.startup}: follow-up saved.`))))));
}

const twoLines = (first, second, className = "") => el("td", { className },
  el("div", { className: "clip", textContent: first }), el("span", { className: "cell-sub clip", textContent: second }));

async function loadEmails(domain = "") {
  try {
    const { items } = await api("GET", "/api/emails");
    const refocus = keepFocus(domain);
    const none = !items.length;
    $("#emails-empty").hidden = !none;
    $("#emails-table").closest(".table-wrap").hidden = none;
    renderDue(items.filter((c) => c.follow_up_due));
    $("#emails-table tbody").replaceChildren(...items.map((c) => {
      return domainRow("tr", c,
        twoLines(c.startup, c.domain, "name"),
        twoLines(c.name || "Unknown", c.role),
        clipCell(c.email),
        dayCell(c.found_at),
        ...sentCells(c));
    }));
    refocus();
  } catch (err) {
    toast(err.message, "error");
  }
}

$("#profile-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const data = {};
  for (const key of PROFILE_FIELDS) data[key] = $(`#profile-form [name=${key}]`).value.trim();
  const groq = $("#p-groq").value.trim();
  if (groq) data.groq_api_key = groq;
  if (!data.profile_name) {
    setStatus($("#profile-status"), "Your name is needed to sign the emails.", "bad");
    $("#p-name").focus();
    return;
  }
  if (data.profile_link && !/^https?:\/\//i.test(data.profile_link)) {
    setStatus($("#profile-status"), "The link must start with https://", "bad");
    $("#p-link").focus();
    return;
  }
  busy($("#profile-save"), async () => {
    try {
      state.settings = await api("PUT", "/api/settings", data);
      fillProfile();
      setStatus($("#profile-status"), "Saved", "ok");
      showDone($("#profile-save"));
    } catch (err) {
      setStatus($("#profile-status"), err.message, "bad");
    }
  });
});

function showDraft(d) {
  $("#draft-to").textContent = d.to;
  $("#draft-subject").value = d.subject;
  $("#draft-body").value = d.body;
  $("#draft-note").textContent = d.note
    || (draftFollowUp && "Open in Gmail starts a new email. To keep both in one conversation, copy this and reply to your first email instead.")
    || (d.source === "ai" ? "Written for this startup. Read it once and change anything that is not true."
      : "A plain email. Add a free Groq key in Your profile to mention what each startup does.");
}

async function writeDraft(button) {
  await busy(button, async () => {
    const turn = ++draftTurn;
    const closed = () => turn !== draftTurn || !draftDialog.open;
    draftDialog.dataset.state = "writing";
    $("#draft-writing-sub").textContent = state.settings.groq_api_key === "set" && !draftFollowUp
      ? `Reading your profile and what ${draftContact.startup || "this startup"} does` : "Filling in your profile";
    if (!draftDialog.open) draftDialog.showModal();
    try {
      const draft = await api("POST", "/api/emails/draft", { domain: draftContact.domain, follow_up: draftFollowUp });
      if (closed()) return;
      showDraft(draft);
      draftDialog.dataset.state = "ready";
    } catch (err) {
      if (closed()) return;
      draftDialog.close();
      toast(err.message, "error");
      if (/your name/i.test(err.message)) { $("#profile").open = true; $("#p-name").focus(); }
    }
  });
}

function openDraft(contact, button, followUp = false) {
  draftContact = contact;
  draftFollowUp = followUp;
  $("#draft-again").hidden = followUp;  // a follow-up is always the same text
  $("#draft-title").textContent = `${followUp ? "Follow-up" : "Email"} to ${contact.name || contact.startup}${contact.name ? `, ${contact.startup}` : ""}`;
  writeDraft(button);
}

$("#draft-again").addEventListener("click", (ev) => writeDraft(ev.currentTarget));
$("#draft-close").addEventListener("click", () => draftDialog.close());
let copyTimer = 0;
$("#draft-copy").addEventListener("click", async () => {
  const box = $("#draft-body");
  box.select();
  // execCommand works inside the app's window, where the clipboard API may be blocked.
  let copied = false;
  try { copied = document.execCommand("copy"); } catch { /* try the newer API below */ }
  if (!copied) {
    try { await navigator.clipboard.writeText(box.value); copied = true; } catch { /* say how below */ }
  }
  const keys = /Mac/.test(navigator.userAgent) ? "Command+C" : "Ctrl+C";
  if (!copied) { toast(`Press ${keys} to copy the selected message.`); return; }
  const show = (name, text) => {
    $("#draft-copy use").setAttribute("href", `#i-${name}`);
    $("#draft-copy span").textContent = text;
  };
  show("check", "Copied");
  clearTimeout(copyTimer);
  copyTimer = setTimeout(show, 2500, "copy", "Copy");
});
$("#draft-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  busy($("#draft-gmail"), async () => {
    const turn = draftTurn, followUp = draftFollowUp;
    try {
      await api("POST", "/api/emails/gmail", {
        to: $("#draft-to").textContent, subject: $("#draft-subject").value, body: $("#draft-body").value,
        follow_up: followUp,
      });
      if (turn === draftTurn) draftDialog.close();
      toast(`Gmail opened in your browser. Press Send there, then ${followUp ? "Follow-up sent" : "Mark as sent"} here.`, "success");
      loadEmails();
    } catch (err) {
      toast(err.message, "error");
    }
  });
});

/* ------------------------------------------------------------ exhausted */
const exhaustedDialog = $("#exhausted-dialog");
function sizeRangeText() {
  const s = state.settings || {};
  const from = (SIZES.find(([v]) => v === s.size_from) || SIZES[0])[1];
  return `${from} to ${SIZE_TOP[s.size_to] || "10"} people`;
}
function showExhausted() {
  $("#exhausted-text").textContent = `There is no startup of ${sizeRangeText()} left that Startup Finder has not already checked. Running again now will not find more.`;
  if (!exhaustedDialog.open) exhaustedDialog.showModal();
}
$("#exhausted-close").addEventListener("click", () => exhaustedDialog.close());
$("#exhausted-settings").addEventListener("click", () => {
  exhaustedDialog.close();
  go("settings");
});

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
    await api("POST", "/api/quit");
  } catch (err) {
    quitDialog.close();
    toast(err.message, "error");
  }
}));

for (const x of $$(".dialog-x")) x.addEventListener("click", () => x.closest("dialog").close());

/* ------------------------------------------------------------------ boot */
function applyRunDefaults() {
  const s = state.settings;
  $("#run-new").value = s.new_per_run;
  $("#run-emails").checked = s.find_emails;
  $("#run-role").value = s.contact_role || "founder";
  syncRunLabel();
}

async function boot() {
  try {
    const [settings, status, runs, filters] = await Promise.all([
      api("GET", "/api/settings"), api("GET", "/api/status"), api("GET", "/api/runs"),
      api("GET", "/api/filters"),
    ]);
    setupFilter("company-type", "Company types", filters.types);
    setupFilter("job-role", "Job roles", filters.roles);
    state.settings = settings;
    applyRunDefaults();
    const current = runs.items[0];
    state.lastRun = current || null;
    if (status.running && current) state.capCredits = current.credits_cap || 0;
    state.lastStage = status.stage;
    render(status);
    const setup = status.setup || {};
    for (const step of $$(".setup-step[data-site]")) renderSetupStep(step, setup[step.dataset.site] ? "done" : "idle");
    renderApolloStep(Boolean(setup.apollo));
    go(setup.dismissed ? "home" : "setup");
    if (setup.dismissed && !setup.toured) startTour();
  } catch (err) {
    go("home");
    showRunError(err.message);
  }
  state.pollTimer = setTimeout(poll, 1000);
}

boot();
