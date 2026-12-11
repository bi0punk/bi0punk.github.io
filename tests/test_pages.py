from urllib.parse import urlsplit
from xml.etree import ElementTree

import pytest

from app.content import get_blog_posts, get_portfolio
from scripts.build_pages import PROJECT_ROOT, build_pages


@pytest.mark.parametrize("base_url", ["https://example.github.io/portafolio", "https://example.org"])
def test_public_export_links_and_artifacts(base_url, tmp_path):
    output = tmp_path / "site"
    build_pages(base_url, output)
    prefix = urlsplit(base_url).path

    index = (output / "index.html").read_text(encoding="utf-8")
    _, projects = get_portfolio(PROJECT_ROOT / "content")
    posts = get_blog_posts(PROJECT_ROOT / "content")
    for project in projects:
        slug = project["slug"]
        project_page = output / "projects" / slug / "index.html"
        assert project_page.is_file()
        assert f'href="{prefix}/projects/{slug}/"' in index
        if project.get("readme"):
            assert 'id="documentacion"' in project_page.read_text(encoding="utf-8")

    assert "Rain Intelligence" in index
    assert "Notas técnicas" in index
    assert "network-canvas" not in index
    assert "terminal-form" not in index
    assert 'id="journal"' not in index
    assert "Abrir bitácora" not in index

    blog = (output / "blog/index.html").read_text(encoding="utf-8")
    assert "data-static-blog" in blog
    assert f"{prefix}/static/js/blog-search.js" in blog
    assert (output / "static/js/blog-search.js").is_file()
    assert (output / "static/favicon.svg").is_file()
    assert (output / ".nojekyll").is_file()
    assert not (output / "blog/admin").exists()
    assert not (output / "content").exists()
    assert f'href="{prefix}/"' in (output / "404.html").read_text(encoding="utf-8")

    rss = ElementTree.parse(output / "blog/feed.xml")
    assert rss.findtext("channel/link") == f"{base_url}/blog/"
    assert len(rss.findall("channel/item")) == len(posts)
    for item in rss.findall("channel/item"):
        assert item.findtext("link").startswith(f"{base_url}/blog/")
        assert item.findtext("pubDate").endswith("GMT")


def test_export_preserves_nonempty_destination(tmp_path):
    (tmp_path / "existing.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError, match="debe ser nuevo o estar vacío"):
        build_pages("https://example.github.io", tmp_path)
    assert (tmp_path / "existing.txt").read_text(encoding="utf-8") == "keep"
