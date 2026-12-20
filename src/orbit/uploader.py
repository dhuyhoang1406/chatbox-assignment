import hashlib
import json
import re

from . import config, gemini
from .chunking import split_article

MANAGED = re.compile(
    rf"([0-9]+)-[a-f0-9]{{64}}(?:-v{config.CHUNK_VERSION}-\d+-of-\d+)?\.md"
)


def sync(paths):
    paths = list(paths)
    if not paths or len({p.stem for p in paths}) != len(paths):
        raise ValueError("Expected a nonempty index with unique article IDs")
    store = gemini.get_store()
    print(f"Store: {store}", flush=True)
    versions = {}
    for doc in gemini.listing(store + "/documents", "documents"):
        match = MANAGED.fullmatch(doc.get("displayName", ""))
        if match:
            versions.setdefault(match[1], []).append(doc)

    counts = {"added": 0, "updated": 0, "skipped": 0}
    files = chunks = 0
    status = "failed"
    try:
        for path in paths:
            content = path.read_bytes()
            if not content.strip() or not path.stem.isdecimal():
                raise ValueError(f"Invalid article: {path}")
            base = f"{path.stem}-{hashlib.sha256(content).hexdigest()}"
            old = versions.get(path.stem, [])
            if any(d.get("state") != config.ACTIVE_STATE for d in old):
                raise RuntimeError(f"Check inactive document for {path.name}")
            existing = {d["displayName"]: d for d in old}
            # Keep unchanged single-file uploads made before explicit chunking.
            legacy = base + ".md"
            if legacy in existing:
                wanted = {legacy: content}
            else:
                parts = split_article(content)
                wanted = {
                    f"{base}-v{config.CHUNK_VERSION}-{i}-of-{len(parts)}.md": part
                    for i, part in enumerate(parts, 1)
                }
            missing = wanted.keys() - existing.keys()
            if missing:
                updated = bool(existing.keys() - wanted.keys())
                for label, part in wanted.items():
                    if label in missing:
                        existing[label] = gemini.upload(store, label, part)
                        chunks += 1
                files += 1
                counts["updated" if updated else "added"] += 1
                print(f"Indexed {path.name}: {len(missing)} new chunks", flush=True)
            else:
                counts["skipped"] += 1

            # Only retire old versions once every replacement part is active.
            keep = {existing[label]["name"] for label in wanted}
            for doc in old:
                if doc["name"] not in keep:
                    gemini.call("DELETE", doc["name"], params={"force": "true"})
        status = "success"
    finally:
        print(
            json.dumps(
                {
                    "status": status,
                    "articles": len(paths),
                    **counts,
                    "files_embedded": files,
                    "chunks_embedded": chunks,
                    "chunk_unit": "active_markdown_part",
                }
            ),
            flush=True,
        )
    return counts
