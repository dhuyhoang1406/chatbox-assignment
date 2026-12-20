import hashlib
import json
import re

from . import config, gemini
from .chunking import split_article

MANAGED = re.compile(
    rf"([0-9]+)-[a-f0-9]{{64}}(?:-v1-\d+-of-\d+|-v{config.CHUNK_VERSION})?\.md"
)


def desired_parts(article_id, content, existing):
    # Preserve unchanged whole files and complete v1 batches without reindexing.
    base = f"{article_id}-{hashlib.sha256(content).hexdigest()}"
    if base + ".md" in existing:
        return {base + ".md": content}
    for label in existing:
        if label.startswith(base + "-v1-1-of-"):
            total = int(label.rsplit("-", 1)[1][:-3])
            if 0 < total <= len(existing):
                labels = [f"{base}-v1-{i}-of-{total}.md" for i in range(1, total + 1)]
                if all(key in existing for key in labels):
                    return dict.fromkeys(labels, content)
    # Hash the actual upload (including heading path), independent of position.
    # Identical parts of one article share one document.
    return {
        f"{article_id}-{hashlib.sha256(part).hexdigest()}-v{config.CHUNK_VERSION}.md": part
        for part in split_article(content)
    }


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
    files = chunks = retired = 0
    status = "failed"
    try:
        for path in paths:
            content = path.read_bytes()
            if not content.strip() or not path.stem.isdecimal():
                raise ValueError(f"Invalid article: {path}")
            old = versions.get(path.stem, [])
            if any(d.get("state") != config.ACTIVE_STATE for d in old):
                raise RuntimeError(f"Check inactive document for {path.name}")
            existing = {d["displayName"]: d for d in old}
            wanted = desired_parts(path.stem, content, existing)
            missing = wanted.keys() - existing.keys()
            obsolete = existing.keys() - wanted.keys()
            if missing:
                for label, part in wanted.items():
                    if label in missing:
                        existing[label] = gemini.upload(store, label, part)
                        chunks += 1
                files += 1
                print(f"Indexed {path.name}: {len(missing)} new chunks", flush=True)

            # Only retire old versions once every replacement part is active.
            keep = {existing[label]["name"] for label in wanted}
            for doc in old:
                if doc["name"] not in keep:
                    gemini.call("DELETE", doc["name"], params={"force": "true"})
                    retired += 1
            if obsolete:
                counts["updated"] += 1
            elif missing:
                counts["added"] += 1
            else:
                counts["skipped"] += 1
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
                    "documents_retired": retired,
                    "chunk_unit": "active_markdown_part",
                }
            ),
            flush=True,
        )
    return counts
