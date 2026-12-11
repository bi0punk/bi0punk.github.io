#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, path: Path):  # noqa: ANN202
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


frontmatter = _load_module("frontmatter", ROOT / "blog_engine" / "frontmatter.py")
social_card = _load_module("social_card", ROOT / "blog_engine" / "social_card.py")

loads = frontmatter.loads
generate_social_cards = social_card.generate_social_cards

STAGING = ROOT / "content" / "staging" / "blog"
PUBLISHED = ROOT / "content" / "blog"
SOCIAL = ROOT / "app" / "static" / "generated" / "blog"

REQUIRED_POST_FIELDS = ("title", "summary", "published", "category", "tags", "level")


def validate_metadata(metadata: dict) -> list[str]:
    errors = []
    for field in REQUIRED_POST_FIELDS:
        if field not in metadata or metadata[field] in (None, ""):
            errors.append(f"falta el campo obligatorio '{field}'")
    tags = metadata.get("tags")
    if tags is not None and not isinstance(tags, list):
        errors.append("'tags' debe ser una lista (ej: [DevOps, GitLab])")
    return errors


def publish_staged(
    staging_dir: Path, published_dir: Path, social_dir: Path
) -> tuple[list[str], list[str]]:
    slugs: list[str] = []
    errors: list[str] = []
    for source in sorted(staging_dir.glob("*.md")):
        text = source.read_text(encoding="utf-8")
        try:
            metadata, _ = loads(text)
        except ValueError as exc:
            errors.append(f"{source.name}: {exc}")
            continue
        field_errors = validate_metadata(metadata)
        if field_errors:
            errors.append(f"{source.name}: " + "; ".join(field_errors))
            continue
        if not isinstance(metadata["tags"], list):
            metadata["tags"] = [str(metadata["tags"])]
        published_dir.mkdir(parents=True, exist_ok=True)
        destination = published_dir / source.name
        destination.write_text(text, encoding="utf-8")
        generate_social_cards(metadata, source.stem, social_dir)
        slugs.append(source.stem)
    return slugs, errors


def main() -> int:
    sources = sorted(STAGING.glob("*.md"))
    if not sources:
        print("Sin posts en content/staging/blog/. Nada que publicar.")
        return 0

    slugs, errors = publish_staged(STAGING, PUBLISHED, SOCIAL)
    for slug in slugs:
        print(f"Publicado: {slug} -> content/blog/{slug}.md + portadas")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)

    if errors:
        print(f"{len(slugs)} publicados, {len(errors)} con errores")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
