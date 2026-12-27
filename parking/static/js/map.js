// Moves the drawn car park: zoom, drag, pinch, arrow keys and a short note for each bay.
// It never changes what the server said. "bay:pick" tells other files which bay was chosen.
const NARROW = 460;
const CLOSEST = 4;
const kept = []; // the visitor's view stays when the page brings in a new result

const numbers = (text) => text.split(/[ ,]+/).map(Number);
const calm = matchMedia("(prefers-reduced-motion: reduce)");

function setUp(box, index) {
  const svg = box.querySelector(".map");
  const tip = box.querySelector(".tip");
  const whole = numbers(svg.getAttribute("viewBox"));
  const first = () =>
    box.dataset.core && box.clientWidth < NARROW ? numbers(box.dataset.core) : whole;
  const down = new Map(); // fingers or mouse button on the map
  let far = 0;
  let gap = 0;
  let base = first();
  let now = kept[index] || base;
  let moving = 0;

  const hide = () => tip?.classList.remove("show");

  function show(next, soon = true) {
    const w = Math.min(Math.max(next[2], whole[2] / CLOSEST), whole[2]);
    const h = (w * next[3]) / next[2];
    const cx = Math.min(Math.max(next[0] + next[2] / 2, whole[0]), whole[0] + whole[2]);
    const cy = Math.min(Math.max(next[1] + next[3] / 2, whole[1]), whole[1] + whole[3]);
    const from = now;
    const to = [cx - w / 2, cy - h / 2, w, h];
    now = to;
    kept[index] = to[2] === base[2] && to[0] === base[0] ? undefined : to;
    box.classList.toggle("zoomed", w < whole[2] - 1);
    hide();
    cancelAnimationFrame(moving);
    if (soon || calm.matches) {
      svg.setAttribute("viewBox", to.join(" "));
      return;
    }
    const start = performance.now();
    const step = (time) => {
      const t = Math.min((time - start) / 220, 1);
      const k = 1 - (1 - t) ** 3;
      svg.setAttribute("viewBox", from.map((v, i) => v + (to[i] - v) * k).join(" "));
      if (t < 1) moving = requestAnimationFrame(step);
    };
    moving = requestAnimationFrame(step);
  }

  const place = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());

  function zoom(k, at, soon) {
    const w = Math.min(Math.max(now[2] * k, whole[2] / CLOSEST), whole[2]);
    const r = w / now[2];
    const c = at || { x: now[0] + now[2] / 2, y: now[1] + now[3] / 2 };
    show([c.x - (c.x - now[0]) * r, c.y - (c.y - now[1]) * r, w, now[3] * r], soon);
  }

  // A note beside the bay
  function note(bay) {
    if (!tip) return;
    const { bay: id, zone, label, note: more } = bay.dataset;
    tip.textContent = `${id}, Zone ${zone}: ${label}${more ? `. ${more}` : ""}`;
    const a = bay.getBoundingClientRect();
    const b = box.getBoundingClientRect();
    const middle = a.left + a.width / 2 - b.left - tip.offsetWidth / 2;
    const left = Math.min(Math.max(middle, 8), b.width - tip.offsetWidth - 8);
    const above = a.top - b.top - tip.offsetHeight - 8;
    const top = above > 4 ? above : a.bottom - b.top + 8;
    tip.style.transform = `translate(${left}px, ${top}px)`;
    tip.classList.add("show");
  }
  svg.addEventListener("pointerover", (e) => {
    const bay = e.target.closest(".bay");
    if (e.pointerType === "mouse" && bay && !down.size) note(bay);
  });
  svg.addEventListener("pointerout", hide);
  svg.addEventListener("focusin", (e) => {
    const bay = e.target.closest(".bay");
    if (bay && e.target.matches(":focus-visible")) note(bay);
  });
  svg.addEventListener("focusout", hide);

  // Drag with one finger or the mouse, zoom with two fingers
  svg.addEventListener("pointerdown", (e) => {
    if (e.button) return;
    down.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (down.size === 1) far = 0;
    gap = 0;
  });
  addEventListener("pointermove", (e) => {
    const last = down.get(e.pointerId);
    if (!last || !svg.isConnected) return;
    const dx = e.clientX - last.x;
    const dy = e.clientY - last.y;
    down.set(e.pointerId, { x: e.clientX, y: e.clientY });
    far += Math.hypot(dx, dy);
    if (down.size === 2) {
      const [a, b] = Array.from(down.values());
      const apart = Math.hypot(a.x - b.x, a.y - b.y);
      if (gap) zoom(gap / apart, place((a.x + b.x) / 2, (a.y + b.y) / 2), true);
      gap = apart;
    } else if (box.classList.contains("zoomed") && far > 6) {
      const k = svg.getScreenCTM().a;
      show([now[0] - dx / k, now[1] - dy / k, now[2], now[3]]);
    }
  });
  const up = (e) => down.delete(e.pointerId);
  addEventListener("pointerup", up);
  addEventListener("pointercancel", up);
  svg.addEventListener(
    "wheel",
    (e) => {
      if (!e.ctrlKey && !e.metaKey) return; // a plain wheel scrolls the page
      e.preventDefault();
      zoom(e.deltaY > 0 ? 1.15 : 0.87, place(e.clientX, e.clientY), true);
    },
    { passive: false },
  );
  box.querySelector(".map-tools")?.addEventListener("click", (e) => {
    const way = e.target.closest("button")?.dataset.zoom;
    if (way === "in") zoom(0.66, null, false);
    if (way === "out") zoom(1.5, null, false);
    if (way === "all") show(whole, false);
  });

  // Choosing a bay
  const bays = Array.from(svg.querySelectorAll(".bay.can"));
  const pick = (bay) =>
    box.dispatchEvent(new CustomEvent("bay:pick", { bubbles: true, detail: bay }));
  svg.addEventListener("click", (e) => {
    const bay = e.target.closest(".bay.can");
    if (bay && far < 10) pick(bay);
  });
  svg.addEventListener("keydown", (e) => {
    const bay = e.target.closest(".bay.can");
    if (!bay) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      pick(bay);
      return;
    }
    const ways = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const way = ways[e.key];
    if (!way) return;
    e.preventDefault();
    const middle = (b) => {
      const r = b.querySelector(".floor").getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
    };
    const here = middle(bay);
    let best = null;
    let least = Infinity;
    for (const other of bays) {
      const there = middle(other);
      const [dx, dy] = [there.x - here.x, there.y - here.y];
      const ahead = dx * way[0] + dy * way[1];
      const cost = ahead + 3 * (Math.abs(dx * way[1]) + Math.abs(dy * way[0]));
      if (other !== bay && ahead > 4 && cost < least) {
        best = other;
        least = cost;
      }
    }
    if (best) {
      bay.setAttribute("tabindex", "-1");
      best.setAttribute("tabindex", "0");
      best.focus();
    }
  });

  show(now);
  new ResizeObserver(() => {
    const next = first();
    if (next.join() === base.join()) return;
    base = next;
    show(next);
  }).observe(box);
}

const start = () => document.querySelectorAll("[data-map]").forEach(setUp);
document.addEventListener("page:new", start);
start();
