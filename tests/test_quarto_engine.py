from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app import create_app
from blog_engine.frontmatter import load
from quarto_engine.pipeline import QuartoGenerationRequest, generate_quarto_post
from quarto_engine.publisher import publish_rendered
from quarto_engine.runner import render_entry
from quarto_engine.scanner import scan_qmd
from quarto_engine.storage import get_entry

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


def _generate(quarto_root: Path) -> dict:
    source = "# Datos reproducibles\n\n" + ("Contexto técnico verificable. " * 190)
    source += "\n```{python}\nimport pandas as pd\nprint(pd.__version__)\n```"
    return generate_quarto_post(
        QuartoGenerationRequest(
            source=source,
            title="Análisis reproducible con Quarto",
            category="Python",
            tags="Python, Quarto",
            use_llm=False,
        ),
        quarto_root,
        ROOT / "blog_engine" / "templates",
        "http://127.0.0.1:1/v1",
        "test",
    )


def test_scanner_blocks_dangerous_code():
    safe = scan_qmd("```{python}\nimport pandas as pd\n```")
    blocked = scan_qmd("```{python}\nimport subprocess\n```")
    assert safe.requires_approval and not safe.blocked
    assert blocked.blocked


def test_quarto_pipeline_render_and_publish(tmp_path):
    quarto_root = tmp_path / "quarto"
    result = _generate(quarto_root)
    entry = get_entry(quarto_root, result["state"], result["slug"])
    assert entry.path.suffix == ".qmd"
    assert entry.metadata["execute"]["enabled"] is False

    with pytest.raises(ValueError, match="aprobada"):
        render_entry(entry, quarto_root, execute=True, executable=str(_fake_quarto(tmp_path)))

    rendered = render_entry(entry, quarto_root, executable=str(_fake_quarto(tmp_path)))
    assert rendered.ok and rendered.output and rendered.output.exists()

    content = tmp_path / "content"
    social = tmp_path / "social"
    assets = tmp_path / "assets"
    output = publish_rendered(entry, quarto_root, content, assets, social)
    metadata, body = load(output)
    assert metadata["renderer"] == "quarto"
    assert "/static/generated/quarto/analisis-reproducible-con-quarto/plot.png" in body
    assert (assets / result["slug"] / "plot.png").exists()
    assert (social / result["slug"] / "cover-1200x630.png").exists()


def test_quarto_admin_flow(tmp_path):
    content = tmp_path / "content"
    content.mkdir()
    shutil.copy(ROOT / "content" / "profile.json", content / "profile.json")
    shutil.copy(ROOT / "content" / "projects.json", content / "projects.json")
    quarto = content / "quarto"
    fake = _fake_quarto(tmp_path)
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "CONTENT_DIR": content,
            "BLOG_SOCIAL_DIR": tmp_path / "social",
            "QUARTO_ROOT": quarto,
            "QUARTO_ARTIFACT_DIR": tmp_path / "assets",
            "QUARTO_BIN": str(fake),
            "BLOG_ADMIN_PASSWORD": "test-password",
        }
    )
    client = app.test_client()
    client.post("/blog/admin/login", data={"password": "test-password"})
    source = "# Fuente\n\n" + ("Detalle de ingeniería comprobable. " * 190)
    created = client.post(
        "/blog/admin/new",
        data={
            "renderer": "quarto",
            "source": source,
            "type": "tutorial",
            "title": "Tutorial Quarto desde panel",
            "category": "Python",
            "tags": "Python, Quarto",
            "level": "INTERMEDIO",
            "publish_date": "2026-09-02",
        },
    )
    assert created.status_code == 302
    location = created.headers["Location"]
    assert client.get(location).status_code == 200
    state = (
        "review" if (quarto / "review" / "tutorial-quarto-desde-panel.qmd").exists() else "drafts"
    )
    action_url = f"/blog/admin/quarto/entry/{state}/tutorial-quarto-desde-panel/action"
    assert client.post(action_url, data={"action": "render_safe"}).status_code == 302
    assert client.post(action_url, data={"action": "publish"}).status_code == 302
    assert client.get("/blog/tutorial-quarto-desde-panel").status_code == 200


def test_unavailable_quarto_is_reported(tmp_path):
    result = _generate(tmp_path / "quarto")
    entry = get_entry(tmp_path / "quarto", result["state"], result["slug"])
    rendered = render_entry(entry, tmp_path / "quarto", executable="missing-quarto-binary")
    assert not rendered.ok
    assert "No se encontró" in rendered.message
