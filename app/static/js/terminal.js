(() => {
  "use strict";

  const form = document.getElementById("terminal-form");
  if (!form) return;
  const input = document.getElementById("terminal-input");
  const output = document.getElementById("terminal-output");
  const dataNode = document.getElementById("portfolio-data");
  const portfolio = dataNode ? JSON.parse(dataNode.textContent) : { projects: [], posts: [], profile: {} };
  const history = [];
  let historyIndex = 0;

  const escapeHTML = (value) => value.replace(/[&<>'"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" }[char]));
  const commands = ["help", "whoami", "projects", "blog", "skills", "contact", "clear", "theme green", "theme amber", "theme cyan"];

  function printCommand(command) {
    const line = document.createElement("div");
    line.className = "terminal-line";
    line.innerHTML = `<span class="prompt">enrique@portfolio:~$</span> ${escapeHTML(command)}`;
    output.appendChild(line);
  }

  function printResult(content, className = "") {
    const result = document.createElement("div");
    result.className = `terminal-result ${className}`;
    result.innerHTML = content;
    output.appendChild(result);
    output.scrollTop = output.scrollHeight;
  }

  function goTo(id) {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
    return `Abriendo /${id} ...`;
  }

  function run(rawCommand) {
    const command = rawCommand.trim();
    const [verb, ...args] = command.toLowerCase().split(/\s+/);
    if (!command) return;
    printCommand(command);
    history.push(command);
    historyIndex = history.length;

    if (verb === "clear") { output.innerHTML = ""; return; }
    if (verb === "help") {
      printResult("Comandos disponibles:\n  whoami       perfil profesional\n  projects     listar proyectos\n  open &lt;slug&gt; abrir caso de estudio\n  blog         últimas guías técnicas\n  read &lt;slug&gt; abrir una guía\n  skills       stack técnico\n  contact      datos de contacto\n  theme &lt;name&gt; green | amber | cyan\n  clear        limpiar terminal");
    } else if (verb === "whoami") {
      printResult(`${escapeHTML(portfolio.profile.name)}\n${escapeHTML(portfolio.profile.role)}\n${escapeHTML(portfolio.profile.headline)}`, "success");
    } else if (verb === "projects" || (verb === "ls" && args.join(" ").includes("project"))) {
      const list = portfolio.projects.map((project) => `<a href="${escapeHTML(project.url)}">${escapeHTML(project.slug)}/</a>  ${escapeHTML(project.category)}`).join("\n");
      printResult(list);
    } else if (verb === "open") {
      const project = portfolio.projects.find((item) => item.slug === args[0]);
      if (project) window.location.assign(project.url);
      else printResult(`project: '${escapeHTML(args[0] || "")}' no encontrado. Ejecuta 'projects'.`, "error");
    } else if (["blog", "posts", "journal"].includes(verb)) {
      const list = portfolio.posts.map((post) => `<a href="${escapeHTML(post.url)}">${escapeHTML(post.slug)}</a>  ${escapeHTML(post.category)}`).join("\n");
      printResult(list || "No hay entradas publicadas.");
    } else if (verb === "read") {
      const post = portfolio.posts.find((item) => item.slug === args[0]);
      if (post) window.location.assign(post.url);
      else printResult(`post: '${escapeHTML(args[0] || "")}' no encontrado. Ejecuta 'blog'.`, "error");
    } else if (["skills", "stack"].includes(verb)) {
      printResult(goTo("skills"), "success");
    } else if (verb === "contact") {
      printResult(`${portfolio.profile.email ? escapeHTML(portfolio.profile.email) + "\n" : ""}${goTo("contact")}`, "success");
    } else if (verb === "theme") {
      const allowed = ["green", "amber", "cyan"];
      if (allowed.includes(args[0])) {
        document.documentElement.dataset.theme = args[0];
        localStorage.setItem("portfolio-theme", args[0]);
        window.dispatchEvent(new CustomEvent("portfolio:theme"));
        document.getElementById("theme-toggle").textContent = args[0].toUpperCase();
        printResult(`Tema ${args[0]} cargado.`, "success");
      } else printResult("Uso: theme green|amber|cyan", "error");
    } else {
      printResult(`bash: ${escapeHTML(verb)}: comando no encontrado. Ejecuta 'help'.`, "error");
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    run(input.value);
    input.value = "";
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowUp") {
      event.preventDefault();
      historyIndex = Math.max(0, historyIndex - 1);
      input.value = history[historyIndex] || "";
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      historyIndex = Math.min(history.length, historyIndex + 1);
      input.value = history[historyIndex] || "";
    } else if (event.key === "Tab") {
      event.preventDefault();
      const match = commands.find((item) => item.startsWith(input.value.toLowerCase()));
      if (match) input.value = match;
    }
  });
})();
