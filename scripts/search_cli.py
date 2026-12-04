"""Developer tool: index the sample corpus into /tmp and print what retrieval
returns for questions read from stdin, one per line as  user|question|as_on

    printf 'eng.pkg1|What is the compaction requirement for WMM?|\n' | python scripts/search_cli.py --fresh
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("EMBEDDER", "hashing")
from app import config, db, indexer
from app.auth import load_user
from app import retrieval
path = "/tmp/try.db"
if "--fresh" in sys.argv and os.path.exists(path): os.remove(path)
db.set_db_path(path); config.UPLOAD_DIR = "/tmp/try_uploads"
db.init_db(); t=time.time(); indexer.seed(); indexer.drain_queue(); print("indexed in", round(time.time()-t,1),"s")
users = {u: None for u in []}
conn = db.connect()
def uid(name): return conn.execute("select id from users where username=?", (name,)).fetchone()[0]
for uname, q, as_on in [l.split("|") for l in sys.stdin.read().strip().splitlines()]:
    u = load_user(uid(uname))
    r = retrieval.search(conn, u, q, as_on or None)
    print(f"\n## [{uname}] {q} (as_on={r.as_on}) cov={r.coverage:.2f} docs={r.allowed_doc_count}")
    for p in r.passages[:8]:
        extra = f" rows={p.matched_rows} col={p.matched_column}" if p.matched_rows else ""
        print(f"  {p.role[:6]} {p.code:<13} p{p.page_no} cl={p.clause_no} {p.score:.3f} :: {p.text[:70]!r}{extra}")
    for a in r.amendments: print("  AMEND", a.target_code, a.clause, a.circular_code, a.old_text, "->", a.new_text)
    for c in r.conflicts: print("  CONFLICT", c.topic, c.a["doc_title"], c.a["value"], "|", c.b["doc_title"], c.b["value"])
