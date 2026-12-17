(() => {
  let theme = "light";
  try { const saved = localStorage.getItem("portfolio-theme"); if (["light","dark"].includes(saved)) theme = saved; } catch (_) {}
  document.documentElement.dataset.theme = theme;
})();
