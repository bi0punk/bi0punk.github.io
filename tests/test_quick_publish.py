import shutil
from pathlib import Path

from app import create_app
from blog_engine.frontmatter import dumps, load

ROOT = Path(__file__).parents[1]


def _fake_quarto(path: Path) -> Path:
    executable = path / "fake-quarto"
    executable.write_text(
        """#!/usr/bin/env python3
import pathlib, sys
args = sys.argv[1:]
output = args[args.index('--output') + 1]
pathlib.Path(output).write_text(
    '## Resultado reproducible\\n\\n![plot](' + pathlib.Path(output).stem +
    '_files/plot.png)\\n\\n' + ('evidencia ' * 220), encoding='utf-8')
assets = pathlib.Path(pathlib.Path(output).stem + '_files')
assets.mkdir()
(assets / 'plot.png').write_bytes(b'fake-png')
""",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    return executable


def _app(tmp_path: Path, push_token: str = ""):
    content = tmp_path / "content"
    content.mkdir()
    shutil.copy(ROOT / "content" / "profile.json", content / "profile.json")
    shutil.copy(ROOT / "content" / "projects.json", content / "projects.json")
    quarto_root = content / "quarto"
    social = tmp_path / "social"
    assets = tmp_path / "assets"
    fake = _fake_quarto(tmp_path)
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "CONTENT_DIR": content,
            "BLOG_SOCIAL_DIR": social,
            "QUARTO_ROOT": quarto_root,
            "QUARTO_ARTIFACT_DIR": assets,
            "QUARTO_BIN": str(fake),
            "QUARTO_RUNNER_MODE": "local",
            "BLOG_ADMIN_PASSWORD": "test-password",
            "GITLAB_API_URL": "http://gitlab.test/api/v4",
            "GITLAB_PROJECT_ID": "8",
            "GITLAB_BRANCH": "main",
            "GITLAB_PUSH_TOKEN": push_token,
        }
    )
    client = app.test_client()
    client.post("/blog/admin/login", data={"password": "test-password"})
    return app, client, content, quarto_root, social, assets


def test_quick_publish_form_and_flow(tmp_path):
    app, client, content, quarto_root, social, assets = _app(tmp_path)
    assert client.get("/blog/admin/quick").status_code == 200

    metadata = {
        "title": "Carga rápida con Quarto",
        "summary": "Post publicado desde la mini-app con render Quarto.",
        "published": "2026-09-14",
        "category": "Python",
        "tags": ["Python", "Quarto"],
        "level": "INTERMEDIO",
        "type": "note",
    }
    source = dumps(metadata, "# Carga rápida\n\n" + ("Proceso verificable. " * 60))
    response = client.post(
        "/blog/admin/quick",
        data={"source": source, "render_mode": "safe"},
    )

    assert response.status_code == 302
    assert client.get(response.headers["Location"]).status_code == 200
    published = content / "blog" / "carga-rapida-con-quarto.md"
    assert published.exists()
    parsed_metadata, _ = load(published)
    assert parsed_metadata["renderer"] == "quarto"
    assert (social / "carga-rapida-con-quarto" / "cover-1200x630.png").exists()
    assert (assets / "carga-rapida-con-quarto" / "plot.png").exists()
    assert (quarto_root / "published" / "carga-rapida-con-quarto.qmd").exists()


def test_quick_publish_with_token_commits(tmp_path, monkeypatch):
    app, client, *_ = _app(tmp_path, push_token="glpat-test-token")
    calls = {}
    import app.quick_publish as quick_module

    def fake_create_commit(base_url, token, project, branch, message, actions):
        calls["commit"] = {
            "base_url": base_url,
            "token": token,
            "project": project,
            "branch": branch,
            "message": message,
            "action_paths": [action["file_path"] for action in actions],
        }

    monkeypatch.setattr(quick_module.gitlab, "create_commit", fake_create_commit)
    monkeypatch.setattr(quick_module.gitlab, "file_exists", lambda *a, **k: False)

    source = dumps(
        {
            "title": "Post commiteado",
            "summary": "Post con commit automático en GitLab.",
            "published": "2026-09-14",
            "category": "DevOps",
            "tags": ["GitLab"],
            "level": "INICIAL",
            "type": "note",
        },
        "# Post\n\n" + ("Detalle técnico. " * 60),
    )
    response = client.post("/blog/admin/quick", data={"source": source, "render_mode": "safe"})

    assert response.status_code == 302
    assert calls["commit"]["branch"] == "main"
    assert calls["commit"]["message"].startswith("publish blog (quick)")
    assert "content/blog/post-commiteado.md" in calls["commit"]["action_paths"]
    assert any("cover-1200x630.png" in path for path in calls["commit"]["action_paths"])


def test_quick_publish_rejects_errors(tmp_path):
    app, client, content, *_ = _app(tmp_path)
    response = client.post("/blog/admin/quick", data={"source": "corto", "render_mode": "safe"})
    assert response.status_code == 200
    assert content / "blog" == (content / "blog")

    too_short = client.post("/blog/admin/quick", data={"source": "abc", "render_mode": "safe"})
    assert too_short.status_code == 200
    assert b"40 caracteres" in too_short.data


def test_quick_publish_uses_publish_rendered(tmp_path):
    app, client, content, quarto_root, social, assets = _app(tmp_path)
    source = dumps(
        {
            "title": "Verifica publisher",
            "summary": "Comprueba que el flujo usa publish_rendered.",
            "published": "2026-09-14",
            "category": "Quarto",
            "tags": ["Quarto"],
            "level": "INICIAL",
            "type": "tutorial",
        },
        "# Verifica\n\n" + ("Render seguro. " * 60),
    )
    client.post("/blog/admin/quick", data={"source": source, "render_mode": "safe"})
    assert (content / "blog" / "verifica-publisher.md").exists()
    assert (quarto_root / "published" / "verifica-publisher.qmd").exists()
