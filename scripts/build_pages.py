"""Render the public portfolio with Flask and export files for GitHub Pages."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from flask import Flask

from app.content import get_blog_posts, get_portfolio
from app.routes import bp

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DIRECTORY_ENDPOINTS = {"main.blog_index", "main.blog_detail", "main.project_detail"}
STATIC_ATTRIBUTE = re.compile(rb"""(\s(?:href|src)=["'])(/static/)""")


class PagesApp(Flask):
    """Generate URLs for static directory indexes."""

    def url_for(self, endpoint: str, **values) -> str:
        url = super().url_for(endpoint, **values)
        if endpoint in DIRECTORY_ENDPOINTS:
            parts = urlsplit(url)
            return parts._replace(path=parts.path.rstrip("/") + "/").geturl()
        return url


def copy_assets(source: Path, destination: Path) -> None:
    if not source.is_dir():
        return
    if source.is_symlink():
        raise ValueError(f"No se puede publicar un enlace simbólico: {source}")
    for item in source.rglob("*"):
        if item.is_symlink():
            raise ValueError(f"No se puede publicar un enlace simbólico: {item}")
        relative = item.relative_to(source)
        if item.is_file() and all(not part.startswith(".") for part in relative.parts):
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def build_pages(base_url: str, output: Path) -> None:
    base_url = base_url.rstrip("/")
    site = urlsplit(base_url)
    if (
        site.scheme not in {"http", "https"}
        or not site.hostname
        or site.username is not None
        or site.query
        or site.fragment
        or not re.fullmatch(r"(?:/[A-Za-z0-9_.-]+)*", site.path)
        or any(part in {".", ".."} for part in site.path.split("/"))
    ):
        raise ValueError("Usa una URL base HTTP o HTTPS, con la ruta del repositorio si aplica.")

    output = output.absolute()
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ValueError(f"El directorio de salida debe ser nuevo o estar vacío: {output}")

    source = PROJECT_ROOT / "app" / "static"
    content = PROJECT_ROOT / "content"
    app = PagesApp(
        __name__,
        template_folder=str(PROJECT_ROOT / "app" / "templates"),
        static_folder=str(source),
        static_url_path="/static",
    )
    app.config.update(CONTENT_DIR=content, STATIC_EXPORT=True, TESTING=True)
    app.register_blueprint(bp)
    _, projects = get_portfolio(content)
    posts = get_blog_posts(content)

    pages = [
        ("/", "index.html", 200),
        ("/blog", "blog/index.html", 200),
        ("/blog/feed.xml", "blog/feed.xml", 200),
        ("/__missing__", "404.html", 404),
    ]
    for route, entries in (("projects", projects), ("blog", posts)):
        for entry in entries:
            slug = entry["slug"]
            if not re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", slug):
                raise ValueError(f"Slug inválido para Pages: {slug}")
            pages.append((f"/{route}/{slug}", f"{route}/{slug}/index.html", 200))

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pages-", dir=output.parent) as work:
        artifact = Path(work) / "site"
        client = app.test_client()
        seen = set()
        for route, filename, status in pages:
            if filename in seen:
                raise ValueError(f"Ruta duplicada: {route}")
            seen.add(filename)
            response = client.get(route, base_url=base_url)
            if response.status_code != status:
                raise RuntimeError(
                    f"{route} devolvió HTTP {response.status_code}, se esperaba {status}"
                )
            body = response.get_data()
            if filename.endswith(".html") and site.path:
                # Quarto stores published image paths in Markdown starting with /static/.
                body = STATIC_ATTRIBUTE.sub(
                    lambda match: match[1] + site.path.encode() + match[2], body
                )
            target = artifact / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)

        for folder in ("css", "fonts", "js", "images", "diagrams", "demos", "documents"):
            copy_assets(source / folder, artifact / "static" / folder)
        for asset in ("favicon.svg",):
            path = source / asset
            if path.is_file():
                (artifact / "static").mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, artifact / "static" / asset)
        for folder in ("blog", "quarto"):
            for post in posts:
                relative = Path("generated") / folder / post["slug"]
                copy_assets(source / relative, artifact / "static" / relative)

        (artifact / ".nojekyll").touch()
        artifact.rename(output)

    print(f"Sitio generado en {output} ({len(pages)} archivos de páginas y RSS)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="URL pública del sitio o URL local")
    parser.add_argument("--output", type=Path, default=Path("_site"))
    args = parser.parse_args()
    try:
        build_pages(args.base_url, args.output)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
