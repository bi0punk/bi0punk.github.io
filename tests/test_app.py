import shutil
from pathlib import Path

from app import create_app
from blog_engine.frontmatter import load
from blog_engine.sanitizer import sanitize
from blog_engine.validator import validate_post


def test_homepage_renders():
    client = create_app({"TESTING": True}).test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert b"Chile Sismos Analytics" in response.data
    assert b"Rain Intelligence" in response.data
    assert b'id="home"' in response.data
    assert b"Ver casos de estudio" in response.data
    assert b'data-filter="IA"' in response.data
    html = response.get_data(as_text=True)
    assert "network-canvas" not in html
    assert "terminal-form" not in html
    assert 'id="journal"' not in html
    assert "Abrir bitácora" not in html
    assert "Qué resuelvo" in html
    assert "Pipelines de datos" in html
    assert "Despliegues automatizados" in html
    assert "causa raíz" in html


def test_project_detail():
    client = create_app({"TESTING": True}).test_client()
    response = client.get("/projects/chile-sismos")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "171.340" in html
    assert "chile-sismos-analytics" in html


def test_project_documentation_is_embedded():
    client = create_app({"TESTING": True}).test_client()
    cases = {
        "rain-intelligence": "Horizontes y modelos",
        "chile-sismos": "Principio operativo",
        "dockscope": "Modelo de seguridad",
    }
    for slug, marker in cases.items():
        response = client.get(f"/projects/{slug}")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert 'id="documentacion"' in html
        assert marker in html
        assert "README del proyecto" in html


def test_health_and_missing_page():
    client = create_app({"TESTING": True}).test_client()
    assert client.get("/health").json["status"] == "ok"
    assert client.get("/projects/no-existe").status_code == 404


def test_blog_index_detail_api_and_feed():
    client = create_app({"TESTING": True}).test_client()
    index = client.get("/blog")
    assert index.status_code == 200
    assert "RAG híbrido".encode() in index.data

    detail = client.get("/blog/rag-hibrido-normativa-chile")
    assert detail.status_code == 200
    assert b"Reciprocal Rank Fusion" in detail.data
    assert "En esta nota" in detail.get_data(as_text=True)

    rain = client.get("/blog/rain-intelligence-nowcast")
    assert rain.status_code == 200
    assert b"ROC AUC" in rain.data

    posts = client.get("/api/blog").json
    assert len(posts) == 6
    assert posts[0]["reading_time"] >= 1

    feed = client.get("/blog/feed.xml")
    assert feed.status_code == 200
    assert feed.mimetype == "application/rss+xml"


def test_blog_filters_and_missing_post():
    client = create_app({"TESTING": True}).test_client()
    response = client.get("/blog?q=ansible")
    assert b"Estandarizar despliegues IIS" in response.data
    assert b"LLM local en Linux" not in response.data
    assert client.get("/blog/no-existe").status_code == 404


def test_sanitizer_blocks_secrets_and_anonymizes_internal_data():
    source = "password=SuperSecret123 servidor 10.20.30.40 admin@example.cl"
    result = sanitize(source)
    assert result.blocked is True
    assert "SuperSecret123" not in result.text
    assert "10.20.30.40" not in result.text
    assert "admin@example.cl" not in result.text


def test_validator_rejects_invalid_python():
    metadata = {
        "title": "Prueba",
        "summary": "Resumen suficientemente largo para validar el contenido técnico.",
        "published": "2026-09-02",
        "category": "Python",
        "tags": ["Python"],
        "level": "INTERMEDIO",
        "type": "tutorial",
    }
    body = "## Uno\ntexto\n## Dos\ntexto\n## Tres\n" + "palabra " * 200 + "\n```python\nif:\n```"
    report = validate_post(metadata, body)
    assert report.passed is False
    assert any("python" in error.lower() for error in report.errors)


def test_admin_generation_and_publication(tmp_path):
    content_dir = tmp_path / "content"
    social_dir = tmp_path / "social"
    content_dir.mkdir()
    source_content = Path(__file__).parents[1] / "content"
    shutil.copy(source_content / "profile.json", content_dir / "profile.json")
    shutil.copy(source_content / "projects.json", content_dir / "projects.json")
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "CONTENT_DIR": content_dir,
            "BLOG_SOCIAL_DIR": social_dir,
            "BLOG_ADMIN_PASSWORD": "test-password",
        }
    )
    client = app.test_client()
    login = client.post("/blog/admin/login", data={"password": "test-password"})
    assert login.status_code == 302
    assert client.get("/blog/admin").status_code == 200

    source = "# Automatizar una tarea\n\n" + ("Contexto técnico verificable. " * 190)
    source += "\n\n```python\nprint('validado')\n```"
    generated = client.post(
        "/blog/admin/new",
        data={
            "source": source,
            "type": "tutorial",
            "title": "Automatizar tarea de prueba",
            "category": "Python",
            "tags": "Python, Linux",
            "level": "INTERMEDIO",
            "series": "Pruebas",
            "publish_date": "2026-09-02",
        },
    )
    assert generated.status_code == 302
    assert client.get(generated.headers["Location"]).status_code == 200
    review_path = content_dir / "review" / "automatizar-tarea-de-prueba.md"
    assert review_path.exists()
    metadata, _ = load(review_path)
    assert metadata["quality_score"] >= 75
    assert (social_dir / "automatizar-tarea-de-prueba" / "cover-1200x630.png").exists()

    published = client.post(
        "/blog/admin/entry/review/automatizar-tarea-de-prueba/action",
        data={"action": "publish"},
    )
    assert published.status_code == 302
    assert (content_dir / "blog" / "automatizar-tarea-de-prueba.md").exists()
    assert client.get("/blog/automatizar-tarea-de-prueba").status_code == 200
