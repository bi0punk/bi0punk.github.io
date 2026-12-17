from __future__ import annotations

from datetime import UTC, datetime, time
from email.utils import format_datetime
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    url_for,
)
from markupsafe import escape

from .content import get_blog_posts, get_portfolio, render_markdown_body

bp = Blueprint("main", __name__)


def blog_posts():
    posts = get_blog_posts(current_app.config["CONTENT_DIR"])
    for post in posts:
        cover = f"generated/blog/{post['slug']}/cover-1200x630.png"
        if (Path(current_app.static_folder) / cover).is_file():
            post["cover"] = cover
    return posts


def portfolio_data():
    return get_portfolio(current_app.config["CONTENT_DIR"])


def project_readme(project: dict) -> dict | None:
    """Render the README embedded in a project page, if configured."""
    readme = project.get("readme")
    if not readme:
        return None
    path = Path(current_app.config["CONTENT_DIR"]) / readme
    if not path.is_file():
        return None
    return render_markdown_body(path.read_text(encoding="utf-8"))


@bp.get("/")
def index():
    profile, projects = portfolio_data()
    posts = blog_posts()[:3]
    return render_template(
        "index.html",
        profile=profile,
        projects=sorted(projects, key=lambda p: not p.get("featured", False)),
        posts=posts,
    )


@bp.get("/projects/<slug>")
def project_detail(slug: str):
    profile, projects = portfolio_data()
    project = next((item for item in projects if item["slug"] == slug), None)
    if project is None:
        abort(404)
    posts = get_blog_posts(current_app.config["CONTENT_DIR"])
    related_posts = [post for post in posts if post.get("project") == slug]
    return render_template(
        "project_detail.html",
        profile=profile,
        project=project,
        projects=projects,
        related_posts=related_posts,
        readme=project_readme(project),
    )


@bp.get("/blog")
def blog_index():
    profile, projects = portfolio_data()
    posts = blog_posts()
    query = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "").strip()
    if query:
        posts = [
            post
            for post in posts
            if query
            in " ".join([post["title"], post["summary"], post["category"], *post["tags"]]).lower()
        ]
    if category:
        posts = [post for post in posts if post["category"] == category]
    all_posts = get_blog_posts(current_app.config["CONTENT_DIR"])
    categories = sorted({post["category"] for post in all_posts})
    return render_template(
        "blog/index.html",
        profile=profile,
        projects=projects,
        posts=posts,
        categories=categories,
        query=request.args.get("q", "").strip(),
        selected_category=category,
    )


@bp.get("/blog/<slug>")
def blog_detail(slug: str):
    profile, projects = portfolio_data()
    posts = get_blog_posts(current_app.config["CONTENT_DIR"])
    post = next((item for item in posts if item["slug"] == slug), None)
    if post is None:
        abort(404)
    related = [
        item
        for item in posts
        if item["slug"] != slug
        and (item["category"] == post["category"] or set(item["tags"]) & set(post["tags"]))
    ][:3]
    project = next(
        (item for item in projects if item["slug"] == post.get("project")),
        None,
    )
    cover = f"generated/blog/{slug}/cover-1200x630.png"
    return render_template(
        "blog/detail.html",
        profile=profile,
        projects=projects,
        post=post,
        related=related,
        project=project,
        cover=cover if (Path(current_app.static_folder) / cover).is_file() else None,
    )


@bp.get("/api/blog")
def blog_api():
    posts = get_blog_posts(current_app.config["CONTENT_DIR"])
    return jsonify(
        [
            {
                "slug": post["slug"],
                "title": post["title"],
                "summary": post["summary"],
                "published": str(post["published"]),
                "category": post["category"],
                "tags": post["tags"],
                "reading_time": post["reading_time"],
                "url": url_for("main.blog_detail", slug=post["slug"]),
            }
            for post in posts
        ]
    )


@bp.get("/blog/feed.xml")
def blog_feed():
    profile, _ = portfolio_data()
    posts = get_blog_posts(current_app.config["CONTENT_DIR"])

    def rss_date(value) -> str:
        try:
            utc = datetime.combine(value, time.min, tzinfo=UTC)
        except TypeError:
            return ""
        return f"<pubDate>{format_datetime(utc, usegmt=True)}</pubDate>"

    items = "".join(
        f"<item><title>{escape(post['title'])}</title>"
        f"<link>{escape(url_for('main.blog_detail', slug=post['slug'], _external=True))}</link>"
        f"<guid>{escape(url_for('main.blog_detail', slug=post['slug'], _external=True))}</guid>"
        f"<description>{escape(post['summary'])}</description>"
        f"{rss_date(post['published'])}</item>"
        for post in posts
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        f"<title>Bitácora técnica de {escape(profile['name'])}</title>"
        f"<link>{escape(url_for('main.blog_index', _external=True))}</link>"
        "<description>Python, DevOps, datos e inteligencia artificial aplicada.</description>"
        f"{items}</channel></rss>"
    )
    return Response(xml, mimetype="application/rss+xml")


@bp.get("/api/projects")
def projects_api():
    _, projects = portfolio_data()
    return jsonify(
        [
            {
                "slug": project["slug"],
                "name": project["name"],
                "category": project["category"],
                "summary": project["summary"],
                "stack": project["stack"],
                "url": f"/projects/{project['slug']}",
            }
            for project in projects
        ]
    )


@bp.get("/health")
def health():
    return jsonify(status="ok", service="portfolio", version="4.0.0")


@bp.app_errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404
