"""Chunking: clause boundaries, tables kept whole, OCR, headers removed."""
import os

from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

from app.chunker import chunk_pages
from app.pdf_extract import extract
from conftest import SEED

DOCS = os.path.join(SEED, "docs")


def chunks_of(name):
    return chunk_pages(extract(os.path.join(DOCS, name)))


def test_each_numbered_clause_starts_its_own_chunk():
    ch = chunks_of("technical_specification.pdf")
    by_clause = {c.clause_no: c for c in ch if c.clause_no}
    for clause in ["3.5.2", "4.12.3", "4.12.4", "5.3.3", "5.3.4"]:
        assert clause in by_clause, clause
        assert by_clause[clause].text.startswith(clause + " ")
    assert by_clause["4.12.3"].page_no == 6
    assert "98 per cent" in by_clause["4.12.3"].text
    # the next clause is not glued onto 4.12.3
    assert "4.12.4" not in by_clause["4.12.3"].text


def test_clause_title_line_becomes_heading_not_chunk():
    ch = chunks_of("technical_specification.pdf")
    assert not any(c.text.strip() == "4.12 Wet Mix Macadam (WMM)" for c in ch)
    c = next(c for c in ch if c.clause_no == "4.12.3")
    assert "4.12 Wet Mix Macadam (WMM)" in c.heading


def test_table_is_one_chunk_with_every_row():
    ch = chunks_of("quality_assurance_manual.pdf")
    tables = [c for c in ch if c.kind == "table" and c.table["caption"].startswith("Table 6.1")]
    assert len(tables) == 1
    t = tables[0]
    assert t.table["header"] == ["Layer", "Test", "Frequency", "Acceptance criterion"]
    assert len(t.table["rows"]) == 12
    assert {r[0] for r in t.table["rows"]} == {"Embankment", "Subgrade", "GSB", "WMM", "DBM", "BC"}
    # table cells are not duplicated into neighbouring text chunks
    assert not any("One test per 500 sq m" in c.text for c in ch if c.kind == "text")


def test_table_continuing_on_next_page_is_merged(tmp_path):
    path = str(tmp_path / "long_table.pdf")
    rows = [["Item", "Value"]] + [[f"Row {i}", f"{i * 10} mm"] for i in range(1, 90)]
    t = Table(rows, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    doc = SimpleDocTemplate(path, pagesize=A4)
    doc.build([Paragraph("Table 9.1 Long table", getSampleStyleSheet()["BodyText"]), t])
    ch = chunk_pages(extract(path))
    tables = [c for c in ch if c.kind == "table"]
    assert len(tables) == 1
    assert tables[0].page_no == 1 and tables[0].page_end >= 2
    assert len(tables[0].table["rows"]) == 89


def test_running_header_and_page_numbers_removed():
    for c in chunks_of("contract_general_conditions.pdf"):
        assert "Rampur-Devgarh Highway Improvement Project (RDHIP) |" not in c.text
        assert not any(line.strip().startswith("Page ") for line in c.text.splitlines())


def test_scanned_page_is_ocred_with_boxes():
    pages = extract(os.path.join(DOCS, "letter_aggregate_sources_scanned.pdf"))
    assert pages[0].ocr is True
    assert "Bharatpur quarry" in pages[0].text
    assert "24 per cent" in pages[0].text
    ch = chunk_pages(pages)
    assert ch and all(len(c.boxes) > 0 for c in ch)
    x0, top, x1, bottom = ch[0].boxes[0][1:]
    assert 0 <= x0 < x1 <= pages[0].width and 0 <= top < bottom <= pages[0].height


def test_text_chunks_cite_a_single_page_and_have_boxes():
    for name in ["contract_general_conditions.pdf", "technical_specification.pdf"]:
        for c in chunks_of(name):
            if c.kind == "text":
                assert c.page_no == c.page_end
            assert c.boxes and all(b[0] in (c.page_no, c.page_end) or c.page_no <= b[0] <= c.page_end for b in c.boxes)


def test_minutes_items_are_separate_chunks():
    ch = chunks_of("minutes_mom-07.pdf")
    items = [c for c in ch if (c.clause_no or "").startswith("Item")]
    assert [c.clause_no for c in items] == ["Item 1", "Item 2", "Item 3"]
    assert "fly ash" in items[0].text
