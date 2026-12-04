"""SQLite storage.  One file holds documents, pages, chunks (with embeddings),
an FTS5 keyword index, chats and feedback.

Why SQLite: the corpus is ~600 pages (a few thousand chunks), so brute-force
cosine over the *already access-filtered* rows takes milliseconds, and FTS5
gives exact keyword/clause matching.  Keeping both in one database means the
access filter is a single SQL WHERE clause used by every search path.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager

from . import config

_state = {"path": config.DB_PATH}
_init_lock = threading.Lock()

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin','engineer','head_office'))
);

CREATE TABLE IF NOT EXISTS user_packages (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    package TEXT NOT NULL,
    PRIMARY KEY (user_id, package)
);

-- One row per uploaded version.  "code" identifies the document family
-- (e.g. SPEC); a corrected upload creates a new version of the same code.
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    issue_date TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    package TEXT NOT NULL DEFAULT 'ALL',
    amends_code TEXT,
    amends_clause TEXT,
    file_path TEXT NOT NULL,
    original_name TEXT,
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','processing','ready','failed','superseded')),
    status_reason TEXT,
    is_current INTEGER NOT NULL DEFAULT 0,
    replaces_id INTEGER REFERENCES documents(id),
    page_count INTEGER,
    ocr_pages INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    uploaded_by INTEGER REFERENCES users(id),
    uploaded_at TEXT NOT NULL DEFAULT (datetime('now')),
    indexed_at TEXT,
    UNIQUE (code, version)
);
CREATE INDEX IF NOT EXISTS ix_documents_current ON documents(is_current, status, package);

CREATE TABLE IF NOT EXISTS pages (
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    width REAL, height REAL,
    ocr INTEGER NOT NULL DEFAULT 0,
    text TEXT,
    PRIMARY KEY (doc_id, page_no)
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    page_end INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('text','table')),
    clause_no TEXT,
    heading TEXT,
    text TEXT NOT NULL,
    table_json TEXT,
    boxes_json TEXT,
    embedding BLOB,
    embed_model TEXT
);
CREATE INDEX IF NOT EXISTS ix_chunks_doc ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS ix_chunks_clause ON chunks(clause_no);

-- Keyword index.  rowid = chunks.id.  Kept in step by the indexer.
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text, heading, clause_no, tokenize = "porter unicode61"
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user','assistant')),
    content TEXT NOT NULL,
    payload_json TEXT,
    standalone_query TEXT,
    as_on TEXT,
    latency_ms INTEGER,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_usd REAL,
    model TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    rating INTEGER NOT NULL CHECK (rating IN (-1, 1)),
    comment TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (message_id, user_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    action TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def set_db_path(path: str) -> None:
    _state["path"] = path


def db_path() -> str:
    return _state["path"]


def connect() -> sqlite3.Connection:
    path = _state["path"]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def session():
    """Connection that commits on success and rolls back on error."""
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with _init_lock:
        conn = connect()
        try:
            conn.executescript(SCHEMA)
            conn.commit()
        finally:
            conn.close()


def audit(conn: sqlite3.Connection, user_id, action: str, detail: str = "") -> None:
    conn.execute("INSERT INTO audit_log(user_id, action, detail) VALUES (?,?,?)", (user_id, action, detail))
