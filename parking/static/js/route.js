import { drawLine } from "/static/js/line.js";

const line = document.querySelector(".map .route");
if (line) {
  drawLine(line);
  const again = document.querySelector("[data-again]");
  if (again) {
    again.hidden = false;
    again.addEventListener("click", () => {
      document.querySelector(".lot-map").scrollIntoView({ block: "nearest" });
      drawLine(line);
    });
  }
}
