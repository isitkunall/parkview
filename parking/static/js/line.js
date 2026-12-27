// Draws a route line once from its start to its end.
export function drawLine(group) {
  group.classList.remove("drawing");
  for (const line of group.querySelectorAll(".route-back, .route-line")) {
    const long = Math.ceil(line.getTotalLength());
    line.style.setProperty("--long", long);
    line.style.strokeDasharray = long;
    line.addEventListener("animationend", () => (line.style.strokeDasharray = ""), { once: true });
  }
  group.getBoundingClientRect(); // lets the same animation start again
  group.classList.add("drawing");
}
