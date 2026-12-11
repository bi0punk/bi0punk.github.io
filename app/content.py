from __future__ import annotations

import json
import math
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import bleach
import markdown
import yaml
from markupsafe import Markup


class ContentError(RuntimeError):
    """Raised when editable portfolio content is invalid."""


@lru_cache(maxsize=4)
def load_json(path: Path) -> Any:
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise ContentError(f"No se pudo cargar {path.name}: {exc}") from exc


def get_portfolio(content_dir: Path) -> tuple[dict, list[dict]]:
    profile = load_json(content_dir / "profile.json")
    projects = load_json(content_dir / "projects.json")
    return profile, projects


REQUIRED_POST_FIELDS = {"title", "summary", "published", "category", "tags", "level"}
ALLOWED_TAGS = {
    "a",
    "blockquote",
    "br",
    "code",
    "div",
    "em",
    "h2",
    "h3",
    "h4",
    "hr",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "span",
    "strong",
    "table",
    "tbody",
    "td",
    "th",
    "thead",
    "tr",
    "ul",
}
ALLOWED_ATTRIBUTES = {
    "*": ["id"],
    "a": ["href", "title"],
    "img": ["src", "alt", "title", "width", "height"],
    "code": ["class"],
    "div": ["class"],
    "span": ["class"],
}


def _split_frontmatter(text: str, path: Path) -> tuple[dict, str]:
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", text, re.DOTALL)
    if not match:
        raise ContentError(f"{path.name} no contiene frontmatter YAML válido")
    metadata = yaml.safe_load(match.group(1)) or {}
    if not isinstance(metadata, dict):
        raise ContentError(f"Frontmatter inválido en {path.name}")
    missing = REQUIRED_POST_FIELDS - metadata.keys()
    if missing:
        raise ContentError(f"Faltan campos en {path.name}: {', '.join(sorted(missing))}")
    return metadata, match.group(2).strip()


def render_markdown_body(body: str) -> dict:
    renderer = markdown.Markdown(
        extensions=["fenced_code", "codehilite", "tables", "toc", "sane_lists"],
        extension_configs={
            "toc": {"permalink": False, "toc_depth": "2-3"},
            "codehilite": {"css_class": "codehilite", "guess_lang": False},
        },
    )
    rendered = renderer.convert(body)
    safe_html = bleach.clean(
        rendered,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )
    word_count = len(re.findall(r"\b\w+\b", body, flags=re.UNICODE))
    return {
        "body": Markup(safe_html),
        "toc": Markup(bleach.clean(renderer.toc, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES)),
        "reading_time": max(1, math.ceil(word_count / 220)),
        "word_count": word_count,
    }


def render_post_file(path: Path) -> dict:
    metadata, body = _split_frontmatter(path.read_text(encoding="utf-8"), path)
    metadata.update(slug=path.stem, **render_markdown_body(body))
    if isinstance(metadata.get("published"), str):
        try:
            metadata["published"] = date.fromisoformat(metadata["published"])
        except ValueError:
            pass
    metadata["tags"] = list(metadata.get("tags", []))
    return metadata


def get_blog_posts(content_dir: Path) -> list[dict]:
    blog_dir = content_dir / "blog"
    posts = [render_post_file(path) for path in blog_dir.glob("*.md")]
    return sorted(posts, key=lambda post: str(post["published"]), reverse=True)
