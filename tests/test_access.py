"""Access control is applied inside the search, before anything reaches the model."""
import numpy as np

from app import retrieval
from app.embedder import get_embedder
from conftest import FakeLLM, doc_id, run_answer, user

FLY_ASH_Q = "Is the contractor permitted to use fly ash from Tandwa in the embankment between Km 22 and Km 25?"


def restricted_chunk_ids(conn, code):
    return {r[0] for r in conn.execute("SELECT c.id FROM chunks c JOIN documents d ON d.id=c.doc_id "
                                       "WHERE d.code=? AND d.is_current=1", (code,))}


def test_engineer_of_other_package_never_gets_restricted_minutes(conn):
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, FLY_ASH_Q)
    assert all(p.code != "MOM-07" for p in r.passages)
    assert all(p.package in ("ALL", "PKG-1") for p in r.passages)


def test_owner_package_and_head_office_do_get_it(conn):
    for name in ("eng.pkg2", "ho"):
        r = retrieval.search(conn, user(conn, name), FLY_ASH_Q)
        assert r.passages[0].code == "MOM-07", name


def test_filter_is_inside_both_search_paths(conn):
    """Call the low-level keyword and vector searches directly: the restricted
    chunks are not even candidates."""
    u = user(conn, "eng.pkg1")
    bad = restricted_chunk_ids(conn, "MOM-07")
    scope, params = retrieval.scope_sql(u, None)
    kw = retrieval.keyword_search(conn, scope, params, FLY_ASH_Q, limit=500)
    vec = retrieval.vector_search(conn, scope, params, FLY_ASH_Q, limit=500)
    assert kw and vec
    assert not ({i for i, _ in kw} | {i for i, _ in vec}) & bad
    # and without the filter they would have been found (the test is meaningful)
    ho_scope, ho_params = retrieval.scope_sql(user(conn, "ho"), None)
    assert {i for i, _ in retrieval.keyword_search(conn, ho_scope, ho_params, FLY_ASH_Q, 500)} & bad


def test_restricted_text_never_reaches_the_model(conn):
    llm = FakeLLM(reply=lambda m: "NOT_FOUND")
    _, payload = run_answer(conn, user(conn, "eng.pkg1"), FLY_ASH_Q, llm)
    prompt = "\n".join(msg["content"] for call in llm.calls for msg in call)
    secret = "maximum blend of 40 per cent"          # text that exists only in the PKG-2 minutes
    assert secret not in prompt and "Meeting No. 07" not in prompt
    assert secret not in str(payload) and "MOM-07" not in str(payload)


def test_clause_lookup_and_amendment_expansion_respect_scope(conn):
    """Side paths (exact clause, amendment pull-in) use the same filter."""
    u = user(conn, "eng.pkg1")
    r = retrieval.search(conn, u, "What does Item 1 of the minutes say about fly ash 22+000?")
    assert all(p.code != "MOM-07" for p in r.passages)


def test_document_and_chunk_endpoints_hide_other_packages(conn):
    u1, u2 = user(conn, "eng.pkg1"), user(conn, "eng.pkg2")
    cid = next(iter(restricted_chunk_ids(conn, "MOM-07")))
    assert retrieval.chunk_for_user(conn, u1, cid) is None
    assert retrieval.chunk_for_user(conn, u2, cid) is not None
    assert not retrieval.can_see_package(u1, "PKG-2")
    assert retrieval.can_see_package(u1, "ALL")


def test_engineer_with_two_packages_sees_both(conn):
    u = user(conn, "eng.pkg13")
    r = retrieval.search(conn, u, "temporary diversion at Km 55+800 before the monsoon")
    assert r.passages[0].code == "MOM-08"            # PKG-3 minutes
    assert all(p.package in ("ALL", "PKG-1", "PKG-3") for p in r.passages)
