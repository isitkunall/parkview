// Keeps every page honest: hides advice when it is too old, brings in new results, and stops
// double taps. The server decides everything else. Pages also work without this file.
const SLEEP_MS = 5000;
const WATCH_MS = 30000;
// Counted from when this page was asked for, not from when it arrived.
let since = { page: 0, wall: Date.now() - performance.now() };
let lastTick = Date.now();
let lastLoad = Date.now();
let loading = false;
let sending = false;

const view = () => document.querySelector("main");
// The larger of two clocks, because one may stop while a device sleeps.
const age = () => Math.max(performance.now() - since.page, Date.now() - since.wall);

function hideOld() {
  const main = view();
  const limit = main.dataset.validFor;
  if (limit !== undefined && age() >= Number(limit) * 1000) main.classList.add("expired");
  const seconds = Math.floor(age() / 1000);
  for (const item of document.querySelectorAll("[data-age]")) {
    item.textContent = `${Math.floor((Number(item.dataset.age) + seconds) / 60)} min ago`;
  }
  if (main.dataset.heldFor !== undefined) {
    const left = Number(main.dataset.heldFor) - seconds;
    const text = document.querySelector("[data-countdown]");
    if (left <= 0) main.classList.add("hold-over");
    else if (text) text.textContent = `${Math.floor(left / 60)} min ${left % 60} s`;
  }
}

function offline(show) {
  const bar = document.getElementById("offline");
  if (bar) bar.hidden = !show;
}

async function ask(address) {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 8000);
  try {
    const reply = await fetch(address, { cache: "no-store", signal: stop.signal });
    return [reply, await reply.text()];
  } finally {
    clearTimeout(timer);
  }
}

const statuses = () =>
  new Map([...document.querySelectorAll(".map .bay")].map((b) => [b.dataset.bay, b.dataset.status]));

function focusName() {
  const at = document.activeElement;
  if (!at || at === document.body) return null;
  if (at.id) return `#${CSS.escape(at.id)}`;
  if (at.dataset.bay) return `.map [data-bay="${CSS.escape(at.dataset.bay)}"]`;
  if (at.name) return `[name="${CSS.escape(at.name)}"][value="${CSS.escape(at.value)}"]`;
  return null;
}

// Puts the new page in place. The visitor keeps the scroll position, focus and open lists.
function replace(page) {
  const before = statuses();
  const focus = focusName();
  const open = [...document.querySelectorAll("details")].map((d) => d.open);
  const [x, y] = [scrollX, scrollY];
  document.dispatchEvent(new Event("page:leaving"));
  document.body.replaceChildren(...page.body.childNodes);
  document.body.className = page.body.className;
  const lists = document.querySelectorAll("details");
  if (lists.length === open.length) lists.forEach((d, i) => (d.open = open[i]));
  for (const bay of document.querySelectorAll(".map .bay")) {
    const old = before.get(bay.dataset.bay);
    if (old && old !== bay.dataset.status) bay.classList.add("changed");
  }
  document.dispatchEvent(new Event("page:new"));
  if (focus) document.querySelector(focus)?.focus({ preventScroll: true });
  scrollTo({ left: x, top: y, behavior: "instant" });
}

async function load() {
  if (loading || sending) return;
  loading = true;
  lastLoad = Date.now();
  const start = { page: performance.now(), wall: Date.now() };
  try {
    const [reply, text] = await ask(view().dataset.from || location.href);
    if (sending) return;
    if (!reply.ok) {
      view().classList.add("expired");
      offline(false);
    } else {
      since = start;
      replace(new DOMParser().parseFromString(text, "text/html"));
    }
  } catch {
    offline(true); // the last view stays until its own limit
  } finally {
    loading = false;
    hideOld();
  }
}

// Asks for the small status first, and loads the page only when something is different.
async function watch() {
  if (loading || sending) return;
  lastLoad = Date.now();
  try {
    const [reply, text] = await ask(view().dataset.watch);
    if (!reply.ok) return;
    offline(false);
    const s = JSON.parse(text);
    const bays = s.bays.map((b) => b.status);
    const seen = [s.version, s.site_status, s.last_attempt, s.observed_at].concat(bays);
    if (seen.join("/") !== view().dataset.seen) await load();
  } catch {
    offline(true);
  }
}

function tick() {
  const now = Date.now();
  const slept = now - lastTick > SLEEP_MS || now < lastTick;
  lastTick = now;
  const { reload, watch: address } = view().dataset;
  const every = address ? WATCH_MS : Number(reload || 0) * 1000;
  if (every && slept) {
    view().classList.add("expired"); // do not trust the old view after a pause
    load();
  } else if (every && now - lastLoad >= every) {
    if (address) watch();
    else load();
  }
  hideOld();
}

hideOld();
setInterval(tick, 1000);
document.addEventListener("visibilitychange", () => document.hidden || tick());
addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
addEventListener("offline", () => offline(true));
addEventListener("online", () => {
  offline(false);
  if (view().dataset.watch || view().dataset.reload) load();
});
document.addEventListener("submit", (event) => {
  if (event.target.method !== "post") return;
  sending = true;
  const button = event.submitter || event.target.querySelector("button:not([type=button])");
  if (button) {
    button.disabled = true;
    button.textContent = "Working\u2026";
  }
});
document.addEventListener("click", (event) => {
  if (!event.target.closest("[data-full]")) return;
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen?.();
});
const showFull = () =>
  document.querySelectorAll("[data-full]").forEach((b) => (b.hidden = !document.fullscreenEnabled));
document.addEventListener("page:new", showFull);
showFull();
document.getElementById("problem")?.focus();
