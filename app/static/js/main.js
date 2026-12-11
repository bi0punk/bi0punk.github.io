(() => {
  "use strict";
  document.getElementById("year")?.append(String(new Date().getFullYear()));

  const themes = ["green", "amber", "cyan"];
  const root = document.documentElement;
  const themeButton = document.getElementById("theme-toggle");
  const savedTheme = localStorage.getItem("portfolio-theme");
  if (themes.includes(savedTheme)) root.dataset.theme = savedTheme;
  if (themeButton) {
    themeButton.textContent = root.dataset.theme.toUpperCase();
    themeButton.addEventListener("click", () => {
      const next = themes[(themes.indexOf(root.dataset.theme) + 1) % themes.length];
      root.dataset.theme = next;
      themeButton.textContent = next.toUpperCase();
      localStorage.setItem("portfolio-theme", next);
      window.dispatchEvent(new CustomEvent("portfolio:theme"));
    });
  }

  const fxButton = document.getElementById("fx-toggle");
  const fxDisabled = localStorage.getItem("portfolio-fx") === "off";
  document.body.classList.toggle("fx-off", fxDisabled);
  if (fxButton) {
    fxButton.textContent = fxDisabled ? "FX OFF" : "FX ON";
    fxButton.setAttribute("aria-pressed", String(!fxDisabled));
    fxButton.addEventListener("click", () => {
      const active = document.body.classList.contains("fx-off");
      document.body.classList.toggle("fx-off", !active);
      localStorage.setItem("portfolio-fx", active ? "on" : "off");
      fxButton.textContent = active ? "FX ON" : "FX OFF";
      fxButton.setAttribute("aria-pressed", String(active));
      window.dispatchEvent(new CustomEvent("portfolio:fx", { detail: { active } }));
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
