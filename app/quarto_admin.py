from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from blog_engine.frontmatter import dumps, loads, save
from blog_engine.validator import validate_post
from quarto_engine.publisher import publish_rendered
from quarto_engine.runner import render_entry
from quarto_engine.scanner import scan_qmd
from quarto_engine.storage import get_entry, transition

from .admin import login_required
from .content import render_markdown_body

bp = Blueprint("quarto_admin", __name__, url_prefix="/blog/admin/quarto")


def _root() -> Path:
    return Path(current_app.config["QUARTO_ROOT"])


@bp.get("/entry/<state>/<slug>")
@login_required
def entry(state: str, slug: str):
    try:
        stored = get_entry(_root(), state, slug)
    except (ValueError, FileNotFoundError):
        abort(404)
    report = validate_post(stored.metadata, stored.body)
    scan = scan_qmd(stored.body)
    rendered_path = _root() / "rendered" / f"{slug}.md"
    rendered = None
    if rendered_path.is_file():
        rendered = render_markdown_body(rendered_path.read_text(encoding="utf-8"))
    log_path = _root() / "logs" / f"{slug}.log"
    log = log_path.read_text(encoding="utf-8")[-12000:] if log_path.is_file() else ""
    return render_template(
        "admin/quarto_entry.html",
        entry=stored,
        report=report,
        scan=scan,
        raw=dumps(stored.metadata, stored.body),
        rendered=rendered,
        log=log,
    )


@bp.post("/entry/<state>/<slug>/edit")
@login_required
def edit_entry(state: str, slug: str):
    try:
        stored = get_entry(_root(), state, slug)
        metadata, body = loads(request.form.get("raw", ""))
        report = validate_post(metadata, body)
        scan = scan_qmd(body)
        metadata.update(
            quality_score=report.score,
            validation_errors=report.errors,
            validation_warnings=report.warnings,
            quarto_scan=scan.as_dict(),
            execution_approved=False,
            render_status="pending",
            updated_at=datetime.now().astimezone().isoformat(),
        )
        save(stored.path, metadata, body)
        flash("QMD guardado; la aprobación de ejecución fue reiniciada.", "success")
    except (ValueError, FileNotFoundError) as exc:
        flash(f"No se pudo guardar: {exc}", "error")
    return redirect(url_for("quarto_admin.entry", state=state, slug=slug))


@bp.post("/entry/<state>/<slug>/action")
@login_required
def entry_action(state: str, slug: str):
    action = request.form.get("action", "")
    try:
        stored = get_entry(_root(), state, slug)
        scan = scan_qmd(stored.body)
        if action == "review":
            if scan.blocked:
                raise ValueError("El escáner Quarto bloquea esta fuente")
            moved = transition(_root(), state, slug, "review")
            flash("Fuente enviada a revisión.", "success")
            return redirect(url_for("quarto_admin.entry", state=moved.state, slug=moved.slug))
        if action in {"approve_execution", "revoke_execution"}:
            if action == "approve_execution" and scan.blocked:
                raise ValueError("No se puede aprobar código con hallazgos críticos")
            stored.metadata["execution_approved"] = action == "approve_execution"
            save(stored.path, stored.metadata, stored.body)
            flash("Permiso de ejecución actualizado.", "success")
        elif action in {"render_safe", "render_execute"}:
            result = render_entry(
                stored,
                _root(),
                execute=action == "render_execute",
                executable=current_app.config["QUARTO_BIN"],
                mode=current_app.config["QUARTO_RUNNER_MODE"],
                docker_image=current_app.config["QUARTO_DOCKER_IMAGE"],
                timeout=current_app.config["QUARTO_TIMEOUT"],
                memory_mb=current_app.config["QUARTO_MEMORY_MB"],
            )
            flash(result.message, "success" if result.ok else "error")
        elif action == "schedule":
            publish_date = request.form.get("publish_date", "")
            date.fromisoformat(publish_date)
            stored.metadata["published"] = publish_date
            save(stored.path, stored.metadata, stored.body)
            moved = transition(_root(), state, slug, "scheduled")
            flash("Publicación Quarto programada.", "success")
            return redirect(url_for("quarto_admin.entry", state=moved.state, slug=moved.slug))
        elif action == "publish":
            publish_rendered(
                stored,
                _root(),
                Path(current_app.config["CONTENT_DIR"]),
                Path(current_app.config["QUARTO_ARTIFACT_DIR"]),
                Path(current_app.config["BLOG_SOCIAL_DIR"]),
            )
            flash("Artículo Quarto publicado en el blog.", "success")
            return redirect(url_for("admin.dashboard"))
        elif action not in {"approve_execution", "revoke_execution"}:
            raise ValueError("Acción Quarto inválida")
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        flash(f"No se pudo completar la acción: {exc}", "error")
    return redirect(url_for("quarto_admin.entry", state=state, slug=slug))
