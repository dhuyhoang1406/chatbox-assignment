import json
import re
from pathlib import Path

import httpx
import pytest

from src.orbit.cleaner import render
from src.orbit.config import ARTICLES_URL as START
from src.orbit.scraper import fetch


def test_cleaner():
    html = """<nav>Menu</nav><div class="ads">Promo</div>
    <a href="#setup">Go</a><a name="setup"></a><h2>Setup</h2>
    <a href="../guide">Read</a><pre><code>print(42)</code></pre>"""
    doc = render({"title": "Help", "html_url": "https://example.org", "body": html})
    assert "Menu" not in doc and "Promo" not in doc
    assert "## Setup" in doc and "[Read](../guide)" in doc
    assert "[Go](#setup)" in doc and '<a id="setup"></a>' in doc
    assert "```\nprint(42)\n```" in doc


def test_pagination():
    def handler(request):
        first = str(request.url) == START
        return httpx.Response(
            200,
            json={
                "articles": [{"id": 1 if first else 2}],
                "next_page": START + "&page=2" if first else None,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert set(fetch(client, {2})) == {2}
        with pytest.raises(ValueError, match="Missing"):
            fetch(client, {3})


def test_export():
    root = Path(__file__).resolve().parents[1] / "data"
    index = json.loads((root / "index.json").read_text())
    ids = {row["id"] for row in index}
    assert len(index) == len(ids) >= 30
    assert 360051014713 in ids
    bodies = set()
    for row in index:
        doc = (root / "articles" / f"{row['id']}.md").read_text()
        assert doc.startswith(
            f"# {row['title'].strip()}\n\nArticle URL: {row['html_url']}\n"
        )
        body = doc.split("\n", 4)[4].strip()
        assert body and body not in bodies
        bodies.add(body)
        assert doc.count("```") % 2 == 0
        assert set(re.findall(r"\]\(#([^)]+)", doc)) <= set(
            re.findall(r'<a id="([^"]+)', doc)
        )


def test_discovery_continues_after_all_selected_articles():
    def handler(request):
        if str(request.url) == START:
            return httpx.Response(
                200, json={"articles": [{"id": 1}], "next_page": START + "&page=2"}
            )
        return httpx.Response(
            200,
            json={
                "articles": [
                    {"id": 2, "section_id": 42},
                    {"id": 3, "section_id": 42, "draft": True},
                    {"id": 4, "section_id": 99},
                ],
                "next_page": None,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert set(fetch(client, {1}, frozenset({42}))) == {1, 2}
