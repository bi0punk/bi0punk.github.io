from pathlib import Path

from blog_engine.frontmatter import dumps
from scripts.publish_staging import publish_staged, validate_metadata

VALID_METADATA = {
    "title": "Nuevo post",
    "summary": "Resumen corto del post publicado.",
    "published": "2026-09-14",
    "category": "DevOps",
    "tags": ["GitLab", "CI-CD"],
    "level": "INTERMEDIO",
    "type": "note",
}

VALID_BODY = "# Nuevo post\n\n## Contexto\n\ntexto de ejemplo.\n"


def _write_staged(staging: Path, name: str, metadata: dict, body: str) -> Path:
    staging.mkdir(parents=True, exist_ok=True)
    target = staging / name
    target.write_text(dumps(metadata, body), encoding="utf-8")
    return target


def test_validate_metadata_ok():
    assert validate_metadata(VALID_METADATA) == []


def test_validate_metadata_missing_fields_and_bad_tags():
    errors = validate_metadata({"title": "X", "tags": "not-a-list"})
    assert "falta el campo obligatorio 'summary'" in errors
    assert "falta el campo obligatorio 'published'" in errors
    assert any("debe ser una lista" in error for error in errors)


def test_publish_staged_moves_and_generates_cards(tmp_path):
    staging = tmp_path / "staging"
    published = tmp_path / "blog"
    social = tmp_path / "social"
    source = _write_staged(staging, "nuevo-post.md", VALID_METADATA, VALID_BODY)

    slugs, errors = publish_staged(staging, published, social)

    assert errors == []
    assert slugs == ["nuevo-post"]
    assert (published / "nuevo-post.md").read_text(encoding="utf-8") == source.read_text(
        encoding="utf-8"
    )
    assert (social / "nuevo-post" / "cover-1200x630.png").exists()
    assert (social / "nuevo-post" / "cover-1080x1080.png").exists()


def test_publish_staged_reports_errors_without_moving(tmp_path):
    staging = tmp_path / "staging"
    published = tmp_path / "blog"
    social = tmp_path / "social"
    _write_staged(staging, "mal-post.md", {"title": "Sim", "tags": "x"}, "sin cuerpo")

    slugs, errors = publish_staged(staging, published, social)

    assert slugs == []
    assert any("mal-post.md" in error for error in errors)
    assert not published.exists() or not list(published.glob("*.md"))
    assert not social.exists() or not list(social.iterdir())


def test_publish_staged_ignores_non_markdown(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir(parents=True)
    (staging / "README.txt").write_text("no me proceses", encoding="utf-8")

    slugs, errors = publish_staged(staging, tmp_path / "blog", tmp_path / "social")

    assert slugs == []
    assert errors == []
