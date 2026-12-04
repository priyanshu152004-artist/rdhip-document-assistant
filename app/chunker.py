"""Clause-aware chunking.

Rules
* A new chunk starts at a numbered clause ("4.12.3 Compaction ..."), a section
  heading ("5 Bituminous Courses"), a minutes item ("Item 2."), or a page break
  (so that every chunk cites exactly one page).
* A clause title line on its own ("4.12 Wet Mix Macadam (WMM)") becomes the
  heading of the chunks that follow, rather than a chunk of its own.
* A table is always one chunk, never split.  A table that continues on the
  next page with the same header row is merged into the same chunk.
* Long runs of text are split at line boundaries at about CHUNK_MAX_CHARS.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import config
from .pdf_extract import PageContent

CLAUSE_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,3}){1,4})\s+[A-Z\"(]")
SECTION_RE = re.compile(r"^(\d{1,2})\s+[A-Z][A-Za-z ,&\-()]{2,80}$")
ITEM_RE = re.compile(r"^(item\s+\d+)[.:]", re.I)
TABLE_CAPTION_RE = re.compile(r"^table\s+\d+(\.\d+)*\b", re.I)


@dataclass
class Chunk:
    page_no: int
    page_end: int
    kind: str                     # text | table
    text: str
    clause_no: str | None = None
    heading: str | None = None
    table: dict | None = None     # {"caption":..., "header": [...], "rows": [[...]]}
    boxes: list = field(default_factory=list)   # [[page, x0, top, x1, bottom], ...]

    def embed_text(self, doc_title: str) -> str:
        head = f"{doc_title}. {self.heading or ''}".strip()
        return f"{head}\n{self.text}"


def table_to_text(caption: str | None, header: list[str], rows: list[list[str]]) -> str:
    """Rows written as 'Header: value' pairs so keyword and vector search can
    match a single row ("WMM field dry density frequency")."""
    lines = [caption] if caption else []
    for r in rows:
        lines.append("; ".join(f"{h}: {v}" for h, v in zip(header, r) if v))
    return "\n".join(lines)


def _is_title_only(text: str) -> bool:
    """'4.12 Wet Mix Macadam (WMM)' - a clause number followed by a short title
    with no sentence."""
    m = CLAUSE_RE.match(text)
    if not m:
        return False
    rest = text[len(m.group(1)):].strip()
    return len(rest) < 60 and not rest.endswith(".") and ". " not in rest


def chunk_pages(pages: list[PageContent], max_chars: int | None = None) -> list[Chunk]:
    max_chars = max_chars or config.CHUNK_MAX_CHARS
    chunks: list[Chunk] = []
    heading: str | None = None
    section: str | None = None
    cur: Chunk | None = None
    pending_caption: str | None = None

    def flush():
        nonlocal cur
        if cur and cur.text.strip():
            cur.text = cur.text.strip()
            chunks.append(cur)
        cur = None

    def start(page_no, clause=None):
        nonlocal cur
        flush()
        head = heading
        if head and clause:
            hm = CLAUSE_RE.match(head)
            if hm and not clause.startswith(hm.group(1) + "."):
                head = None          # stale heading from a different clause family
        cur = Chunk(page_no=page_no, page_end=page_no, kind="text", text="",
                    clause_no=clause, heading=" / ".join(x for x in (section, head) if x) or None)

    for page in pages:
        # page boundary: close the running text chunk, carry clause number on
        if cur is not None:
            carried = cur.clause_no
            flush()
            cur = None
        else:
            carried = None
        for b in page.blocks:
            if b["type"] == "table":
                flush()
                rows = b["rows"]
                header, body = rows[0], rows[1:]
                prev = chunks[-1] if chunks else None
                if (prev and prev.kind == "table" and prev.table["header"] == header
                        and prev.page_end == page.page_no - 1 and pending_caption is None):
                    prev.table["rows"].extend(body)
                    prev.page_end = page.page_no
                    prev.text = table_to_text(prev.table.get("caption"), header, prev.table["rows"])
                    prev.boxes.append([page.page_no, *b["bbox"]])
                else:
                    caption = pending_caption
                    chunks.append(Chunk(
                        page_no=page.page_no, page_end=page.page_no, kind="table",
                        text=table_to_text(caption, header, body),
                        clause_no=(re.search(r"\d+(\.\d+)+", caption).group(0) if caption and re.search(r"\d+(\.\d+)+", caption) else None),
                        heading=" / ".join(x for x in (section, heading, caption) if x) or None,
                        table={"caption": caption, "header": header, "rows": body},
                        boxes=[[page.page_no, *b["bbox"]]]))
                pending_caption = None
                carried = None
                continue

            text = b["text"]
            if TABLE_CAPTION_RE.match(text):
                pending_caption = text
                continue
            if pending_caption:          # caption not followed by a table: keep as text
                text = pending_caption + " " + text
                pending_caption = None

            sec = SECTION_RE.match(text)
            clause = CLAUSE_RE.match(text)
            item = ITEM_RE.match(text)
            if sec and not clause:
                flush()
                section, heading = text, None
                continue
            if clause and _is_title_only(text):
                flush()
                heading = text
                continue
            if clause or item:
                start(page.page_no, clause.group(1) if clause else item.group(1).title())
            elif cur is None:
                start(page.page_no, carried)
            elif len(cur.text) + len(text) > max_chars and cur.text.rstrip().endswith((".", ":", ";")):
                keep = cur.clause_no
                start(page.page_no, keep)

            cur.text += ("\n" if cur.text else "") + text
            cur.boxes.append([page.page_no, *b["bbox"]])
            if len(cur.text) > max_chars * 1.6:      # hard cap for run-on text
                keep = cur.clause_no
                start(page.page_no, keep)
        if pending_caption:              # caption at page end without table
            if cur is None:
                start(page.page_no, carried)
            cur.text += ("\n" if cur.text else "") + pending_caption
            pending_caption = None
    flush()
    return chunks


def boxes_json(chunk: Chunk) -> str:
    return json.dumps([[round(v, 1) if isinstance(v, float) else v for v in b] for b in chunk.boxes])
