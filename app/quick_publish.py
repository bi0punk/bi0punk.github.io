from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from blog_engine.frontmatter import loads as parse_frontmatter
from blog_engine.utils import normalize_tags, slugify
from blog_engine.validator import validate_post
from quarto_engine.publisher import publish_rendered
from quarto_engine.runner import render_entry
from quarto_engine.scanner import scan_qmd
from quarto_engine.storage import get_entry

from . import gitlab
from .admin import login_required

bp = Blueprint("quick_publish", __name__, url_prefix="/blog/admin/quick")


def _metadata_from_form(values: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    metadata = {
        "title": (values.get("title") or "").strip(),
        "summary": (values.get("summary") or "").strip(),
        "published": values.get("publish_date") or date.today().isoformat(),
        "category": (values.get("category") or "Ingeniería").strip(),
        "tags": normalize_tags(values.get("tags") or []),
        "level": values.get("level") or "INTERMEDIO",
        "type": values.get("type") or "tutorial",
        "series": (values.get("series") or "").strip(),
        "renderer": "quarto",
        "format": {"gfm": {"preview-mode": "raw"}},
        "jupyter": values.get("kernel") or "python3",
        "execute": {"enabled": False, "echo": True, "warning": False, "freeze": "auto"},
        "execution_approved": values.get("render_mode") == "execute",
        "render_status": "pending",
        "status": "review",
        "created_at": now,
        "updated_at": now,
        "generated_with": "quick-publish",
        "confidentiality": "sanitized",
    }
    return metadata


def _commit_to_gitlab(changes: list[tuple[str, bytes]], message: str) -> None:
    config = current_app.config
    token = config.get("GITLAB_PUSH_TOKEN", "")
    if not token:
        flash(
            "GITLAB_PUSH_TOKEN no configurado: la publicación está en el servidor "
            "pero no quedó commiteada en GitLab.",
            "warning",
        )
        return
    if not config["GITLAB_API_URL"] or not config["GITLAB_PROJECT_ID"]:
        flash(
            "Configura GITLAB_API_URL y GITLAB_PROJECT_ID para sincronizar con GitLab.",
            "warning",
        )
        return
    actions = gitlab.build_actions(
        changes,
        lambda path: gitlab.file_exists(
            config["GITLAB_API_URL"],
            token,
            str(config["GITLAB_PROJECT_ID"]),
            config["GITLAB_BRANCH"],
            path,
        ),
    )
    gitlab.create_commit(
        config["GITLAB_API_URL"],
        token,
        str(config["GITLAB_PROJECT_ID"]),
        config["GITLAB_BRANCH"],
        message,
        actions,
    )
    flash("Cambios commiteados en GitLab.", "success")


@bp.route("", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "GET":
        return render_template(
            "admin/quick_publish.html", values={"publish_date": date.today().isoformat()}
        )

    values = request.form.to_dict()
    source = (values.get("source") or "").strip()
    uploaded = request.files.get("source_file")
    if uploaded and uploaded.filename:
        source = uploaded.read().decode("utf-8", "replace").strip()
    if len(source) < 40:
        flash("El contenido debe tener al menos 40 caracteres útiles.", "error")
        return render_template("admin/quick_publish.html", values=values)

    metadata = _metadata_from_form(values)
    body = ""
    if source.lstrip().startswith("---"):
        try:
            parsed, body = parse_frontmatter(source)
        except ValueError as exc:
            flash(f"Frontmatter inválido: {exc}", "error")
            return render_template("admin/quick_publish.html", values=values)
        for key in ("title", "summary", "category", "tags", "level", "type", "series"):
            if not metadata.get(key) and parsed.get(key):
                metadata[key] = parsed[key]
    else:
        body = source

    if not metadata["summary"]:
        flash("Falta un summary (resumen) para el post.", "error")
        return render_template("admin/quick_publish.html", values=values)
    if not isinstance(metadata["tags"], list) or not metadata["tags"]:
        flash("Indica al menos una etiqueta.", "error")
        return render_template("admin/quick_publish.html", values=values)

    scan = scan_qmd(body)
    if scan.findings:
        details = ", ".join(f"{item['kind']}:{item['severity']}" for item in scan.findings)
        flash(f"El escáner Quarto detectó {details}. Revisa el contenido.", "error")
        return render_template("admin/quick_publish.html", values=values)

    report = validate_post(metadata, body)
    metadata["quality_score"] = report.score
    metadata["validation_errors"] = report.errors[:5]
    metadata["validation_warnings"] = report.warnings[:5]

    slug = slugify(metadata["title"])
    content_blog = Path(current_app.config["CONTENT_DIR"]) / "blog" / f"{slug}.md"
    if content_blog.exists():
        flash(f"Ya existe un post con el slug '{slug}' en content/blog.", "error")
        return render_template("admin/quick_publish.html", values=values)

    quarto_root = Path(current_app.config["QUARTO_ROOT"])
    from blog_engine.frontmatter import save as save_frontmatter

    entry_path = quarto_root / "review" / f"{slug}.qmd"
    save_frontmatter(entry_path, metadata, body)
    entry = get_entry(quarto_root, "review", slug)

    execute = values.get("render_mode") == "execute"
    if execute and not entry.metadata.get("execution_approved", False):
        flash("La ejecución de código no está aprobada.", "error")
        return render_template("admin/quick_publish.html", values=values)

    result = render_entry(
        entry,
        quarto_root,
        execute=execute,
        executable=current_app.config["QUARTO_BIN"],
        mode=current_app.config["QUARTO_RUNNER_MODE"],
        docker_image=current_app.config["QUARTO_DOCKER_IMAGE"],
        timeout=current_app.config["QUARTO_TIMEOUT"],
        memory_mb=current_app.config["QUARTO_MEMORY_MB"],
    )
    if not result.ok:
        flash(f"No se pudo renderizar: {result.message}", "error")
        return render_template("admin/quick_publish.html", values=values)

    publish_rendered(
        entry,
        quarto_root,
        Path(current_app.config["CONTENT_DIR"]),
        Path(current_app.config["QUARTO_ARTIFACT_DIR"]),
        Path(current_app.config["BLOG_SOCIAL_DIR"]),
    )

    changes: list[tuple[str, bytes]] = []
    known = [
        (f"content/blog/{slug}.md", content_blog),
        (f"content/quarto/published/{slug}.qmd", quarto_root / "published" / f"{slug}.qmd"),
        (
            f"app/static/generated/blog/{slug}/cover-1200x630.png",
            Path(current_app.config["BLOG_SOCIAL_DIR"]) / slug / "cover-1200x630.png",
        ),
        (
            f"app/static/generated/blog/{slug}/cover-1080x1080.png",
            Path(current_app.config["BLOG_SOCIAL_DIR"]) / slug / "cover-1080x1080.png",
        ),
    ]
    artifact_root = Path(current_app.config["QUARTO_ARTIFACT_DIR"])
    if artifact_root.is_dir():
        for asset in sorted(artifact_root.rglob("*")):
            if asset.is_file() and asset.parent.name == slug:
                name = asset.name
                known.append((f"app/static/generated/quarto/{slug}/{name}", asset))
    for git_path, local_path in known:
        if local_path.exists():
            changes.append((git_path, local_path.read_bytes()))

    try:
        _commit_to_gitlab(changes, f"publish blog (quick): {metadata['title']}")
    except gitlab.GitLabPushError as exc:
        flash(f"Post publicado en el servidor pero el commit falló: {exc}", "warning")

    flash("Post Quarto publicado con éxito.", "success")
    return redirect(url_for("main.blog_detail", slug=slug))
