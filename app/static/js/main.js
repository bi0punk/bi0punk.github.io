(() => {
  "use strict";
  document.getElementById("year")?.append(String(new Date().getFullYear()));
  const header = document.querySelector(".site-header");
  const navToggle = document.getElementById("nav-toggle");
  const nav = document.getElementById("site-nav");
  if (header && navToggle && nav) {
    const setOpen = open => {
      header.classList.toggle("nav-open", open);
      navToggle.setAttribute("aria-expanded", String(open));
    };
    navToggle.addEventListener("click", () => setOpen(!header.classList.contains("nav-open")));
    nav.querySelectorAll("a").forEach(link => link.addEventListener("click", () => setOpen(false)));
    document.addEventListener("keydown", event => { if (event.key === "Escape") setOpen(false); });
  }
  const themeToggle = document.getElementById("theme-toggle");
  if (themeToggle) {
    const sync = () => {
      const dark = document.documentElement.dataset.theme !== "light";
      themeToggle.textContent = dark ? "Claro" : "Oscuro";
      themeToggle.setAttribute("aria-pressed", String(dark));
    };
    sync();
    themeToggle.addEventListener("click", () => {
      const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = theme;
      try { localStorage.setItem("portfolio-theme", theme); } catch (_) {}
      sync();
    });
  }
  const filters = [...document.querySelectorAll(".filter[data-filter]")];
  const cards = [...document.querySelectorAll(".project-row[data-tags]")];
  const count = document.getElementById("project-count");
  const empty = document.getElementById("project-empty");
  if (!filters.length) return;
  const applyFilter = filter => {
    const active = filters.find(b => b.dataset.filter === filter) || filters[0];
    filters.forEach(b => {
      b.classList.toggle("active", b === active);
      b.setAttribute("aria-pressed", String(b === active));
    });
    let visible = 0;
    cards.forEach(card => {
      card.hidden = active.dataset.filter !== "all" && !card.dataset.tags.split(/\s+/).includes(active.dataset.filter);
      if (!card.hidden) visible++;
    });
    if (count) count.textContent = visible + (visible === 1 ? " proyecto" : " proyectos");
    if (empty) empty.hidden = visible !== 0;
  };
  filters.forEach(button => button.addEventListener("click", () => {
    const filter = button.dataset.filter;
    const url = new URL(location.href);
    if (filter === "all") url.searchParams.delete("area"); else url.searchParams.set("area", filter);
    history.replaceState(null, "", url);
    applyFilter(filter);
  }));
  applyFilter(new URLSearchParams(location.search).get("area"));
})();
