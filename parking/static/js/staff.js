// Staff pages: a bay on the map, in the list or in the photo is always the same bay.
function start() {
  for (const site of document.querySelectorAll(".site")) {
    site.addEventListener("bay:pick", ({ detail: bay }) => {
      site.querySelectorAll(".picked").forEach((b) => b.classList.remove("picked"));
      bay.classList.add("picked");
      for (const tools of site.querySelectorAll("[data-bay-tools]")) {
        const mine = tools.dataset.bayTools === bay.dataset.bay;
        tools.open = mine;
        tools.classList.toggle("chosen-bay", mine);
        if (mine) tools.scrollIntoView({ block: "nearest" });
      }
    });
  }
  const look = document.querySelector(".vision");
  const light = (id) => {
    for (const x of look.querySelectorAll("tr[data-bay], .find")) {
      x.classList.toggle("look-at", x.dataset.bay === id);
    }
  };
  look?.addEventListener("pointerover", (e) => {
    light(e.target.closest("tr[data-bay], .find")?.dataset.bay || null);
  });
  look?.addEventListener("pointerleave", () => light(null));
  const lines = document.querySelector("[data-lines]");
  lines?.addEventListener("click", () => {
    const bare = lines.closest("section").querySelector("[data-photo]").classList.toggle("bare");
    lines.setAttribute("aria-pressed", String(!bare));
    lines.textContent = bare ? "Show outlines" : "Hide outlines";
  });
}
document.addEventListener("page:new", start);
start();
