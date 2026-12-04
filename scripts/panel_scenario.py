"""Run the panel's test scenario against a running server and print PASS/FAIL.

    python scripts/panel_scenario.py                    # http://localhost:8000
    python scripts/panel_scenario.py --url http://host:8000

Checks, in order:
 1. a question answered only by a circular that amends a specification clause
 2. a question answered only by minutes restricted to another package
 3. a question with no answer in the documents
 4. a question answered from a scanned page (OCR)
 5. a question answered from a table
 6. replace a document with a corrected version, then ask about the changed text
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results: list[tuple[str, bool, str]] = []


def login(url, u, p):
    r = requests.post(url + "/api/login", json={"username": u, "password": p}, timeout=30)
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["token"]}


def ask(url, h, q):
    r = requests.post(url + "/api/chat", headers=h, json={"message": q}, stream=True, timeout=180)
    r.raise_for_status()
    final = None
    for line in r.iter_lines(decode_unicode=True):
        if line and line.startswith("data:"):
            ev = json.loads(line[5:])
            if ev["type"] == "final":
                final = ev["payload"]
            elif ev["type"] == "error":
                raise RuntimeError(ev["error"])
    return final


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  - {detail}" if detail else ""))


def codes(p):
    return {c["code"] for c in p.get("citations", {}).values()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--skip-replace", action="store_true", help="do not upload the corrected MoM-03")
    args = ap.parse_args()
    url = args.url.rstrip("/")

    h = {}
    for _ in range(120):
        try:
            h = requests.get(url + "/api/health", timeout=5).json()
            if h["documents"].get("ready", 0) >= 26 and not h["documents"].get("queued") and not h["documents"].get("processing"):
                break
        except Exception:
            pass
        time.sleep(1)
    print("server:", url, h)

    pkg1 = login(url, "eng.pkg1", "pkg1pass")
    pkg2 = login(url, "eng.pkg2", "pkg2pass")

    p = ask(url, pkg1, "What is the compaction requirement for WMM?")
    check("1. Amended spec clause: answer cites clause AND circular, states new value",
          p["type"] == "answer" and {"SPEC", "CIR-01"} <= codes(p) and "100" in p["answer"] and p.get("amendments"),
          p["answer"][:160].replace("\n", " "))

    q2 = "Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?"
    p_other = ask(url, pkg1, q2)
    p_owner = ask(url, pkg2, q2)
    leak = "MOM-07" in json.dumps(p_other) or "40 per cent" in json.dumps(p_other)
    check("2a. Restricted minutes never reach an engineer of another package", not leak,
          f"eng.pkg1 got: {p_other['type']}, cited {sorted(codes(p_other))}")
    check("2b. Engineer of the owning package gets the answer from those minutes", "MOM-07" in codes(p_owner),
          p_owner.get("answer", "")[:120].replace("\n", " "))

    p = ask(url, pkg1, "What is the warranty period for street lights?")
    check("3. No answer in documents -> 'not found' with closest passages",
          p["type"] == "not_found" and p.get("closest") is not None)

    p = ask(url, pkg1, "Which quarry is approved for PKG-3 aggregate and what is its Los Angeles abrasion value?")
    check("4. Answer from a scanned (OCR) page", "SCAN-AGG" in codes(p) and "Bharatpur" in p.get("answer", ""),
          p.get("answer", "")[:120].replace("\n", " "))

    p = ask(url, pkg1, "How often should field density be tested on WMM?")
    check("5. Answer from the right table row", bool(p.get("table_rows")) and "500 sq m" in json.dumps(p.get("table_rows")),
          json.dumps(p.get("table_rows", [{}])[0].get("rows", ""))[:120])

    if not args.skip_replace:
        admin = login(url, "admin", "admin123")
        q6 = "How much land is yet to be handed over between Km 31+200 and Km 33?"
        before = ask(url, pkg2, q6)
        with open(os.path.join(ROOT, "seed", "corrections", "minutes_mom-03_corrected.pdf"), "rb") as f:
            r = requests.post(url + "/api/documents", headers=admin, files={"file": ("mom03_corrected.pdf", f, "application/pdf")},
                              data={"title": "Minutes of Meeting No. 03 (2024-06-11) - corrected", "doc_type": "minutes",
                                    "issue_date": "2024-06-11", "package": "PKG-2", "code": "MOM-03", "replace": "1"})
        if r.status_code != 201:
            check("6. Replace document", False, r.text)
        else:
            new_id = r.json()["id"]
            for _ in range(120):
                d = next(x for x in requests.get(url + "/api/documents", headers=admin).json() if x["id"] == new_id)
                if d["status"] in ("ready", "failed"):
                    break
                time.sleep(1)
            after = ask(url, pkg2, q6)
            check("6. After replacement the answer uses only the corrected text",
                  "1.8 km" in before.get("answer", "") and "2.3 km" in after.get("answer", "") and "1.8 km" not in json.dumps(after),
                  f"before: {before.get('answer', '')[:60]!r}  after: {after.get('answer', '')[:60]!r}")

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
