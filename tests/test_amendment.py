"""Latest rule wins: amended clauses, circular citations, effective dates."""
import os

from app import db, indexer, retrieval
from app.answer import NOT_FOUND_TOKEN
from conftest import FakeLLM, run_answer, user

WMM_Q = "What is the compaction requirement for WMM?"


def test_amending_circular_is_pulled_in_with_old_and_new_text(conn):
    r = retrieval.search(conn, user(conn, "eng.pkg1"), WMM_Q)
    codes = [p.code for p in r.passages]
    assert "SPEC" in codes and "CIR-01" in codes
    a = next(a for a in r.amendments if a.clause == "4.12.3")
    assert a.circular_code == "CIR-01" and a.effective_date == "2024-07-01"
    assert "98 per cent" in a.old_text and "100 per cent" in a.new_text


def test_circular_retrieved_first_pulls_in_the_clause_it_amends(conn):
    r = retrieval.search(conn, user(conn, "eng.pkg1"), "What did circular CIR-03 change about DBM laying temperature?")
    assert any(p.code == "SPEC" and p.clause_no == "5.3.4" for p in r.passages)
    assert any(a.circular_code == "CIR-03" and "130" in a.new_text for a in r.amendments)


def test_answer_cites_both_clause_and_circular_and_states_new_value(conn):
    _, p = run_answer(conn, user(conn, "eng.pkg1"), WMM_Q, llm=None)
    cited = {c["code"] for c in p["citations"].values()}
    assert {"SPEC", "CIR-01"} <= cited
    assert "100 per cent" in p["answer"]
    assert p["amendments"][0]["old_text"].startswith("not less than 98")


def test_server_adds_amendment_note_when_model_ignores_circular(conn):
    def reply(msgs):
        src = msgs[-1]["content"]
        spec_label = next(l.split("]")[0][1:] for l in src.splitlines() if "clause 4.12.3" in l and l.startswith("[S"))
        return f"WMM must be compacted to 98 per cent of MDD [{spec_label}]."
    _, p = run_answer(conn, user(conn, "eng.pkg1"), WMM_Q, llm=FakeLLM(reply))
    assert "amended by" in p["answer"] and "100 per cent" in p["answer"]
    assert {"SPEC", "CIR-01"} <= {c["code"] for c in p["citations"].values()}


def test_amendment_not_applied_before_its_effective_date(conn):
    r = retrieval.search(conn, user(conn, "eng.pkg1"), WMM_Q, as_on="2024-06-30")
    assert not any(a.clause == "4.12.3" for a in r.amendments)
    assert all(p.code != "CIR-01" for p in r.passages)
    _, p = run_answer(conn, user(conn, "eng.pkg1"), WMM_Q, as_on="2024-06-30")
    assert "98 per cent" in p["answer"] and "100 per cent" not in p["answer"]


def test_later_circular_on_same_clause_wins(fresh_db, tmp_path):
    """Two circulars amend 4.12.3; the later effective one is the rule in force."""
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    path = str(tmp_path / "cir07.pdf")
    SimpleDocTemplate(path).build([Paragraph(
        'Circular CIR-07. Clause 4.12.3 of the Technical Specification is hereby amended again. In place of '
        '"not less than 100 per cent of the maximum dry density" read "not less than 99 per cent of the maximum dry '
        'density". WMM compaction requirement revised.', getSampleStyleSheet()["BodyText"])])
    with db.session() as c:
        indexer.register_document(c, src_path=path, original_name="cir07.pdf", title="Circular CIR-07: WMM compaction",
                                  doc_type="circular", issue_date="2025-09-01", effective_date="2025-10-01",
                                  amends_code="SPEC", amends_clause="4.12.3", code="CIR-07")
    indexer.drain_queue()
    c = db.connect()
    u = user(c, "eng.pkg1")
    r = retrieval.search(c, u, WMM_Q)
    seq = [a for a in r.amendments if a.clause == "4.12.3"]
    assert [a.circular_code for a in seq] == ["CIR-01", "CIR-07"]          # ordered by effective date
    _, p = run_answer(c, u, WMM_Q)
    assert "99 per cent" in p["answer"].split("\n")[0]                       # latest wins
    # as on a date between the two circulars, CIR-01 is the rule
    _, p2 = run_answer(c, u, WMM_Q, as_on="2025-01-01")
    assert "100 per cent" in p2["answer"].split("\n")[0]
    c.close()
