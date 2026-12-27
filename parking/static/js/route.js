import { drawLine } from "/static/js/line.js";

// The route page: draws the line once, puts arrows on it and steps through the directions.
const EVERY = 46; // map units between two arrows
const line = document.querySelector(".map .route");
const steps = Array.from(document.querySelectorAll(".route-page .steps li"));

function arrows(group) {
  const path = group.querySelector(".route-line");
  const long = path.getTotalLength();
  for (let at = EVERY; at < long - EVERY / 2; at += EVERY) {
    const [a, b] = [path.getPointAtLength(at - 1), path.getPointAtLength(at + 1)];
    const turn = (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;
    const mark = document.createElementNS("http://www.w3.org/2000/svg", "path");
    mark.setAttribute("class", "chevron");
    mark.setAttribute("d", "M-2-3 1.500 0-2 3");
    mark.setAttribute("transform", `translate(${b.x} ${b.y}) rotate(${turn})`);
    group.append(mark);
  }
}

if (line) {
  arrows(line);
  drawLine(line);
  let at = 0;
  const show = (n) => {
    at = n % steps.length;
    steps.forEach((s, i) => s.classList.toggle("now", i === at));
    document.querySelector("main").classList.add("stepping");
  };
  if (steps.length) show(0);
  const row = document.querySelector("[data-go]");
  if (row) row.hidden = false;
  document.querySelector("[data-again]")?.addEventListener("click", () => {
    document.querySelector(".lot-map").scrollIntoView({ block: "nearest" });
    drawLine(line);
    if (steps.length) show(0);
  });
  document.querySelector("[data-next]")?.addEventListener("click", () => show(at + 1));
}
