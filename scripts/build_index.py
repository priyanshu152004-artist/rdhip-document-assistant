"""Build the sample-corpus index ahead of time (used by the Dockerfile).

    python scripts/build_index.py /app/prebuilt

Writes <dir>/rag.db with every sample PDF already extracted, OCRed, chunked
and embedded, and keeps the PDFs in <dir>/uploads. At start-up the app copies
rag.db into DATA_DIR if no database exists there yet, so a host with a
throw-away disk (Render free plan) is ready in seconds instead of re-running
OCR on every start.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import config, db, indexer  # noqa: E402


def main(out_dir: str) -> None:
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "rag.db")
    if os.path.exists(path):
        os.remove(path)
    config.UPLOAD_DIR = os.path.join(out_dir, "uploads")
    db.set_db_path(path)
    db.init_db()
    n = indexer.seed(os.path.join(ROOT, "seed"))
    indexer.drain_queue()
    conn = db.connect()
    counts = dict(conn.execute("SELECT status, COUNT(*) FROM documents GROUP BY status").fetchall())
    chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.execute("PRAGMA journal_mode=DELETE")       # one self-contained file
    conn.close()
    print(f"prebuilt index: {n} documents {counts}, {chunks} chunks -> {path}")
    if counts.get("failed"):
        sys.exit("some documents failed to index")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "prebuilt"))
