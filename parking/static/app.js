"use strict";
// Hides advice when it is too old, reloads the sign, and stops double taps.
// The server decides everything else. Pages also work without this file.
(() => {
  const SLEEP_MS = 5000;
  // Counted from when this page was asked for, not from when it arrived.
  let since = { page: 0, wall: Date.now() - performance.now() };
  let lastTick = Date.now();
  let lastLoad = Date.now();
  let loading = false;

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

  async function load() {
    if (loading) return;
    loading = true;
    lastLoad = Date.now();
    const start = { page: performance.now(), wall: Date.now() };
    const stop = new AbortController();
    const timer = setTimeout(() => stop.abort(), 8000);
    try {
      const reply = await fetch(view().dataset.from || location.href, { cache: "no-store", signal: stop.signal });
      const text = await reply.text();
      if (!reply.ok) {
        view().classList.add("expired");
        offline(false);
      } else {
        const page = new DOMParser().parseFromString(text, "text/html");
        document.body.replaceChildren(...page.body.childNodes);
        document.body.className = page.body.className;
        since = start;
      }
    } catch {
      offline(true); // the last view stays until its own limit
    } finally {
      clearTimeout(timer);
      loading = false;
      hideOld();
    }
  }

  function tick() {
    const now = Date.now();
    const slept = now - lastTick > SLEEP_MS || now < lastTick;
    lastTick = now;
    const every = Number(view().dataset.reload || 0) * 1000;
    if (every && slept) {
      view().classList.add("expired"); // do not trust the old view after a pause
      load();
    } else if (every && now - lastLoad >= every) {
      load();
    }
    hideOld();
  }

  hideOld();
  setInterval(tick, 1000);
  document.addEventListener("visibilitychange", () => document.hidden || tick());
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
  window.addEventListener("offline", () => offline(true));
  window.addEventListener("online", () => offline(false));
  document.addEventListener("submit", (event) => {
    const button = event.target.querySelector("button");
    if (button) {
      button.disabled = true;
      button.textContent = "Working\u2026";
    }
  });
  const problem = document.getElementById("problem");
  if (problem) problem.focus();
})();
