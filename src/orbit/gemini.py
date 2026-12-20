import json
import os
import time
from pathlib import Path

import httpx

from .chunking import MAX_WORDS
from .network import request

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://generativelanguage.googleapis.com"


def call(method, path, **kwargs):
    key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
    if not key and (ROOT / ".env").is_file():
        for line in (ROOT / ".env").read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY":
                key = value.strip().strip("\"'")
                break
    if not key:
        raise SystemExit("Missing GEMINI_API_KEY")
    url = BASE + (path if path.startswith("/") else "/v1beta/" + path)
    try:
        response = request(
            httpx.request,
            method,
            url,
            headers={"x-goog-api-key": key},
            timeout=60,
            **kwargs,
        )
    except httpx.HTTPError as exc:
        raise SystemExit(type(exc).__name__) from None
    if not response.is_success:
        raise SystemExit(
            f"Gemini API returned HTTP {response.status_code} for {method} {path}"
        )
    return response.json() if response.content else {}


def listing(path, field):
    params = {}
    while True:
        page = call("GET", path, params=params)
        yield from page.get(field, [])
        if not page.get("nextPageToken"):
            return
        params["pageToken"] = page["nextPageToken"]


def get_store():
    label = "orbit-support-en"
    stores = [
        s
        for s in listing("fileSearchStores", "fileSearchStores")
        if s.get("displayName") == label
    ]
    if len(stores) > 1:
        raise RuntimeError("Duplicate store names")
    if stores:
        return stores[0]["name"]
    return call("POST", "fileSearchStores", json={"displayName": label})["name"]


def upload(store, label, content):
    metadata = json.dumps(
        {
            "displayName": label,
            "chunkingConfig": {
                "whiteSpaceConfig": {
                    "maxTokensPerChunk": MAX_WORDS,
                    "maxOverlapTokens": 0,
                }
            },
        }
    )
    op = call(
        "POST",
        f"/upload/v1beta/{store}:uploadToFileSearchStore",
        files=[
            ("metadata", (None, metadata, "application/json")),
            ("file", (label, content, "text/markdown")),
        ],
    )
    for _ in range(60):
        if op.get("done"):
            break
        time.sleep(2)
        op = call("GET", op["name"])
    if not op.get("done") or op.get("error"):
        raise RuntimeError(f"Indexing pending or failed: {op.get('error', label)}")
    name = op["response"]["documentName"]
    doc = call("GET", name)
    if doc.get("state") != "STATE_ACTIVE" or doc.get("displayName") != label:
        raise RuntimeError(f"Document not verified: {name}")
    return doc
