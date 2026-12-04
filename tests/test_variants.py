"""The four assignment variants (A-D) are all implemented; one test group each."""
from app import retrieval
from conftest import FakeLLM, run_answer, user


# A. A question naming a clause returns that clause word for word ------------
def test_A_named_clause_is_pinned_first_and_returned_verbatim(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "What does clause 13.3 say?")
    first = r.passages[0]
    assert first.role == "exact_clause" and first.code == "GCC" and first.clause_no == "13.3"
    _, p = run_answer(conn, u, "What does clause 13.3 say?")
    chunk_text = conn.execute("SELECT text FROM chunks WHERE id=?", (first.chunk_id,)).fetchone()[0]
    assert p["verbatim"][0]["text"] == " ".join(chunk_text.split())
    assert p["verbatim"][0]["text"].startswith("13.3 Variation Procedure. If the Engineer requests a proposal")


def test_A_clause_found_even_when_rankers_miss_it(conn):
    """A question with almost no words in common with the clause: neither BM25
    nor the vector search would rank it, but the clause lookup does."""
    u = user(conn, "eng.pkg1")
    q = "Quote 20.6 please"
    scope, params = retrieval.scope_sql(u, None)
    vec = retrieval.vector_search(conn, scope, params, q, limit=5)
    target = conn.execute("SELECT id FROM chunks WHERE clause_no='20.6'").fetchone()[0]
    assert target not in [i for i, _ in vec]
    r = retrieval.search(conn, u, q)
    assert r.passages[0].chunk_id == target


def test_A_clause_number_shared_by_two_documents_prefers_the_named_one(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "What does clause 6.3 of the quality manual say?")
    assert r.passages[0].code == "QM" and r.passages[0].clause_no == "6.3"


def test_A_quantities_are_not_mistaken_for_clauses(conn):
    from app.textutil import clause_refs
    assert clause_refs("binder content of 4.5 per cent and clause 5.3.1") == ["5.3.1"]


# B. Table questions answered from the right row and column ------------------
def test_B_table_row_and_column_are_selected(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "How often should field density be tested on WMM?")
    t = next(p for p in r.passages if p.kind == "table" and p.matched_rows)
    assert t.matched_rows == [["WMM", "Field dry density", "One test per 500 sq m", "As per Clause 4.12.3 of the Specification"]]
    assert t.matched_column == "Frequency"
    _, p = run_answer(conn, u, "How often should field density be tested on WMM?")
    assert p["table_rows"][0]["rows"][0][2] == "One test per 500 sq m"
    assert "One test per 500 sq m" in p["answer"]


def test_B_other_layer_rows_are_not_used(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "What is the Marshall stability test frequency for DBM?")
    t = next(p for p in r.passages if p.kind == "table" and p.matched_rows)
    assert all(row[0] == "DBM" for row in t.matched_rows)
    assert t.matched_rows[0][1] == "Marshall stability"


# C. "As on" date -------------------------------------------------------------
def test_C_documents_not_yet_in_force_are_excluded(conn):
    u = user(conn, "eng.pkg13")
    r = retrieval.search(conn, u, "temporary diversion at Km 55+800 before the monsoon", as_on="2025-01-01")
    assert all(p.code != "MOM-08" for p in r.passages)          # MoM-08 is dated 2025-04-08
    r2 = retrieval.search(conn, u, "temporary diversion at Km 55+800 before the monsoon", as_on="2025-05-01")
    assert r2.passages[0].code == "MOM-08"


def test_C_amendments_follow_the_as_on_date(conn):
    u = user(conn, "eng.pkg1")
    q = "What is the maximum delay damages?"
    before = retrieval.search(conn, u, q, as_on="2025-02-28")
    after = retrieval.search(conn, u, q, as_on="2025-03-01")
    assert not any(a.circular_code == "CIR-04" for a in before.amendments)
    assert any(a.circular_code == "CIR-04" for a in after.amendments)


# D. Same-rank documents that disagree: show both, do not choose -------------
def test_D_conflict_between_same_rank_documents_is_detected(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "How many traffic marshals are needed at night work sites?")
    assert len(r.conflicts) == 1
    c = r.conflicts[0]
    assert {c.a["value"], c.b["value"]} == {"4", "6"}
    assert c.a["date"] == "2024-03-12" and c.b["date"] == "2024-09-10"


def test_D_answer_shows_both_even_if_model_picks_one(conn):
    def reply(msgs):
        src = msgs[-1]["content"]
        lbl = next(l.split("]")[0][1:] for l in src.splitlines() if l.startswith("[S") and "Meeting No. 05" in l)
        return f"Six traffic marshals are required [{lbl}]."
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "How many traffic marshals are needed at night work sites?",
                      FakeLLM(reply))
    assert "disagree" in p["answer"]
    codes = {c["code"] for c in p["citations"].values()}
    assert {"MOM-01", "MOM-05"} <= codes
    assert p["conflicts"][0]["a"]["date"] == "2024-03-12"


def test_D_no_conflict_when_one_document_amends_the_other(conn):
    r = retrieval.search(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?")
    assert r.conflicts == []


def test_D_prompt_tells_model_not_to_choose(conn):
    llm = FakeLLM(reply=lambda m: "NOT_FOUND")
    run_answer(conn, user(conn, "eng.pkg1"), "How many traffic marshals are needed at night work sites?", llm)
    assert "do not choose" in llm.calls[0][-1]["content"]
