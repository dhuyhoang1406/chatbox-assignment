from unittest.mock import Mock

import pytest

from src.orbit import uploader


def test_sync_retries_and_replacement(monkeypatch, tmp_path):
    api = Mock()
    monkeypatch.setattr(uploader, "gemini", api)
    api.get_store.return_value = "store"
    api.listing.return_value = []
    path = tmp_path / "42.md"
    path.write_text("first")
    old = {"name": "old", "state": "STATE_ACTIVE"}
    api.upload.return_value = old
    assert uploader.sync([path])["added"] == 1
    old["displayName"] = api.upload.call_args.args[1]
    api.listing.return_value = [old]
    assert uploader.sync([path])["skipped"] == 1
    assert api.upload.call_count == 1

    path.write_text("second")
    api.upload.side_effect = RuntimeError("quota")
    with pytest.raises(RuntimeError):
        uploader.sync([path])
    api.call.assert_not_called()

    api.upload.side_effect = None
    api.upload.return_value = {"name": "new"}
    assert uploader.sync([path])["updated"] == 1
    api.call.assert_called_once_with("DELETE", "old", params={"force": "true"})


def test_gemini_pagination(monkeypatch):
    from src.orbit import gemini

    call = Mock(
        side_effect=[
            {"documents": [{"name": "first"}], "nextPageToken": "second"},
            {"documents": [{"name": "last"}]},
        ]
    )
    monkeypatch.setattr(gemini, "call", call)
    assert list(gemini.listing("store/documents", "documents")) == [
        {"name": "first"},
        {"name": "last"},
    ]
    assert call.call_args.kwargs["params"] == {"pageToken": "second"}


def test_upload_waits_for_active_document(monkeypatch):
    from src.orbit import gemini

    call = Mock(
        side_effect=[
            {"name": "operations/1"},
            {"done": True, "response": {"documentName": "documents/1"}},
            {"state": "STATE_PENDING", "displayName": "42.md"},
        ]
    )
    monkeypatch.setattr(gemini, "call", call)
    monkeypatch.setattr(gemini.time, "sleep", Mock())
    with pytest.raises(RuntimeError, match="not verified"):
        gemini.upload("store", "42.md", b"content")


def test_ambiguous_store_aborts(monkeypatch):
    from src.orbit import gemini

    stores = [{"displayName": "orbit-support-en"}] * 2
    monkeypatch.setattr(gemini, "listing", Mock(return_value=stores))
    with pytest.raises(RuntimeError, match="Duplicate"):
        gemini.get_store()
