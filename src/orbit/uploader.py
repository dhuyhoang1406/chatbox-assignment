import hashlib
import json
import re

from . import gemini


def sync(paths):
    paths = list(paths)
    if not paths or len({p.stem for p in paths}) != len(paths):
        raise ValueError("Expected a nonempty index with unique article IDs")
    store = gemini.get_store()
    print(f"Store: {store}", flush=True)
    versions = {}
    for doc in gemini.listing(store + "/documents", "documents"):
        match = re.fullmatch(r"([0-9]+)-[a-f0-9]{64}\.md", doc.get("displayName", ""))
        if match:
            versions.setdefault(match[1], []).append(doc)

    counts = {"added": 0, "updated": 0, "skipped": 0}
    chunks = []
    status = "failed"
    try:
        for path in paths:
            content = path.read_bytes()
            if not content.strip() or not path.stem.isdecimal():
                raise ValueError(f"Invalid article: {path}")
            label = f"{path.stem}-{hashlib.sha256(content).hexdigest()}.md"
            old = versions.get(path.stem, [])
            if any(d.get("state") != "STATE_ACTIVE" for d in old):
                raise RuntimeError(f"Check inactive document for {path.name}")
            current = next((d for d in old if d["displayName"] == label), None)
            if current:
                counts["skipped"] += 1
            else:
                current = gemini.upload(store, label, content)
                counts["updated" if old else "added"] += 1
                chunks.append(current.get("chunkCount"))
                print(f"Indexed {path.name}", flush=True)
            # Retire only managed versions after a verified replacement.
            for doc in old:
                if doc["name"] != current["name"]:
                    gemini.call("DELETE", doc["name"], params={"force": "true"})
        status = "success"
    finally:
        total = sum(chunks) if None not in chunks else "unavailable"
        print(
            json.dumps(
                dict(
                    status=status,
                    articles=len(paths),
                    **counts,
                    files_embedded=len(chunks),
                    chunks_embedded=total,
                )
            ),
            flush=True,
        )
    return counts
