from pathlib import Path

from app import create_app
from scripts.build_pages import build_pages


def test_showcase_and_theme():
    client = create_app({"TESTING": True}).test_client()
    html = client.get("/").get_data(as_text=True)
    assert "showcase-featured" in html
    assert "visual-green" in html
    assert "171.340" in html
    assert 'id="theme-toggle"' in html
    assert 'id="project-count"' in html
    assert "cover-1200x630.png" in html
    case = client.get("/projects/dockscope").get_data(as_text=True)
    assert "case-metrics" in case
    assert "Fuente: pytest-cov" in case
    assert 'id="documentacion"' in case
    assert client.get("/health").json["version"] == "4.0.0"


def test_redesign_export_with_prefix(tmp_path: Path):
    output = tmp_path / "site"
    build_pages("https://example.github.io/portfolio", output)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "/portfolio/static/css/portfolio.css" in html
    assert "/portfolio/static/js/theme-init.js" in html
    assert (output / "static/css/portfolio.css").is_file()
    assert (output / "static/js/theme-init.js").is_file()
    assert "cover-1200x630.png" in html
    assert len(list((output / "static/generated/blog").rglob("*.png"))) == 12
    assert not (output / "blog/admin").exists()
