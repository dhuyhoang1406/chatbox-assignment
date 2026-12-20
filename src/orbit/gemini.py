import json
import time

import httpx

from . import config
from .network import request


def call(method, path, **kwargs):
    key = config.api_key()
    url = config.GEMINI_BASE + (
        path if path.startswith("/") else f"/{config.API_VERSION}/{path}"
    )
    try:
        response = request(
            httpx.request,
            method,
            url,
            headers={"x-goog-api-key": key},
            timeout=config.GEMINI_TIMEOUT_SECONDS,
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
    label = config.STORE_NAME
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
                    "maxTokensPerChunk": config.MAX_WORDS,
                    "maxOverlapTokens": config.OVERLAP_WORDS,
                }
            },
        }
    )
    op = call(
        "POST",
        f"/upload/{config.API_VERSION}/{store}:uploadToFileSearchStore",
        files=[
            ("metadata", (None, metadata, "application/json")),
            ("file", (label, content, "text/markdown")),
        ],
    )
    for _ in range(config.POLL_ATTEMPTS):
        if op.get("done"):
            break
        time.sleep(config.POLL_INTERVAL_SECONDS)
        op = call("GET", op["name"])
    if not op.get("done") or op.get("error"):
        raise RuntimeError(f"Indexing pending or failed: {op.get('error', label)}")
    name = op["response"]["documentName"]
    doc = call("GET", name)
    if doc.get("state") != config.ACTIVE_STATE or doc.get("displayName") != label:
        raise RuntimeError(f"Document not verified: {name}")
    return doc
