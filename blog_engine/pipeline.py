from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .frontmatter import save
from .llm import LMStudioError, deterministic_draft, generate_with_lm_studio
from .renderer import render_body
from .sanitizer import sanitize
from .social_card import generate_social_cards
from .storage import ensure_directories, unique_path
from .utils import normalize_tags, slugify
from .validator import validate_post


@dataclass
class GenerationRequest:
    source: str
    post_type: str = "tutorial"
    title: str = ""
    category: str = ""
    tags: str | list[str] = ""
    level: str = "INTERMEDIO"
    series: str = ""
    use_llm: bool = True
    publish_date: str = ""


def generate_post(
    request: GenerationRequest,
    content_dir: Path,
    template_dir: Path,
    social_root: Path,
    lm_url: str,
    lm_model: str,
    lm_timeout: int = 120,
) -> dict:
    ensure_directories(content_dir)
    sanitized = sanitize(request.source)
    generator_warning = ""
    if request.use_llm:
        try:
            data = generate_with_lm_studio(
                sanitized.text, request.post_type, lm_url, lm_model, lm_timeout
            )
            generated_with = f"lm-studio:{lm_model}"
        except LMStudioError as exc:
            data = deterministic_draft(sanitized.text, request.post_type, request.title)
            generated_with = "deterministic-fallback"
            generator_warning = str(exc)
    else:
        data = deterministic_draft(sanitized.text, request.post_type, request.title)
        generated_with = "deterministic"

    if request.title.strip():
        data["title"] = request.title.strip()
    if request.category.strip():
        data["category"] = request.category.strip()
    if request.tags:
        data["tags"] = normalize_tags(request.tags)
    else:
        data["tags"] = normalize_tags(data.get("tags", []))
    data["level"] = request.level or data.get("level", "INTERMEDIO")
    data["series"] = request.series.strip()

    body = render_body(request.post_type, data, template_dir)
    now = datetime.now(UTC)
    published = request.publish_date or date.today().isoformat()
    metadata = {
        "title": data["title"],
        "summary": data["summary"],
        "published": published,
        "category": data.get("category", "Ingeniería"),
        "tags": data["tags"],
        "level": data["level"],
        "type": request.post_type,
        "series": data.get("series", ""),
        "status": "generated",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "generated_with": generated_with,
        "confidentiality": "blocked" if sanitized.blocked else "sanitized",
    }
    report = validate_post(metadata, body, sanitized.findings)
    metadata["quality_score"] = report.score
    metadata["validation_errors"] = report.errors
    metadata["validation_warnings"] = report.warnings
    if generator_warning:
        metadata["generator_warning"] = generator_warning

    state = "review" if report.passed and not sanitized.blocked else "drafts"
    metadata["status"] = state
    slug = slugify(metadata["title"])
    path = unique_path(content_dir, state, slug)
    save(path, metadata, body)
    covers = generate_social_cards(metadata, path.stem, social_root)
    return {
        "path": path,
        "slug": path.stem,
        "state": state,
        "metadata": metadata,
        "validation": report.as_dict(),
        "security_findings": sanitized.findings,
        "covers": covers,
    }
