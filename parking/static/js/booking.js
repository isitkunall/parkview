// Joins the map, the bay buttons and the time buttons. The form works without this file.
let chosen = null; // kept while a new result is brought in

function words(m) {
  const h = Math.floor(m / 60);
  const parts = [];
  if (h) parts.push(`${h} ${h === 1 ? "hour" : "hours"}`);
  if (m % 60 || !h) parts.push(`${m % 60} min`);
  return parts.join(" ");
}

function stays(changed) {
  for (const row of document.querySelectorAll("[data-stays]")) {
    const field = document.getElementById(row.dataset.stays || "stay");
    const mark = () => {
      for (const b of row.children) {
        b.setAttribute("aria-pressed", String(b.dataset.stay === field.value));
      }
      changed?.();
    };
    row.hidden = false;
    row.addEventListener("click", (e) => {
      const button = e.target.closest("[data-stay]");
      if (!button) return;
      field.value = button.dataset.stay;
      mark();
    });
    field.addEventListener("input", mark);
    mark();
  }
}

function saved(place) {
  try {
    return JSON.parse(sessionStorage.getItem(place));
  } catch {
    return null; // private window: nothing is kept
  }
}

function save(place, value) {
  try {
    sessionStorage.setItem(place, JSON.stringify(value));
  } catch {
    /* private window: nothing is kept */
  }
}

function book(form) {
  const place = `bay:${document.querySelector("main").dataset.site}`;
  const field = form.elements.stay_minutes;
  const note = form.querySelector("[data-pick]");
  const usual = note.textContent;
  const radios = Array.from(form.querySelectorAll("[name=bay]"));
  const bar = document.querySelector("[data-pick-bar]"); // only drawn on phones
  const picked = () => radios.find((r) => r.checked)?.value || "";

  function show(message) {
    const id = picked();
    document.querySelectorAll(".map .picked").forEach((b) => b.classList.remove("picked"));
    const bay = id && document.querySelector(`.map .bay[data-bay="${CSS.escape(id)}"]`);
    if (bay) bay.classList.add("picked");
    // The dotted line is only a guide to a zone. It must not lead away from the chosen bay.
    document.querySelector(".lot-map")?.classList.toggle("chosen", Boolean(bay));
    note.textContent = message || (bay ? `${id} is in Zone ${bay.dataset.zone}.` : usual);
    const time = field.validity.valid ? ` for ${words(Number(field.value))}` : "";
    form.querySelector("[data-review]").textContent =
      `${id || "The closest empty bay"}${time}. Held for 5 minutes. Tell us when you have parked.`;
    form.querySelector("[data-hold]").textContent = id ? `Hold ${id}` : "Hold a space";
    form.querySelector("[data-sum-bay]").textContent = id || "Nearest";
    save(place, [id, field.value]);
    if (bar) {
      bar.querySelector("[data-pick-name]").textContent = id;
      bar.querySelector("[data-pick-time]").textContent = time;
      bar.querySelector("[data-pick-hold]").textContent = `Hold ${id}`;
      if (!id) bar.hidden = true;
    }
  }

  let message = "";
  const asked = new URLSearchParams(location.search).has("stay");
  const before = chosen || (asked ? null : saved(place));
  if (before && (chosen || !document.getElementById("problem"))) {
    const [id, stay] = before;
    if (stay) field.value = stay;
    const radio = radios.find((r) => r.value === id);
    if (radio) radio.checked = true;
    else if (id) message = `${id} is not free any more. We choose for you, or pick another bay.`;
  }
  form.addEventListener("change", (e) => e.target.name === "bay" && show());
  form.addEventListener("submit", () => {
    chosen = null;
    save(place, null);
  });
  document.querySelector(".lot-map")?.addEventListener("bay:pick", ({ detail: bay }) => {
    const radio = radios.find((r) => r.value === bay.dataset.bay);
    if (!radio) {
      show(`${bay.dataset.bay}: ${bay.dataset.label}. Choose a green bay.`);
      return;
    }
    radio.checked = true;
    show();
    if (bar) bar.hidden = false;
  });
  // The bar is only for the time when the real button is out of sight.
  if (bar) {
    new IntersectionObserver(([seen]) => seen.isIntersecting && (bar.hidden = true)).observe(
      form.querySelector("[data-hold]"),
    );
  }
  stays(() => show(message));
  message = "";
  document.addEventListener("page:leaving", () => (chosen = [picked(), field.value]), {
    once: true,
  });
}

function start() {
  const form = document.querySelector("[data-book]");
  if (form) book(form);
  else stays();
  // The pass opens like a printed ticket, once.
  const pass = document.querySelector("[data-pass]");
  if (pass) {
    const key = `pass:${pass.dataset.pass}`;
    if (!saved(key)) pass.classList.add("issued");
    save(key, 1);
  }
}
document.addEventListener("page:new", start);
start();
