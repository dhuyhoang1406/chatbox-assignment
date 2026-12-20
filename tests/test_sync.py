from unittest.mock import Mock

import pytest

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
