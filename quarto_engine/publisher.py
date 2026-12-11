from __future__ import annotations

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

from blog_engine.frontmatter import FRONTMATTER_RE, save
from blog_engine.social_card import generate_social_cards

from .storage import QuartoEntry, transition


def publish_rendered(
    entry: QuartoEntry,
    quarto_root: Path,
    content_root: Path,
    asset_root: Path,
    social_root: Path,
) -> Path:
    if entry.metadata.get("render_status") != "success":
        raise ValueError("Primero debes completar un render Quarto válido")
    rendered = quarto_root / "rendered" / f"{entry.slug}.md"
    if not rendered.is_file():
        raise FileNotFoundError(rendered)
    destination = content_root / "blog" / f"{entry.slug}.md"
    if destination.exists():
        raise FileExistsError(destination)

    raw = rendered.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(raw)
    body = match.group(2).strip() if match else raw.strip()
    body = re.sub(
        rf"(?<![\w/]){re.escape(entry.slug)}_files/",
        f"/static/generated/quarto/{entry.slug}/",
        body,
    )
    source_assets = quarto_root / "rendered" / f"{entry.slug}_files"
    destination_assets = asset_root / entry.slug
    if source_assets.is_dir():
        if destination_assets.exists():
            shutil.rmtree(destination_assets)
        shutil.copytree(source_assets, destination_assets)

    metadata = {
        key: entry.metadata.get(key)
        for key in (
            "title",
            "summary",
            "published",
            "category",
            "tags",
            "level",
            "type",
            "series",
            "quality_score",
            "generated_with",
            "confidentiality",
        )
    }
    metadata.update(
        renderer="quarto",
        source_qmd=entry.slug,
        render_executed=bool(entry.metadata.get("last_render_executed")),
        published_at=datetime.now(UTC).isoformat(),
    )
    save(destination, metadata, body)
    generate_social_cards(metadata, entry.slug, social_root)
    transition(quarto_root, entry.state, entry.slug, "published")
    return destination
