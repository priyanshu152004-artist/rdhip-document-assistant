"""Background indexing.

Uploads are stored with status 'queued'.  A worker thread picks them up one
at a time: queued -> processing -> ready | failed (with a reason).  The queue
is the documents table itself, so it survives restarts: at start-up any row
left in 'processing' is put back to 'queued'.

Replacing a document: a corrected upload is a new version of the same code.
While it is indexed, the old version keeps answering.  When indexing
succeeds, ONE transaction removes every chunk of the old version (rows,
keyword index and vectors) and makes the new version current, so there is no
moment at which both, or neither, are searchable.  If it fails, the old
version stays current.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
import traceback

from . import config, db
from .chunker import boxes_json, chunk_pages
from .embedder import get_embedder, to_blob
from .pdf_extract import extract

log = logging.getLogger("indexer")


def _delete_chunks(conn, doc_id: int) -> None:
    ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE doc_id=?", (doc_id,))]
    conn.executemany("DELETE FROM chunks_fts WHERE rowid=?", [(i,) for i in ids])
    conn.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
    conn.execute("DELETE FROM pages WHERE doc_id=?", (doc_id,))


def index_document(doc_id: int) -> None:
    with db.session() as conn:
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if doc is None:
            return
        conn.execute("UPDATE documents SET status='processing', status_reason=NULL WHERE id=?", (doc_id,))

    try:
        if not os.path.exists(doc["file_path"]):
            raise ValueError("uploaded file is missing on the server")
        pages = extract(doc["file_path"])
        if not pages:
            raise ValueError("the PDF has no pages")
        chunks = chunk_pages(pages)
        if not chunks:
            raise ValueError("no text could be extracted, even with OCR")
        emb = get_embedder()
        vectors = emb.embed([c.embed_text(doc["title"]) for c in chunks])

        with db.session() as conn:
            conn.execute("BEGIN IMMEDIATE")
            _delete_chunks(conn, doc_id)   # re-index of the same version
            conn.executemany(
                "INSERT INTO pages(doc_id,page_no,width,height,ocr,text) VALUES (?,?,?,?,?,?)",
                [(doc_id, p.page_no, p.width, p.height, int(p.ocr), p.text) for p in pages])
            for seq, (c, v) in enumerate(zip(chunks, vectors)):
                cur = conn.execute(
                    """INSERT INTO chunks(doc_id,page_no,page_end,seq,kind,clause_no,heading,text,table_json,
                                          boxes_json,embedding,embed_model)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (doc_id, c.page_no, c.page_end, seq, c.kind, c.clause_no, c.heading, c.text,
                     json.dumps(c.table) if c.table else None, boxes_json(c), to_blob(v), emb.name))
                conn.execute("INSERT INTO chunks_fts(rowid,text,heading,clause_no) VALUES (?,?,?,?)",
                             (cur.lastrowid, c.text, f"{doc['title']} {c.heading or ''}", c.clause_no or ""))

            # make this version current and retire the older ones atomically
            old = conn.execute("SELECT id FROM documents WHERE code=? AND id<>? AND is_current=1",
                               (doc["code"], doc_id)).fetchall()
            for o in old:
                _delete_chunks(conn, o["id"])
                conn.execute("UPDATE documents SET is_current=0, status='superseded', "
                             "status_reason=?, chunk_count=0 WHERE id=?",
                             (f"replaced by version {doc['version']}", o["id"]))
            conn.execute(
                """UPDATE documents SET status='ready', status_reason=NULL, is_current=1, page_count=?,
                          ocr_pages=?, chunk_count=?, indexed_at=datetime('now') WHERE id=?""",
                (len(pages), sum(p.ocr for p in pages), len(chunks), doc_id))
        log.info("indexed %s v%s: %d pages, %d chunks", doc["code"], doc["version"], len(pages), len(chunks))
    except Exception as exc:  # record the reason, keep the old version current
        log.error("indexing %s failed: %s\n%s", doc_id, exc, traceback.format_exc())
        with db.session() as conn:
            conn.execute("UPDATE documents SET status='failed', status_reason=? WHERE id=?",
                         (str(exc)[:500], doc_id))


def reembed_if_model_changed() -> None:
    """If the embedding model changed since indexing, re-embed stored chunks."""
    emb = get_embedder()
    with db.session() as conn:
        rows = conn.execute(
            """SELECT c.id, c.text, c.heading, d.title FROM chunks c JOIN documents d ON d.id=c.doc_id
               WHERE c.embed_model IS NULL OR c.embed_model<>?""", (emb.name,)).fetchall()
        if not rows:
            return
        log.info("re-embedding %d chunks with %s", len(rows), emb.name)
        for i in range(0, len(rows), 128):
            part = rows[i:i + 128]
            vecs = emb.embed([f"{r['title']}. {r['heading'] or ''}".strip() + "\n" + r["text"] for r in part])
            conn.executemany("UPDATE chunks SET embedding=?, embed_model=? WHERE id=?",
                             [(to_blob(v), emb.name, r["id"]) for r, v in zip(part, vecs)])


# ---------------------------------------------------------------- worker ----
class Worker:
    def __init__(self):
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        with db.session() as conn:
            conn.execute("UPDATE documents SET status='queued' WHERE status='processing'")
        self._thread = threading.Thread(target=self._run, name="indexer", daemon=True)
        self._thread.start()

    def wake(self):
        self._wake.set()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _next(self):
        with db.session() as conn:
            r = conn.execute("SELECT id FROM documents WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
            return r["id"] if r else None

    def _run(self):
        try:
            reembed_if_model_changed()
        except Exception:
            log.exception("re-embedding failed")
        while not self._stop.is_set():
            doc_id = self._next()
            if doc_id is None:
                self._wake.wait(2.0)
                self._wake.clear()
                continue
            index_document(doc_id)


worker = Worker()


def drain_queue() -> None:
    """Index everything queued, synchronously (used by tests and scripts)."""
    while True:
        r = worker._next()
        if r is None:
            return
        index_document(r)


# ----------------------------------------------------------------- upload ----
def register_document(conn, *, src_path: str, original_name: str, title: str, doc_type: str,
                      issue_date: str, effective_date: str, package: str = "ALL",
                      amends_code: str | None = None, amends_clause: str | None = None,
                      code: str | None = None, replace: bool = False, uploaded_by: int | None = None,
                      copy: bool = True) -> int:
    """Store the file and queue it.  If `replace` and a document with `code`
    exists, the upload becomes the next version of that document."""
    import re
    import uuid

    package = (package or "ALL").strip().upper()
    code = (code or re.sub(r"[^A-Z0-9]+", "-", title.upper()).strip("-")[:40]).strip().upper()
    existing = conn.execute("SELECT MAX(version) v FROM documents WHERE code=?", (code,)).fetchone()["v"]
    if existing and not replace:
        raise ValueError(f"a document with code {code} already exists; tick 'replace' to upload a corrected version")
    if replace and not existing:
        raise ValueError(f"there is no document with code {code} to replace")
    version = (existing or 0) + 1
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    dest = os.path.join(config.UPLOAD_DIR, f"{code}_v{version}_{uuid.uuid4().hex[:8]}.pdf")
    if copy:
        shutil.copyfile(src_path, dest)
    else:
        shutil.move(src_path, dest)
    prev = conn.execute("SELECT id FROM documents WHERE code=? AND is_current=1", (code,)).fetchone()
    cur = conn.execute(
        """INSERT INTO documents(code,version,title,doc_type,issue_date,effective_date,package,amends_code,
                                 amends_clause,file_path,original_name,status,uploaded_by,replaces_id)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,'queued',?,?)""",
        (code, version, title, doc_type, issue_date, effective_date, package,
         (amends_code or None) and amends_code.strip().upper(), (amends_clause or None) and amends_clause.strip(),
         dest, original_name, uploaded_by, prev["id"] if prev else None))
    db.audit(conn, uploaded_by, "upload", f"{code} v{version} ({original_name})")
    return cur.lastrowid


def seed(seed_dir: str | None = None) -> int:
    """Create demo users and queue the sample corpus if the database is empty."""
    from .auth import hash_password
    seed_dir = seed_dir or config.SEED_DIR
    with db.session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            users = [
                ("admin", "Admin (document controller)", "admin123", "admin", []),
                ("eng.pkg1", "Engineer - PKG-1", "pkg1pass", "engineer", ["PKG-1"]),
                ("eng.pkg2", "Engineer - PKG-2", "pkg2pass", "engineer", ["PKG-2"]),
                ("eng.pkg13", "Engineer - PKG-1 and PKG-3", "pkg13pass", "engineer", ["PKG-1", "PKG-3"]),
                ("ho", "Head Office", "hopass", "head_office", []),
            ]
            for u, name, pw, role, pkgs in users:
                uid = conn.execute("INSERT INTO users(username,display_name,password_hash,role) VALUES (?,?,?,?)",
                                   (u, name, hash_password(pw), role)).lastrowid
                conn.executemany("INSERT INTO user_packages(user_id,package) VALUES (?,?)", [(uid, p) for p in pkgs])
        if conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]:
            return 0
        manifest_path = os.path.join(seed_dir, "manifest.json")
        if not os.path.exists(manifest_path):
            return 0
        with open(manifest_path) as f:
            manifest = json.load(f)
        n = 0
        for m in manifest:
            register_document(conn, src_path=os.path.join(seed_dir, "docs", m["file"]), original_name=m["file"],
                              title=m["title"], doc_type=m["doc_type"], issue_date=m["issue_date"],
                              effective_date=m["effective_date"], package=m["package"],
                              amends_code=m.get("amends_code"), amends_clause=m.get("amends_clause"), code=m["code"])
            n += 1
        return n
