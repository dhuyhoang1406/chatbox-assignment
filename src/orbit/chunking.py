"""Split long Markdown articles without mixing unrelated sections."""

import re

from . import config

HEADING = re.compile(r"^ {0,3}(#{1,6})\s+")
STEP = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def sections(text):
    """Yield heading paths and blocks, ignoring headings inside code fences."""
    stack, blocks, lines = [], [], []
    fence = None

    def flush():
        if lines:
            blocks.append("\n".join(lines))
            lines.clear()

    for line in text.splitlines():
        marker = FENCE.match(line)
        heading = HEADING.match(line)
        if fence:
            lines.append(line)
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
                flush()
        elif marker:
            flush()
            fence = marker[1]
            lines.append(line)
        elif heading:
            flush()
            depth = len(heading[1])
            if blocks or (stack and stack[-1][0] >= depth):
                yield [title for _, title in stack], blocks
                blocks = []
            while stack and stack[-1][0] >= depth:
                stack.pop()
            stack.append((depth, line))
        elif not line.strip():
            flush()
        else:
            if STEP.match(line):
                flush()
            lines.append(line)
    flush()
    if blocks or stack:
        yield [title for _, title in stack], blocks


def windows(text, limit, prose=True):
    """Prefer complete sentences. Repeat a short final sentence when possible."""
    words = list(re.finditer(r"\S+", text))
    start = 0
    while len(words) - start > limit:
        end = start + limit
        following = end
        if prose:
            stops = [
                i + 1
                for i in range(start, end)
                if words[i][0].endswith((".", "!", "?"))
            ]
            if stops and stops[-1] >= start + limit // 2:
                end = following = stops[-1]
                if len(stops) > 1 and end - stops[-2] <= min(
                    config.CONTEXT_WORDS, limit // 10
                ):
                    following = stops[-2]
        yield text[words[start].start() : words[end].start()].rstrip()
        start = following
    yield text[words[start].start() :] if start else text


def split_block(block, limit):
    if len(block.split()) <= limit:
        yield block
        return
    lines = block.splitlines()
    if (
        len(lines) > 2
        and lines[0].lstrip().startswith("|")
        and re.match(r"^\s*\|[ :|-]+$", lines[1])
    ):
        header = "\n".join(lines[:2])
        room = limit - len(header.split())
        if room > 0:
            rows = []
            for row in lines[2:]:
                for piece in windows(row, room, False):
                    if sum(len(r.split()) for r in rows) + len(piece.split()) > room:
                        yield "\n".join([header, *rows])
                        rows = []
                    rows.append(piece)
            yield "\n".join([header, *rows])
            return
    if FENCE.match(block) and len(lines) > 2 and FENCE.match(lines[-1]):
        room = limit - len(lines[0].split()) - len(lines[-1].split())
        if room > 0:
            for piece in windows("\n".join(lines[1:-1]), room, False):
                yield "\n".join([lines[0], piece, lines[-1]])
            return
    yield from windows(block, limit, not FENCE.match(block))


def split_article(content: bytes) -> list[bytes]:
    text = content.decode("utf-8")
    if not text.strip():
        raise ValueError("Empty article")
    if len(text.split()) <= config.MAX_WORDS:
        return [content]
    header = re.match(r"\A# [^\n]+\n\nArticle URL: [^\n]+\n\n", text)
    source = header.group() if header else ""
    result = []
    for path, blocks in sections(text[len(source) :]):
        prefix = source + "".join(h + "\n\n" for h in path)
        limit = config.MAX_WORDS - len(prefix.split())
        if limit < 1:
            raise ValueError("Heading path exceeds chunk budget")
        current = []
        used = 0
        for block in blocks:
            for part in split_block(block, limit):
                size = len(part.split())
                if used + size > limit:
                    result.append((prefix + "\n\n".join(current)).encode())
                    last = current[-1]
                    repeat = (
                        STEP.match(last)
                        and STEP.match(part)
                        and len(last.split()) <= min(config.CONTEXT_WORDS, limit - size)
                    )
                    current = [last] if repeat else []
                    used = len(last.split()) if repeat else 0
                current.append(part)
                used += size
        result.append((prefix + "\n\n".join(current)).encode())
    return result
