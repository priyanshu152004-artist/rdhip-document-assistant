"""Turn a PDF into pages of ordered blocks (text lines and tables) with
bounding boxes in PDF points (top-left origin), running OCR on pages that have
no text layer.

Block shapes:
    {"type": "line",  "text": str, "bbox": [x0, top, x1, bottom]}
    {"type": "table", "rows": [[cell, ...], ...], "bbox": [...]}
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import pdfplumber

from . import config

MIN_TEXT_CHARS = 25          # fewer characters than this on a page => treat as scanned
PAGE_NO_RE = re.compile(r"^\s*(page\s*)?\d+(\s*(of|/)\s*\d+)?\s*$", re.I)


@dataclass
class PageContent:
    page_no: int
    width: float
    height: float
    blocks: list = field(default_factory=list)
    ocr: bool = False

    @property
    def text(self) -> str:
        out = []
        for b in self.blocks:
            if b["type"] == "line":
                out.append(b["text"])
            else:
                out.extend(" | ".join(c or "" for c in r) for r in b["rows"])
        return "\n".join(out)


def _group_lines(words: list[dict], tol: float = 3.0) -> list[dict]:
    """Group words into lines by their vertical position."""
    words = sorted(words, key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
    out = []
    for ws in lines:
        ws.sort(key=lambda w: w["x0"])
        out.append({
            "type": "line",
            "text": " ".join(w["text"] for w in ws).strip(),
            "bbox": [min(w["x0"] for w in ws), min(w["top"] for w in ws),
                     max(w["x1"] for w in ws), max(w["bottom"] for w in ws)],
        })
    return [l for l in out if l["text"]]


def _inside(word: dict, bbox) -> bool:
    x0, top, x1, bottom = bbox
    cx = (word["x0"] + word["x1"]) / 2
    cy = (word["top"] + word["bottom"]) / 2
    return x0 - 1 <= cx <= x1 + 1 and top - 1 <= cy <= bottom + 1


def _clean_cell(c) -> str:
    return re.sub(r"\s+", " ", c or "").strip()


def _ocr_page(pdf_path: str, page_no: int, width: float, height: float) -> list[dict]:
    """OCR one page.  Returns line blocks with boxes converted to PDF points."""
    import pytesseract
    from pdf2image import convert_from_path

    images = convert_from_path(pdf_path, dpi=config.OCR_DPI, first_page=page_no, last_page=page_no)
    if not images:
        return []
    img = images[0]
    sx, sy = width / img.width, height / img.height
    data = pytesseract.image_to_data(img, lang=config.OCR_LANG, output_type=pytesseract.Output.DICT)
    groups: dict[tuple, list[dict]] = {}
    for i, txt in enumerate(data["text"]):
        txt = (txt or "").strip()
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1
        if not txt or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        groups.setdefault(key, []).append({
            "text": txt,
            "x0": data["left"][i] * sx, "x1": (data["left"][i] + data["width"][i]) * sx,
            "top": data["top"][i] * sy, "bottom": (data["top"][i] + data["height"][i]) * sy,
        })
    lines = []
    for ws in groups.values():
        ws.sort(key=lambda w: w["x0"])
        lines.append({"type": "line", "text": " ".join(w["text"] for w in ws),
                      "bbox": [min(w["x0"] for w in ws), min(w["top"] for w in ws),
                               max(w["x1"] for w in ws), max(w["bottom"] for w in ws)]})
    lines.sort(key=lambda l: (l["bbox"][1], l["bbox"][0]))
    return lines


def extract(pdf_path: str, ocr: bool = True) -> list[PageContent]:
    pages: list[PageContent] = []
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            pc = PageContent(page_no=idx, width=float(page.width), height=float(page.height))
            words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
            text_chars = sum(len(w["text"]) for w in words)
            if text_chars < MIN_TEXT_CHARS:
                if ocr:
                    pc.blocks = _ocr_page(pdf_path, idx, pc.width, pc.height)
                    pc.ocr = True
                pages.append(pc)
                continue

            tables = []
            for t in page.find_tables():
                rows = [[_clean_cell(c) for c in r] for r in t.extract()]
                rows = [r for r in rows if any(r)]
                if len(rows) >= 2 and len(rows[0]) >= 2:
                    tables.append({"type": "table", "rows": rows, "bbox": list(t.bbox)})
            free_words = [w for w in words if not any(_inside(w, t["bbox"]) for t in tables)]
            blocks = _group_lines(free_words) + tables
            blocks.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))
            pc.blocks = blocks
            pages.append(pc)

    _strip_running_headers(pages)
    return pages


def _strip_running_headers(pages: list[PageContent]) -> None:
    """Remove page numbers and lines repeated at the top/bottom of most pages."""
    if not pages:
        return
    edge_lines = Counter()
    for p in pages:
        for b in p.blocks:
            if b["type"] == "line" and (b["bbox"][1] < p.height * 0.08 or b["bbox"][3] > p.height * 0.93):
                edge_lines[b["text"]] += 1
    repeated = {t for t, n in edge_lines.items() if n >= max(2, len(pages) * 0.6)}
    for p in pages:
        kept = []
        for b in p.blocks:
            if b["type"] == "line":
                at_edge = b["bbox"][1] < p.height * 0.08 or b["bbox"][3] > p.height * 0.93
                if at_edge and (b["text"] in repeated or PAGE_NO_RE.match(b["text"])):
                    continue
                if len(pages) == 1 and at_edge and "|" in b["text"] and b["bbox"][1] < p.height * 0.08:
                    continue  # single-page documents: running header "Project | Title"
            kept.append(b)
        p.blocks = kept
