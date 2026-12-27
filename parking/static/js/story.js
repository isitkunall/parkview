// The phone beside the four steps shows the screen of the step that is being read.
const stage = document.querySelector("[data-stage]");
const steps = Array.from(document.querySelectorAll(".story-steps [data-step]"));
if (stage) {
  const show = (step) => {
    stage.dataset.at = step.dataset.step;
    for (const s of steps) s.classList.toggle("on", s === step);
  };
  const watch = new IntersectionObserver(
    (seen) => seen.forEach((s) => s.isIntersecting && show(s.target)),
    { rootMargin: "-48% 0px -48% 0px" },
  );
  steps.forEach((step) => watch.observe(step));
}
