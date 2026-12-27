// The working parts of both previews: search, bay choice, summary. Nothing is sent anywhere and no booking is made.
(() => {
  const data = window.KHAALI;
  const one = (css, from = document) => from.querySelector(css);
  const all = (css, from = document) => Array.from(from.querySelectorAll(css));
  const time = { 30: "30 minutes", 60: "1 hour", 120: "2 hours", 240: "4 hours" };
  const paint = ["#e9e4d8", "#3b4148", "#8b2f27", "#c9ccd0"];
  const car = (n) => `<svg class="auto" viewBox="0 0 60 120" aria-hidden="true">
    <ellipse cx="31" cy="62" rx="29" ry="57" fill="#0003"/>
    <path d="M12 20C12 8 20 3 30 3s18 5 18 17l2 30v44c0 14-7 22-20 22s-20-8-20-22V50z" fill="${paint[n % 4]}" stroke="#0006"/>
    <path d="M8 40l-5 4v5l6-2zM52 40l5 4v5l-6-2z" fill="${paint[n % 4]}" stroke="#0006"/>
    <path d="M14 42c5-7 27-7 32 0l-4 14c-6-3-18-3-24 0z" fill="#15191d"/><path d="M18 88c7 3 17 3 24 0l3 11c-6 5-24 5-30 0z" fill="#15191d"/>
    <path d="M13 47l4 11v27l-4 9zM47 47l-4 11v27l4 9z" fill="#15191dcc"/><path d="M19 60h22v24H19z" fill="#ffffff1f"/>
    <path d="M14 13c2-4 5-6 8-7l-2 7zM46 13c-2-4-5-6-8-7l2 7z" fill="#fff3c4"/><path d="M14 107l8 5M46 107l-8 5" stroke="#d3322a" stroke-width="4" stroke-linecap="round"/></svg>`;
  const tick = '<span class="dot"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.500 6.500 12 13 4.500"/></svg></span>';
  const spot = (b, n) => b.free
    ? `<button type="button" class="spot" data-bay="${b.id}" aria-pressed="false" aria-label="Bay ${b.id}, free">${b.id}${tick}<small>Free</small></button>`
    : `<div class="spot taken" role="img" aria-label="Bay ${b.id}, car">${b.id}${car(n)}</div>`;

  const chooser = one("[data-chooser]");
  const zone = (z, way) => {
    const bays = data.bays.filter((b) => b.zone === z);
    const head = `<div class="zone-head"><h3>Zone ${z}</h3><p>${bays.filter((b) => b.free).length} of ${bays.length} free</p></div>`;
    const lane = `<div class="lane"><span>Entrance</span><i></i><span aria-hidden="true">&rarr;</span></div>`;
    const row = `<div class="row-bays">${bays.map(spot).join("")}</div>`;
    return `<div class="zone ${way}">${way === "up" ? head + lane + row : row + lane + head}</div>`;
  };
  // Zone A lies left of the entrance and zone B right of it, with a planted strip between them.
  chooser.innerHTML = zone("A", "up") + '<div class="planted"></div>' + zone("B", "down");

  let bay = "B02";
  const form = one("[data-search]");
  const later = () => form.elements.when.value === "later";
  const say = (name, text) => all(`[data-${name}]`).forEach((e) => (e.textContent = text));
  function show() {
    all(".spot[data-bay]", chooser).forEach((b) => b.setAttribute("aria-pressed", String(!later() && b.dataset.bay === bay)));
    all("[data-now]").forEach((e) => (e.hidden = later()));
    all("[data-later]").forEach((e) => (e.hidden = !later()));
    say("chosen", bay);
    say("zone", `Zone ${bay[0]}`);
    say("stay", time[form.elements.stay.value]);
    say("said", "");
  }
  chooser.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-bay]");
    if (!b) return;
    bay = b.dataset.bay;
    if (later()) form.elements.when.value = "now";
    show();
  });
  form.addEventListener("change", show);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    show();
    const answer = one("#space");
    answer.scrollIntoView();
    one("[data-answer]").focus({ preventScroll: true });
  });
  all("[data-plan]").forEach((a) => a.addEventListener("click", () => { form.elements.when.value = "later"; show(); }));
  all("[data-find]").forEach((a) => a.addEventListener("click", () => { form.elements.when.value = "now"; show(); }));
  one("[data-hold]").addEventListener("click", () => say("said", `Preview only, so nothing was booked. In the real app ${bay} would now be held until ${data.holdUntil}, and your pass would open.`));
  one("[data-request]").addEventListener("submit", (e) => {
    e.preventDefault();
    say("said", "Preview only, so nothing was sent. In the real app this stays a request. You get a bay when you arrive, if one is free.");
  });
  say("count", String(data.count));

  all("[data-camera]").forEach((box) => {
    box.innerHTML = `<svg viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Car park photo. The program marked ${data.camera.bays.filter((b) => b.free).length} of 10 bays as empty."><image href="../assets/camera.webp" width="1280" height="720"/>${data.camera.bays.map((b) => `<polygon class="${b.free ? "" : "car"}" points="${b.outline.map((p) => p.join(",")).join(" ")}"/>`).join("")}</svg>`;
  });
  all("[data-again]").forEach((b) => b.addEventListener("click", () => {
    document.body.classList.remove("play"); void document.body.offsetWidth; document.body.classList.add("play"); scrollTo(0, 0);
  }));
  document.body.classList.add("play");

  // Story steps: marks the one in view. Without this script every step is simply visible.
  const steps = all("[data-step]");
  if (steps.length) {
    const stage = one("[data-stage]");
    const eye = new IntersectionObserver((seen) => seen.forEach((s) => { if (s.isIntersecting) { stage.dataset.at = s.target.dataset.step; steps.forEach((x) => x.classList.toggle("on", x === s.target)); } }), { rootMargin: "-45% 0px -45% 0px" });
    steps.forEach((s) => eye.observe(s));
  }
  show();
})();
