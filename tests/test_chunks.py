import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.orbit import gemini, uploader
from src.orbit.chunking import split_article
from src.orbit.config import MAX_WORDS


@pytest.mark.parametrize("size", [1, 512, 513, 1024, 1025])
def test_boundaries(size):
    content = " ".join(map(str, range(size))).encode()
    parts = split_article(content)
    assert len(parts) == (size + MAX_WORDS - 1) // MAX_WORDS
    assert b" ".join(parts) == content


def test_export_preserves_source_and_words():
    for path in (Path(__file__).parents[1] / "data/articles").glob("*.md"):
        content = path.read_bytes()
        prefix = content.split(b"\n\n", 2)[:2]
        header = b"\n\n".join(prefix)
        parts = split_article(content)
        assert all(
            p.startswith(header) and len(p.decode().split()) <= MAX_WORDS for p in parts
        )
        # Heading paths, table headers and overlaps may repeat source words.
        actual = iter(word for p in parts for word in p[len(header) :].decode().split())
        assert all(
            word in actual for word in content[len(header) :].decode().split()
        ), path


def test_resume_after_partial_upload(tmp_path, monkeypatch, capsys):
    path = tmp_path / "42.md"
    path.write_text("test " * 513)
    docs = [
        {
            "name": "old",
            "displayName": "42-" + "a" * 64 + ".md",
            "state": "STATE_ACTIVE",
        }
    ]
    api = Mock()
    api.get_store.return_value = "store"
    monkeypatch.setattr(uploader, "gemini", api)
    api.listing.return_value = docs

    def upload(store, label, part):
        doc = {"name": label, "displayName": label, "state": "STATE_ACTIVE"}
        docs.append(doc)
        return doc

    def interrupt(*args):
        if len(docs) > 1:
            raise RuntimeError("quota")
        return upload(*args)

    api.upload.side_effect = interrupt
    with pytest.raises(RuntimeError, match="quota"):
        uploader.sync([path])
    result = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (result["chunks_embedded"], result["files_embedded"]) == (1, 0)
    api.call.assert_not_called()
    api.upload.side_effect = upload
    assert uploader.sync([path])["updated"] == 1
    api.call.assert_called_once_with("DELETE", "old", params={"force": "true"})
    result = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (result["chunks_embedded"], result["files_embedded"]) == (1, 1)
    docs.pop(0)
    assert uploader.sync([path])["skipped"] == 1
    assert api.upload.call_count == 3


def test_legacy_skip(tmp_path, monkeypatch):
    api = Mock()
    api.get_store.return_value = "store"
    monkeypatch.setattr(uploader, "gemini", api)
    path = tmp_path / "42.md"
    path.write_bytes(b"legacy")
    label = f"42-{sha256(path.read_bytes()).hexdigest()}.md"
    api.listing.return_value = [
        {"name": "old", "displayName": label, "state": "STATE_ACTIVE"}
    ]
    assert uploader.sync([path])["skipped"] == 1
    api.upload.assert_not_called()


def test_upload_chunk_config(monkeypatch):
    call = Mock(
        side_effect=[
            {"done": True, "response": {"documentName": "d"}},
            {"state": "STATE_ACTIVE", "displayName": "42.md"},
        ]
    )
    monkeypatch.setattr(gemini, "call", call)
    gemini.upload("store", "42.md", b"article")
    data = json.loads(call.call_args_list[0].kwargs["files"][0][1][1])
    assert data["chunkingConfig"]["whiteSpaceConfig"] == {
        "maxTokensPerChunk": MAX_WORDS,
        "maxOverlapTokens": 0,
    }


def test_heading_path_and_fenced_heading():
    source = "# Help\n\nArticle URL: https://example.org\n\n"
    text = (
        source
        + "## Setup\n### Video\n"
        + "word " * 520
        + "\n\n```py\n# comment\n```\n## Audio\nMute"
    )
    parts = [x.decode() for x in split_article(text.encode())]
    assert all("## Setup\n\n### Video" in x for x in parts[:-1])
    assert "```py\n# comment\n```" in parts[-2]
    assert "Setup" not in parts[-1] and "## Audio" in parts[-1]


def test_sentence_overlap():
    text = "A " * 474 + "end. Short sentence. " + "B " * 60
    first, second = split_article(text.encode())
    assert first.endswith(b"Short sentence.")
    assert second.startswith(b"Short sentence. B")


def test_table_and_steps():
    header = "| Key | Value |\n| --- | --- |"
    parts = split_article((header + "\n| A | B |" * 200).encode())
    assert len(parts) > 1 and all(p.startswith(header.encode()) for p in parts)
    steps = split_article(
        ("1. " + "A " * 505 + "\n2. Click save.\n3. " + "B " * 20).encode()
    )
    assert len(steps) == 2 and all(b"2. Click save." in part for part in steps)


def test_reuse_and_removal(monkeypatch, tmp_path):
    path = tmp_path / "42.md"
    a = "## A\n" + "a " * 300
    b = "## B\n" + "b " * 300
    c = "## C\n" + "c " * 300
    api = Mock()
    api.get_store.return_value = "store"
    monkeypatch.setattr(uploader, "gemini", api)
    docs = {}
    api.listing.side_effect = lambda *_: list(docs.values())

    def upload(store, label, part):
        docs[label] = {"name": label, "displayName": label, "state": "STATE_ACTIVE"}
        return docs[label]

    api.upload.side_effect = upload
    api.call.side_effect = lambda method, name, params: docs.pop(name)
    for sections, expected, uploads in [
        ([a, b, c], "added", 3),
        ([a, b + "extra", c], "updated", 1),
        ([a, c], "updated", 0),
        ([c, a], "skipped", 0),
    ]:
        path.write_text("\n".join(sections))
        api.upload.reset_mock()
        assert uploader.sync([path])[expected] == 1
        assert api.upload.call_count == uploads
        assert len(docs) == len(sections)


def test_complete_v1_is_kept():
    content = b"hello"
    base = "42-" + sha256(content).hexdigest()
    existing = {f"{base}-v1-{i}-of-2.md": {} for i in (1, 2)}
    assert uploader.desired_parts("42", content, existing).keys() == existing.keys()
    existing.popitem()
    assert all(
        k.endswith("-v2.md") for k in uploader.desired_parts("42", content, existing)
    )
