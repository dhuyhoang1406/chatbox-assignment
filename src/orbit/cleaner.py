import re
from html import escape, unescape

from bs4 import BeautifulSoup
from markdownify import markdownify


def render(item: dict) -> str:
    soup = BeautifulSoup(item["body"] or "", "html.parser")
    for tag in soup.select(
        "nav, script, style, footer, aside.ad, .ads, [role=navigation]"
    ):
        tag.decompose()
    for tag in soup.select("p, h2, h3"):
        if re.match(
            r"OptiSigns is (?:the|a) leader in|^That[’']s all!?$",
            tag.get_text(" ", strip=True),
            re.IGNORECASE,
        ):
            tag.decompose()

    for frame in soup.select("iframe[src], video[src]"):
        link = soup.new_tag("a", href=frame["src"])
        link.string = frame.get("title") or "Watch video"
        frame.replace_with(link)

    # Keep Zendesk fragment targets even when heading slugs differ.
    targets = {a["href"][1:] for a in soup.select('a[href^="#"]')}
    anchors = {}
    for tag in soup.select("[id], a[name]"):
        target = tag.get("name") or tag.get("id")
        if target in targets:
            marker = f"ORBITANCHOR{len(anchors)}END"
            anchors[marker] = f'<a id="{escape(target)}"></a>'
            tag.insert_before(soup.new_string(f"\n\n{marker}\n\n"))

    # Recover missing fragment anchors from an exact table-of-contents title.
    headings = {h.get_text(strip=True): h for h in soup.select("h1,h2,h3,h4")}
    for link in soup.select('a[href^="#"]'):
        anchor = f'<a id="{escape(unescape(link["href"][1:]))}"></a>'
        heading = headings.get(link.get_text(strip=True))
        if heading and anchor not in anchors.values():
            marker = f"ORBITANCHOR{len(anchors)}END"
            anchors[marker] = anchor
            heading.insert_before(soup.new_string(f"\n\n{marker}\n\n"))

    for img in soup.select("img[src]"):
        img["alt"] = img.get("alt") or "Screenshot"
    body = markdownify(
        str(soup),
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,
        table_infer_header=True,
    ).strip()
    for marker, anchor in anchors.items():
        body = body.replace(marker, anchor)
    if not body:
        raise ValueError(f"Empty article: {item['id']}")
    return f"# {item['title'].strip()}\n\nArticle URL: {item['html_url']}\n\n{body}\n"
