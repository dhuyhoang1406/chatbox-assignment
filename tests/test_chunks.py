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
        assert (
            b" ".join(p[len(header) :] for p in parts).split()
            == content[len(header) :].split()
        )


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
