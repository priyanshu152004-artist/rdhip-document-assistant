"""Document replacement, citation checks, no-guessing, follow-ups, streaming."""
import os

from app import db, indexer, retrieval
from app.answer import heuristic_standalone, validate_citations
from conftest import SEED, FakeLLM, run_answer, user

LAND_Q = "How much land is yet to be handed over between Km 31+200 and Km 33?"


def test_replace_document_removes_old_text_from_index(fresh_db):
    c = db.connect()
    u = user(c, "eng.pkg2")
    before = retrieval.search(c, u, LAND_Q)
    assert "1.8 km" in before.passages[0].text
    old_id = before.passages[0].doc_id

    with db.session() as s:
        new_id = indexer.register_document(
            s, src_path=os.path.join(SEED, "corrections", "minutes_mom-03_corrected.pdf"), original_name="corr.pdf",
            title="Minutes of Meeting No. 03 (2024-06-11) - corrected", doc_type="minutes", issue_date="2024-06-11",
            effective_date="2024-06-11", package="PKG-2", code="MOM-03", replace=True)
    # until the new version is indexed, the old one keeps answering
    assert "1.8 km" in retrieval.search(c, u, LAND_Q).passages[0].text
    indexer.drain_queue()

    after = retrieval.search(c, u, LAND_Q)
    assert "2.3 km" in after.passages[0].text and after.passages[0].doc_id == new_id
    assert not any("1.8 km" in p.text for p in after.passages)
    assert c.execute("SELECT COUNT(*) FROM chunks WHERE doc_id=?", (old_id,)).fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM chunks_fts WHERE chunks_fts MATCH '\"1.8\"'").fetchone()[0] == 0
    st = c.execute("SELECT status, is_current FROM documents WHERE id=?", (old_id,)).fetchone()
    assert tuple(st) == ("superseded", 0)
    _, p = run_answer(c, u, LAND_Q)
    assert "2.3 km" in p["answer"] and "1.8" not in p["answer"]
    c.close()


def test_failed_replacement_keeps_old_version(fresh_db, tmp_path):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4 not really a pdf")
    with db.session() as s:
        nid = indexer.register_document(s, src_path=str(bad), original_name="broken.pdf", title="x", doc_type="minutes",
                                        issue_date="2024-06-11", effective_date="2024-06-11", package="PKG-2",
                                        code="MOM-03", replace=True)
    indexer.drain_queue()
    c = db.connect()
    st = c.execute("SELECT status, status_reason FROM documents WHERE id=?", (nid,)).fetchone()
    assert st["status"] == "failed" and st["status_reason"]
    assert "1.8 km" in retrieval.search(c, user(c, "eng.pkg2"), LAND_Q).passages[0].text
    c.close()


def test_invalid_and_invented_citations_are_removed(conn):
    r = retrieval.search(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?")
    for i, p in enumerate(r.passages, 1):
        p.label = f"S{i}"
    text, used, uncited = validate_citations(
        "Compact to 100 per cent [S1][S99]. See also [Technical Specification, page 6]. This is an unsupported claim here.", r)
    assert "[S99]" not in text and "page 6]" not in text
    assert used == ["S1"]
    assert "This is an unsupported claim here." in uncited


def test_answer_without_any_valid_citation_is_not_shown(conn):
    llm = FakeLLM(reply=lambda m: "The compaction is 95 per cent [S42].")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", llm)
    assert "95 per cent" not in str(p)          # the invented answer never reaches the user
    assert p["type"] == "not_found" or "did not give a cited answer" in p["note"]
    _, p2 = run_answer(conn, user(conn, "eng.pkg1"), "What toll rate applies to cars at the toll plaza on PKG-2?", llm)
    assert p2["type"] == "not_found"             # weak match: no fallback, just "not found"


def test_no_answer_in_documents_gives_not_found_and_closest_passages(conn):
    llm = FakeLLM(reply=lambda m: "The warranty is 5 years [S1].")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the warranty period for street lights?", llm)
    assert p["type"] == "not_found"
    assert llm.calls == []          # low coverage: the model is not even asked
    assert len(p["closest"]) >= 1


def test_invented_figure_with_a_real_citation_is_dropped(conn):
    """The model cites a real passage but invents the number: the sentence is removed."""
    def reply(msgs):
        return "WMM must be compacted to 97 per cent of MDD [S1]. Each layer is rolled with a vibratory roller [S1]."
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", FakeLLM(reply))
    assert "97 per cent" not in p["answer"]
    assert any("97 per cent" in d for d in p["dropped_sentences"])


def test_fabricated_answer_to_absent_topic_is_not_shown(conn):
    llm = FakeLLM(reply=lambda m: "The toll rate is Rs 85 per car [S1].")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What toll rate applies to cars at the toll plaza on PKG-2?", llm)
    assert p["type"] == "not_found"


def test_model_saying_not_found_is_respected_when_match_is_weak(conn):
    llm = FakeLLM(reply=lambda m: "NOT_FOUND")
    _, p = run_answer(conn, user(conn, "eng.pkg1"),
                      "Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?", llm)
    assert p["type"] == "not_found" and len(llm.calls) == 1


def test_model_declining_a_strong_match_falls_back_to_the_quoted_passage(conn):
    llm = FakeLLM(reply=lambda m: "NOT_FOUND")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", llm)
    assert p["type"] == "answer" and "100 per cent" in p["answer"]
    assert "did not give a cited answer" in p["note"]


def test_followup_reaches_the_model_as_a_full_question(conn):
    seen = {}
    def reply(msgs):
        seen["q"] = msgs[-1]["content"].split("Question:")[-1]
        return "NOT_FOUND"
    hist = [{"role": "user", "content": "What is the compaction requirement for WMM?",
             "standalone_query": "What is the compaction requirement for WMM?"},
            {"role": "assistant", "content": "..."}]
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "and for DBM?", FakeLLM(reply), history=hist)
    assert seen["q"].strip().startswith("What is the compaction requirement for DBM?")
    assert p["type"] == "answer" and "Marshall density" in p["answer"]


def test_citations_map_to_retrieved_pages_not_model_text(conn):
    def reply(msgs):
        return "WMM is compacted per the amended clause [S1]. The circular changed it [S2]."
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", FakeLLM(reply))
    retrieved = {(x["label"], x["chunk_id"], x["page"]) for x in p["retrieved"]}
    for label, card in p["citations"].items():
        assert (label, card["chunk_id"], card["page"]) in retrieved


def test_followup_is_rewritten_with_conversation():
    assert heuristic_standalone("What is the compaction requirement for WMM?", "and for DBM?") == \
        "What is the compaction requirement for DBM?"
    assert heuristic_standalone("What is the compaction requirement for wet mix macadam?", "what about GSB") == \
        "What is the compaction requirement for GSB?"
    assert heuristic_standalone(None, "and for DBM?") == "and for DBM?"
    assert heuristic_standalone("What is clause 8.7?", "Who pays delay damages to the Employer?") == \
        "Who pays delay damages to the Employer?"


def test_followup_end_to_end(conn):
    u = user(conn, "eng.pkg1")
    hist = [{"role": "user", "content": "What is the compaction requirement for WMM?",
             "standalone_query": "What is the compaction requirement for WMM?"},
            {"role": "assistant", "content": "..."}]
    _, p = run_answer(conn, u, "and for DBM?", history=hist)
    assert p["standalone_query"] == "What is the compaction requirement for DBM?"
    assert any(c["clause"] == "5.3.3" for c in p["citations"].values())
    assert "Marshall density" in p["answer"]


def test_answer_streams_tokens(conn):
    llm = FakeLLM(reply=lambda m: "WMM is compacted to 100 per cent of MDD [S1].")
    events, _ = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", llm)
    assert sum(1 for e in events if e["type"] == "token") > 3


def test_llm_failure_falls_back_to_extractive_answer(conn):
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", FakeLLM(fail=True))
    assert p["type"] == "answer" and "could not be reached" in p["note"]
    assert "100 per cent" in p["answer"]


def test_scanned_page_answer(conn):
    _, p = run_answer(conn, user(conn, "eng.pkg1"),
                      "Which quarry is approved for PKG-3 aggregate and what is its Los Angeles abrasion value?")
    assert p["type"] == "answer"
    assert any(c["code"] == "SCAN-AGG" for c in p["citations"].values())
    assert "Bharatpur" in p["answer"]


def test_hindi_question_is_translated_for_retrieval(conn):
    """Stretch goal: a Hindi question is rewritten to English for search; the
    answer is requested in the user's language."""
    class Translator(FakeLLM):
        def complete(self, messages, max_tokens=300):
            self.calls.append(messages)
            return "What is the compaction requirement for WMM?"
    llm = Translator(reply=lambda m: "WMM को अधिकतम शुष्क घनत्व के 100 प्रतिशत तक संकुचित करना होगा [S1].")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "WMM के लिए संघनन की आवश्यकता क्या है?", llm)
    assert p["standalone_query"] == "What is the compaction requirement for WMM?"
    assert any(c["clause"] == "4.12.3" for c in p["retrieved"])
    assert "same language" in llm.calls[-1][0]["content"]


def test_citation_variants_from_other_models_are_accepted():
    from app.answer import normalize_citations
    assert normalize_citations("Compacted to 100 per cent 【S1】【S3】.") == "Compacted to 100 per cent [S1][S3]."
    assert normalize_citations("See [S1†L2-L4] and [S2, S4].") == "See [S1] and [S2][S4]."
    assert normalize_citations("Rows (S2) and [S1-S3].") == "Rows [S2] and [S1][S2][S3]."
    assert normalize_citations("Plain [S5].") == "Plain [S5]."


def test_answer_with_fullwidth_brackets_is_kept(conn):
    llm = FakeLLM(reply=lambda m: "WMM is compacted with a smooth wheeled vibratory roller of 8 to 10 tonnes 【S1】.")
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "What is the compaction requirement for WMM?", llm)
    assert p["type"] == "answer" and "[S1]" in p["answer"]


def test_greetings_get_a_friendly_reply_not_not_found(conn):
    llm = FakeLLM()
    u = user(conn, "eng.pkg1")
    for msg in ["hi", "Hello!", "hey there", "good morning", "what can you do?", "thanks"]:
        _, p = run_answer(conn, u, msg, llm)
        assert p["type"] == "chat", msg
        assert p["answer"] and p["citations"] == {}
    assert llm.calls == []                     # no model call, no document claims


def test_questions_that_start_with_hi_are_still_answered_from_documents(conn):
    _, p = run_answer(conn, user(conn, "eng.pkg1"), "hi, what is the compaction requirement for WMM?")
    assert p["type"] == "answer" and any(c["code"] == "CIR-01" for c in p["citations"].values())
