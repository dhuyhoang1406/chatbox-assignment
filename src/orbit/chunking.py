"""Bound each upload by Gemini's whitespace limit, including its citation."""

import re

from .config import MAX_WORDS


def split_article(content: bytes) -> list[bytes]:
    text = content.decode("utf-8")
    if not text.strip():
        raise ValueError("Empty article")
    if len(text.split()) <= MAX_WORDS:
        return [content]

    header = re.match(r"\A# [^\n]+\n\nArticle URL: [^\n]+\n\n", text)
    prefix = header.group() if header else ""
    limit = MAX_WORDS - len(prefix.split())
    if limit < 1:
        raise ValueError("Article header exceeds chunk limit")

    chunks = []
    current = ""
    # Prefer paragraph boundaries. Split overlong paragraphs at whitespace.
    for paragraph in re.split(r"\n\s*\n", text[len(prefix) :].strip()):
        if current and len(current.split()) + len(paragraph.split()) > limit:
            chunks.append((prefix + current).encode())
            current = ""
        # Match complete words so code indentation and line breaks survive.
        words = list(re.finditer(r"\S+", paragraph))
        start = 0
        for boundary in words[limit::limit]:
            chunks.append(
                (prefix + paragraph[start : boundary.start()].rstrip()).encode()
            )
            start = boundary.start()
        current = current + "\n\n" + paragraph[start:] if current else paragraph[start:]
    if current:
        chunks.append((prefix + current).encode())
    return chunks
