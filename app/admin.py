from __future__ import annotations

import hmac
import shutil
from datetime import date, datetime
from functools import wraps
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from blog_engine.frontmatter import dumps, loads, save
from blog_engine.pipeline import GenerationRequest, generate_post
from blog_engine.social_card import generate_social_cards
from blog_engine.storage import get_entry, list_entries, transition
from blog_engine.validator import validate_post
from quarto_engine.pipeline import QuartoGenerationRequest, generate_quarto_post
from quarto_engine.storage import list_entries as list_quarto_entries

from . import limiter
from .content import render_post_file

bp = Blueprint("admin", __name__, url_prefix="/blog/admin")
ALLOWED_SOURCE_SUFFIXES = {
    ".md",
    ".qmd",
    ".ipynb",
    ".txt",
    ".log",
    ".py",
    ".sh",
    ".yaml",
    ".yml",
    ".json",
}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("blog_admin"):
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def _password_configured() -> bool:
    return bool(
        current_app.config.get("BLOG_ADMIN_PASSWORD_HASH")
        or current_app.config.get("BLOG_ADMIN_PASSWORD")
    )


def _check_password(password: str) -> bool:
    password_hash = current_app.config.get("BLOG_ADMIN_PASSWORD_HASH", "")
    if password_hash:
        return check_password_hash(password_hash, password)
    plain = current_app.config.get("BLOG_ADMIN_PASSWORD", "")
    if plain and (current_app.debug or current_app.testing):
        return hmac.compare_digest(plain, password)
    return False


def _paths() -> tuple[Path, Path, Path]:
    root = Path(current_app.root_path).parent
    return (
        current_app.config["CONTENT_DIR"],
        root / "blog_engine" / "templates",
        current_app.config["BLOG_SOCIAL_DIR"],
    )


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        if not _password_configured():
            flash("Configura BLOG_ADMIN_PASSWORD_HASH antes de iniciar sesión.", "error")
        elif _check_password(request.form.get("password", "")):
            session.clear()
            session["blog_admin"] = True
            session.permanent = True
            return redirect(url_for("admin.dashboard"))
        else:
            flash("Credencial inválida o contraseña plana deshabilitada en producción.", "error")
    return render_template("admin/login.html", configured=_password_configured())


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


@bp.get("")
@login_required
def dashboard():
    content_dir, _, _ = _paths()
    entries = list_entries(content_dir)
    counts = {
        state: sum(entry.state == state for entry in entries)
        for state in ("drafts", "review", "scheduled", "blog")
    }
    quarto_entries = list_quarto_entries(Path(current_app.config["QUARTO_ROOT"]))
    quarto_counts = {
        state: sum(entry.state == state for entry in quarto_entries)
        for state in ("drafts", "review", "scheduled", "published")
    }
    quarto_available = (
        current_app.config["QUARTO_RUNNER_MODE"] == "docker"
        or shutil.which(current_app.config["QUARTO_BIN"]) is not None
        or Path(current_app.config["QUARTO_BIN"]).is_file()
    )
    return render_template(
        "admin/dashboard.html",
        entries=entries,
        counts=counts,
        quarto_entries=quarto_entries,
        quarto_counts=quarto_counts,
        quarto_available=quarto_available,
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        content_dir, templates, social = _paths()
        source = request.form.get("source", "").strip()
        uploaded = request.files.get("source_file")
        if uploaded and uploaded.filename:
            suffix = Path(uploaded.filename).suffix.lower()
            if suffix not in ALLOWED_SOURCE_SUFFIXES:
                flash("Formato no admitido. Usa Markdown, QMD, notebook, texto o código.", "error")
                return render_template("admin/new.html", values=request.form)
            try:
                uploaded_source = uploaded.read().decode("utf-8")
            except UnicodeDecodeError:
                flash("El archivo debe estar codificado en UTF-8.", "error")
                return render_template("admin/new.html", values=request.form)
            source = f"# Fuente: {uploaded.filename}\n\n{uploaded_source}\n\n{source}".strip()
        if len(source) < 40:
            flash("La fuente debe contener al menos 40 caracteres útiles.", "error")
            return render_template("admin/new.html", values=request.form)
        if request.form.get("renderer", "markdown") == "quarto":
            result = generate_quarto_post(
                QuartoGenerationRequest(
                    source=source,
                    post_type=request.form.get("type", "tutorial"),
                    title=request.form.get("title", ""),
                    category=request.form.get("category", ""),
                    tags=request.form.get("tags", ""),
                    level=request.form.get("level", "INTERMEDIO"),
                    series=request.form.get("series", ""),
                    use_llm=request.form.get("use_llm") == "on",
                    publish_date=request.form.get("publish_date", ""),
                    kernel=request.form.get("kernel", "python3"),
                ),
                Path(current_app.config["QUARTO_ROOT"]),
                templates,
                current_app.config["LM_STUDIO_URL"],
                current_app.config["LM_STUDIO_MODEL"],
                current_app.config["LM_STUDIO_TIMEOUT"],
            )
            score = result["validation"]["score"]
            flash(
                f"Fuente Quarto generada con calidad {score}/100 en {result['state']}.",
                "success" if result["state"] == "review" else "warning",
            )
            return redirect(
                url_for("quarto_admin.entry", state=result["state"], slug=result["slug"])
            )
        result = generate_post(
            GenerationRequest(
                source=source,
                post_type=request.form.get("type", "tutorial"),
                title=request.form.get("title", ""),
                category=request.form.get("category", ""),
                tags=request.form.get("tags", ""),
                level=request.form.get("level", "INTERMEDIO"),
                series=request.form.get("series", ""),
                use_llm=request.form.get("use_llm") == "on",
                publish_date=request.form.get("publish_date", ""),
            ),
            content_dir,
            templates,
            social,
            current_app.config["LM_STUDIO_URL"],
            current_app.config["LM_STUDIO_MODEL"],
            current_app.config["LM_STUDIO_TIMEOUT"],
        )
        score = result["validation"]["score"]
        flash(
            f"Borrador generado con calidad {score}/100 en {result['state']}.",
            "success" if result["state"] == "review" else "warning",
        )
        return redirect(url_for("admin.entry", state=result["state"], slug=result["slug"]))
    return render_template("admin/new.html", values={"publish_date": date.today().isoformat()})


@bp.get("/entry/<state>/<slug>")
@login_required
def entry(state: str, slug: str):
    content_dir, _, _ = _paths()
    try:
        stored = get_entry(content_dir, state, slug)
    except (ValueError, FileNotFoundError):
        abort(404)
    rendered = render_post_file(stored.path)
    report = validate_post(stored.metadata, stored.body)
    return render_template(
        "admin/entry.html",
        entry=stored,
        post=rendered,
        report=report,
        raw=dumps(stored.metadata, stored.body),
    )


@bp.post("/entry/<state>/<slug>/edit")
@login_required
def edit_entry(state: str, slug: str):
    content_dir, _, social = _paths()
    try:
        stored = get_entry(content_dir, state, slug)
        metadata, body = loads(request.form.get("raw", ""))
        report = validate_post(metadata, body)
        metadata["quality_score"] = report.score
        metadata["validation_errors"] = report.errors
        metadata["validation_warnings"] = report.warnings
        metadata["updated_at"] = datetime.now().astimezone().isoformat()
        save(stored.path, metadata, body)
        generate_social_cards(metadata, slug, social)
        flash(f"Entrada guardada. Calidad actual: {report.score}/100.", "success")
    except (ValueError, FileNotFoundError) as exc:
        flash(f"No se pudo guardar: {exc}", "error")
    return redirect(url_for("admin.entry", state=state, slug=slug))


@bp.post("/entry/<state>/<slug>/action")
@login_required
def entry_action(state: str, slug: str):
    content_dir, _, social = _paths()
    action = request.form.get("action", "")
    try:
        stored = get_entry(content_dir, state, slug)
        if action == "review":
            destination = "review"
        elif action == "publish":
            report = validate_post(stored.metadata, stored.body)
            if not report.passed or stored.metadata.get("confidentiality") == "blocked":
                raise ValueError("La entrada no supera validación o está bloqueada por seguridad")
            destination = "blog"
        elif action == "schedule":
            publish_date = request.form.get("publish_date", "")
            date.fromisoformat(publish_date)
            stored.metadata["published"] = publish_date
            save(stored.path, stored.metadata, stored.body)
            destination = "scheduled"
        elif action == "social":
            generate_social_cards(stored.metadata, slug, social)
            flash("Portadas 1200×630 y 1080×1080 regeneradas.", "success")
            return redirect(url_for("admin.entry", state=state, slug=slug))
        else:
            raise ValueError("Acción editorial inválida")
        moved = transition(content_dir, state, slug, destination)
        flash(f"Entrada movida a {destination}.", "success")
        return redirect(url_for("admin.entry", state=moved.state, slug=moved.slug))
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        flash(f"No se pudo completar la acción: {exc}", "error")
        return redirect(url_for("admin.entry", state=state, slug=slug))
