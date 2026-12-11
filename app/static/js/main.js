(() => {
  "use strict";

  document.getElementById("year")?.append(String(new Date().getFullYear()));

  const topbar = document.querySelector(".topbar");
  const navToggle = document.getElementById("nav-toggle");
  const nav = document.getElementById("site-nav");
  if (topbar && navToggle && nav) {
    const setOpen = (open) => {
      topbar.classList.toggle("nav-open", open);
      navToggle.setAttribute("aria-expanded", String(open));
    };
    navToggle.addEventListener("click", () => {
      setOpen(!topbar.classList.contains("nav-open"));
    });
    nav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setOpen(false));
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setOpen(false);
    });
  }

  document.querySelectorAll(".filter").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".filter").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      const filter = button.dataset.filter;
      document.querySelectorAll(".project-card").forEach((card) => {
        card.hidden = filter !== "all" && !card.dataset.tags.includes(filter);
      });
    });
  });
})();
