(() => {
  "use strict";

  const form = document.querySelector("[data-static-blog]");
  if (!form) return;

  const query = form.elements.namedItem("q");
  const category = form.elements.namedItem("category");
  const reset = form.querySelector(".reset-link");
  const posts = Array.from(document.querySelectorAll(".post-row[data-category]"));
  const empty = document.querySelector(".blog-page .empty-state");
  const status = document.getElementById("blog-status");

  function filterPosts() {
    const searchTerm = query.value.trim().toLocaleLowerCase("es");
    let visible = 0;
    for (const post of posts) {
      const matchesQuery = post.dataset.search.toLocaleLowerCase("es").includes(searchTerm);
      const matchesCategory = !category.value || post.dataset.category === category.value;
      post.hidden = !(matchesQuery && matchesCategory);
      if (!post.hidden) visible += 1;
    }
    empty.hidden = visible > 0;
    reset.hidden = !searchTerm && !category.value;
    status.textContent = `${visible} ${visible === 1 ? "artículo" : "artículos"}`;
  }

  function readUrl() {
    const params = new URLSearchParams(window.location.search);
    query.value = params.get("q") || "";
    category.value = params.get("category") || "";
    filterPosts();
  }

  function applyFilters() {
    const url = new URL(form.action);
    if (query.value.trim()) url.searchParams.set("q", query.value.trim());
    if (category.value) url.searchParams.set("category", category.value);
    if (url.href !== window.location.href) window.history.pushState(null, "", url);
    filterPosts();
  }

  let inputTimer;
  query.addEventListener("input", () => {
    clearTimeout(inputTimer);
    inputTimer = setTimeout(filterPosts, 120);
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilters();
  });
  category.addEventListener("change", applyFilters);
  window.addEventListener("popstate", readUrl);
  readUrl();
})();
