"""Evaluation: for each question with an expected (document, page), report
* retrieval hit@5 - the expected page is among the top 5 retrieved passages
* citation hit    - the final answer cites the expected page
and for questions without an answer in the documents, whether the bot said
"not found"; for restricted questions, that the restricted document is never cited.

Usage:
    python eval/run_eval.py                 # indexes the sample corpus into a temp DB
    python eval/run_eval.py --db data/rag.db   # use an existing database
The LLM and embedder come from the environment (.env), exactly as in the app.
Writes eval/results.md and eval/results.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import config, db, indexer  # noqa: E402
from app.answer import answer_question  # noqa: E402
from app.auth import load_user  # noqa: E402
from app.embedder import get_embedder  # noqa: E402
from app.llm import get_llm  # noqa: E402
from app.retrieval import search  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", help="existing database (default: fresh temp index of seed/)")
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()

    if args.db:
        db.set_db_path(args.db)
    else:
        tmp = tempfile.mkdtemp()
        config.UPLOAD_DIR = os.path.join(tmp, "uploads")
        db.set_db_path(os.path.join(tmp, "eval.db"))
        db.init_db()
        indexer.seed(os.path.join(ROOT, "seed"))
        indexer.drain_queue()

    with open(os.path.join(ROOT, "eval", "questions.json")) as f:
        questions = json.load(f)
    conn = db.connect()
    llm = get_llm()
    rows, t0 = [], time.time()
    for q in questions:
        uid = conn.execute("SELECT id FROM users WHERE username=?", (q["user"],)).fetchone()[0]
        user = load_user(uid)
        res = search(conn, user, q["question"])
        top = [(p.code, p.page_no) for p in res.passages[: args.k]]
        payload = None
        for ev in answer_question(conn, user, q["question"], [], None, llm):
            if ev["type"] == "final":
                payload = ev["payload"]
        cited = [(c["code"], c["page"]) for c in payload["citations"].values()]
        row = {"id": q["id"], "category": q["category"], "question": q["question"], "user": q["user"],
               "type": payload["type"], "top5": top, "cited": cited, "latency_ms": payload["latency_ms"]}
        if q.get("expect"):
            exp = tuple(q["expect"])
            row["expected"] = exp
            row["hit_at_k"] = exp in top
            row["cited_expected"] = exp in cited
        else:
            row["expected"] = None
            if q.get("must_not_cite"):
                row["restricted_ok"] = all(c != q["must_not_cite"] for c, _ in cited + top)
            else:
                row["not_found_ok"] = payload["type"] == "not_found"
        rows.append(row)

    answerable = [r for r in rows if r["expected"]]
    hit = sum(r["hit_at_k"] for r in answerable)
    cit = sum(r["cited_expected"] for r in answerable)
    nf = [r for r in rows if "not_found_ok" in r]
    rs = [r for r in rows if "restricted_ok" in r]
    summary = {
        "questions": len(rows), "answerable": len(answerable),
        f"retrieval_hit_at_{args.k}": round(hit / len(answerable), 3),
        "answer_cites_expected_page": round(cit / len(answerable), 3),
        "no_answer_correct": f"{sum(r['not_found_ok'] for r in nf)}/{len(nf)}",
        "restricted_never_cited": f"{sum(r['restricted_ok'] for r in rs)}/{len(rs)}",
        "llm": llm.name if llm else "none (extractive answers)", "embedder": get_embedder().name,
        "avg_latency_ms": int(sum(r["latency_ms"] for r in rows) / len(rows)),
        "run_seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(ROOT, "eval", "results.json"), "w") as f:
        json.dump({"summary": summary, "rows": rows}, f, indent=2)

    md = ["# Evaluation results", "",
          f"LLM: **{summary['llm']}** · Embeddings: **{summary['embedder']}** · {summary['questions']} questions", "",
          "| Metric | Value |", "|---|---|",
          f"| Expected page in top {args.k} retrieved passages | **{hit}/{len(answerable)} ({hit / len(answerable):.0%})** |",
          f"| Answer cites the expected page | **{cit}/{len(answerable)} ({cit / len(answerable):.0%})** |",
          f"| \"Not found\" when the documents have no answer | {summary['no_answer_correct']} |",
          f"| Restricted document never retrieved or cited | {summary['restricted_never_cited']} |",
          f"| Average time per answer | {summary['avg_latency_ms']} ms |", "",
          "| # | Category | Question | Expected | Top 5 hit | Cited |", "|---|---|---|---|---|---|"]
    for r in rows:
        if r["expected"]:
            md.append(f"| {r['id']} | {r['category']} | {r['question']} | {r['expected'][0]} p.{r['expected'][1]} | "
                      f"{'✅' if r['hit_at_k'] else '❌'} | {'✅' if r['cited_expected'] else '❌'} |")
        else:
            ok = r.get("not_found_ok", r.get("restricted_ok"))
            md.append(f"| {r['id']} | {r['category']} | {r['question']} | (no answer / restricted) | – | {'✅' if ok else '❌'} |")
    with open(os.path.join(ROOT, "eval", "results.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print(json.dumps(summary, indent=2))
    for r in answerable:
        if not (r["hit_at_k"] and r["cited_expected"]):
            print("MISS", r["id"], r["question"], "| top5:", r["top5"], "| cited:", r["cited"], "|", r["type"])


if __name__ == "__main__":
    main()
