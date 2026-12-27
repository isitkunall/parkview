import { drawLine } from "/static/js/line.js";

// Two stored visits, each with and without the map.
const box = document.querySelector("[data-drives]");
if (box) {
  const pairs = Array.from(box.querySelectorAll("[data-drive]"));
  const show = (name) => {
    for (const pair of pairs) {
      pair.hidden = pair.dataset.drive !== name;
      if (!pair.hidden) pair.querySelectorAll(".route").forEach(drawLine);
    }
  };
  box.addEventListener("change", (e) => show(e.target.value));
  show(box.querySelector("input:checked").value);
}
