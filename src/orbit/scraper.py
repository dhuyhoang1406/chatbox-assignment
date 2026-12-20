from urllib.parse import urlsplit

import httpx

from .network import request

HOST = "support.optisigns.com"
START = f"https://{HOST}/api/v2/help_center/en-us/articles.json?per_page=100"


def fetch(
    client: httpx.Client, selected: set[int], sections: frozenset[int] = frozenset()
) -> dict[int, dict]:
    found = {}
    seen = set()
    url = START
    while url:
        if (
            url in seen
            or urlsplit(url).scheme != "https"
            or urlsplit(url).hostname != HOST
        ):
            raise ValueError(f"Invalid pagination URL: {url}")
        seen.add(url)
        page = request(client.request, "GET", url).raise_for_status().json()
        for item in page["articles"]:
            tracked = item["id"] in selected or item.get("section_id") in sections
            if tracked and not item.get("draft"):
                found[item["id"]] = item
        url = page["next_page"]
    if missing := selected - found.keys():
        raise ValueError(f"Missing articles: {sorted(missing)}")
    return found
