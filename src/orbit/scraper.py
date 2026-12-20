from urllib.parse import urlsplit

import httpx

HOST = "support.optisigns.com"
START = f"https://{HOST}/api/v2/help_center/en-us/articles.json?per_page=100"


def fetch(client: httpx.Client, selected: set[int]) -> dict[int, dict]:
    found = {}
    seen = set()
    url = START
    while url and found.keys() != selected:
        if url in seen or urlsplit(url).hostname != HOST:
            raise ValueError(f"Invalid pagination URL: {url}")
        seen.add(url)
        page = client.get(url).raise_for_status().json()
        for item in page["articles"]:
            if item["id"] in selected and not item.get("draft"):
                found[item["id"]] = item
        url = page["next_page"]
    if missing := selected - found.keys():
        raise ValueError(f"Missing articles: {sorted(missing)}")
    return found
