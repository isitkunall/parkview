// The opening: a real camera photo becomes the parking map, and a car drives to an empty bay.
// The finished map is already in the page, so nothing is lost without this file.
const stage = document.querySelector("[data-stage]");
const gsap = window.gsap;
const find = (css) => stage.querySelector(css);
const numbers = (text) => text.trim().split(/[ ,]+/).map(Number);

function build() {
  const shapes = Array.from(stage.querySelectorAll(".outlines polygon"));
  const paths = shapes.map((shape) => ({
    shape,
    from: numbers(shape.getAttribute("points")),
    to: numbers(shape.dataset.plan),
  }));
  const shot = find(".shot");
  const outlines = find(".outlines");
  const roads = stage.querySelectorAll(".drive");
  const road = roads[0];
  const car = find(".mover");
  const caption = find("[data-caption]");
  const first = caption.textContent;
  const long = road.getTotalLength();
  const target = find(`.plan [data-bay="${car.dataset.end}"]`);
  const empty = stage.querySelectorAll(".outlines .o-available").length;
  const at = { morph: 0, drive: 0 };

  const move = () => {
    for (const { shape, from, to } of paths) {
      const points = from.map((v, i) => (v + (to[i] - v) * at.morph).toFixed(1));
      shape.setAttribute("points", points.join(" "));
    }
  };
  const drive = () => {
    const here = road.getPointAtLength(long * at.drive);
    const back = road.getPointAtLength(Math.max(long * at.drive - 7, 0));
    const next = road.getPointAtLength(Math.min(long * at.drive + 7, long));
    const turn = (Math.atan2(next.y - back.y, next.x - back.x) * 180) / Math.PI;
    car.setAttribute("transform", `translate(${here.x} ${here.y}) rotate(${turn})`);
    for (const r of roads) r.style.strokeDashoffset = long * (1 - at.drive);
  };
  const say = (text) => () => (caption.textContent = text);

  for (const r of roads) r.style.strokeDasharray = long;
  const line = gsap.timeline({ paused: true });
  line
    .set(shot, { opacity: 1 }, 0)
    .set([outlines, ...roads, car], { opacity: 0 }, 0)
    .set(car, { visibility: "visible" }, 0)
    .set(shapes, { opacity: 0 }, 0)
    .call(say(first), [], 0)
    .call(() => target.classList.remove("own"), [], 0)
    .set(outlines, { opacity: 1 }, 0.7)
    .to(shapes, { opacity: 1, duration: 0.25, stagger: 0.12 }, 0.7)
    .call(say(`The program checks each bay. ${empty} of ${shapes.length} are empty.`), [], 1.6)
    .to(at, { morph: 1, duration: 1.5, ease: "power2.inOut", onUpdate: move }, 2.9)
    .to(shot, { opacity: 0, duration: 1.1, ease: "power1.inOut" }, 3)
    .call(say("The same bays on the map."), [], 3.6)
    .to(outlines, { opacity: 0, duration: 0.4 }, 4.5)
    .call(() => target.classList.add("own"), [], 5)
    .call(say(`${car.dataset.end} is empty. The route leads there.`), [], 5)
    .set([...roads, car], { opacity: 1 }, 5)
    .to(at, { drive: 1, duration: 2.8, ease: "power1.inOut", onUpdate: drive }, 5.1);
  return () => {
    at.morph = 0;
    at.drive = 0;
    move();
    drive();
    line.restart();
  };
}

if (stage) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (gsap) {
    const play = build();
    const button = find("[data-replay]");
    button.hidden = false;
    if (still) button.textContent = "Play animation";
    else play();
    button.addEventListener("click", play);
  }
  stage.classList.add("ready");
}
