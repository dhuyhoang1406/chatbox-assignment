import argparse
import json

import httpx

from src.orbit import config
from src.orbit.cleaner import render
from src.orbit.scraper import fetch


def scrape():
    lines = config.SELECTION_FILE.read_text().splitlines()
    ids = {int(line.split("#")[0]) for line in lines if line.strip()}
    with httpx.Client(timeout=config.SCRAPE_TIMEOUT_SECONDS) as client:
        sections = frozenset(map(int, config.SECTIONS_FILE.read_text().split()))
        articles = fetch(client, ids, sections)
    docs = {key: render(articles[key]) for key in sorted(articles)}
    output = config.ARTICLES_DIR
    output.mkdir(parents=True, exist_ok=True)
    index = []
    for key, text in docs.items():
        item = articles[key]
        path = output / f"{key}.md"
        path.write_text(text, encoding="utf-8")
        index.append({k: item[k] for k in ("id", "title", "html_url", "updated_at")})
    config.INDEX_FILE.write_text(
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
        rows = json.loads(config.INDEX_FILE.read_text())
        sync([config.ARTICLES_DIR / f"{row['id']}.md" for row in rows])


if __name__ == "__main__":
    main()
