import argparse
import json
from pathlib import Path

import httpx

from src.orbit.cleaner import render
from src.orbit.scraper import fetch

ROOT = Path(__file__).resolve().parent


def scrape():
    lines = (ROOT / "selection.txt").read_text().splitlines()
    ids = {int(line.split("#")[0]) for line in lines if line.strip()}
    with httpx.Client(timeout=30) as client:
        sections = frozenset(map(int, (ROOT / "sections.txt").read_text().split()))
        articles = fetch(client, ids, sections)
    docs = {key: render(articles[key]) for key in sorted(articles)}
    output = ROOT / "data" / "articles"
    output.mkdir(parents=True, exist_ok=True)
    index = []
    for key, text in docs.items():
        item = articles[key]
        path = output / f"{key}.md"
        path.write_text(text, encoding="utf-8")
        index.append({k: item[k] for k in ("id", "title", "html_url", "updated_at")})
    (output.parent / "index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Saved {len(docs)} articles to {output}")


def main():
    from src.orbit.uploader import sync

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["scrape", "sync", "run"], nargs="?", default="run"
    )
    args = parser.parse_args()
    if args.action != "sync":
        scrape()
    if args.action != "scrape":
        rows = json.loads((ROOT / "data/index.json").read_text())
        sync([ROOT / "data/articles" / f"{row['id']}.md" for row in rows])


if __name__ == "__main__":
    main()
