from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from blog_engine.frontmatter import save
from blog_engine.llm import LMStudioError, deterministic_draft, generate_with_lm_studio
from blog_engine.renderer import render_body
from blog_engine.sanitizer import sanitize
from blog_engine.utils import normalize_tags, slugify
from blog_engine.validator import validate_post

from .scanner import scan_qmd
from .storage import ensure_directories, unique_path


@dataclass
class QuartoGenerationRequest:
    source: str
    post_type: str = "tutorial"
    title: str = ""
    category: str = ""
    tags: str | list[str] = ""
    level: str = "INTERMEDIO"
    series: str = ""
    use_llm: bool = True
    publish_date: str = ""
    kernel: str = "python3"


def generate_quarto_post(
    request: QuartoGenerationRequest,
    quarto_root: Path,
    template_dir: Path,
    lm_url: str,
    lm_model: str,
    lm_timeout: int = 120,
) -> dict:
    ensure_directories(quarto_root)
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
    data["tags"] = normalize_tags(request.tags or data.get("tags", []))
    data["level"] = request.level or data.get("level", "INTERMEDIO")
    data["series"] = request.series.strip()
    body = render_body(request.post_type, data, template_dir)
    scan = scan_qmd(body)
    now = datetime.now(UTC)
    metadata = {
        "title": data["title"],
        "summary": data["summary"],
        "published": request.publish_date or date.today().isoformat(),
        "category": data.get("category", "Ingeniería"),
        "tags": data["tags"],
        "level": data["level"],
        "type": request.post_type,
        "series": data.get("series", ""),
        "renderer": "quarto",
        "format": {"gfm": {"preview-mode": "raw"}},
        "jupyter": request.kernel,
        "execute": {"enabled": False, "echo": True, "warning": False, "freeze": "auto"},
        "execution_approved": False,
        "render_status": "pending",
        "status": "generated",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "generated_with": generated_with,
        "confidentiality": "blocked" if sanitized.blocked else "sanitized",
        "quarto_scan": scan.as_dict(),
    }
    report = validate_post(metadata, body, sanitized.findings)
    metadata["quality_score"] = report.score
    metadata["validation_errors"] = report.errors
    metadata["validation_warnings"] = report.warnings
    if generator_warning:
        metadata["generator_warning"] = generator_warning
    state = "review" if report.passed and not sanitized.blocked else "drafts"
    if scan.blocked:
        state = "drafts"
    metadata["status"] = state
    slug = slugify(metadata["title"])
    path = unique_path(quarto_root, state, slug)
    save(path, metadata, body)
    return {
        "path": path,
        "slug": path.stem,
        "state": state,
        "metadata": metadata,
        "validation": report.as_dict(),
        "security_findings": sanitized.findings,
        "quarto_scan": scan.as_dict(),
    }
