import os
import shutil
import sqlite3
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EMBEDDER", "hashing")

from app import config, db, indexer  # noqa: E402
from app.auth import load_user  # noqa: E402
from app.embedder import HashingEmbedder, set_embedder  # noqa: E402

SEED = os.path.join(ROOT, "seed")


def _ensure_corpus():
    if not os.path.exists(os.path.join(SEED, "manifest.json")):
        import subprocess
        subprocess.check_call([sys.executable, os.path.join(SEED, "generate_corpus.py")])


@pytest.fixture(scope="session")
def indexed_db(tmp_path_factory):
    """The whole sample corpus indexed once (OCR included)."""
    _ensure_corpus()
    set_embedder(HashingEmbedder())
    base = tmp_path_factory.mktemp("rag")
    config.UPLOAD_DIR = str(base / "uploads")
    path = str(base / "rag.db")
    db.set_db_path(path)
    db.init_db()
    indexer.seed(SEED)
    indexer.drain_queue()
    return path


@pytest.fixture()
def conn(indexed_db):
    db.set_db_path(indexed_db)
    c = db.connect()
    yield c
    c.close()


@pytest.fixture()
def fresh_db(indexed_db, tmp_path):
    """A private copy of the indexed database for tests that change data."""
    src = sqlite3.connect(indexed_db)
    path = str(tmp_path / "copy.db")
    dst = sqlite3.connect(path)
    src.backup(dst)
    src.close(); dst.close()
    db.set_db_path(path)
    yield path
    db.set_db_path(indexed_db)


def user(conn, username):
    uid = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()[0]
    return load_user(uid)


def doc_id(conn, code):
    return conn.execute("SELECT id FROM documents WHERE code=? AND is_current=1", (code,)).fetchone()[0]


class FakeLLM:
    """Records every prompt; replies with a scripted function of the prompt."""
    name = "fake-llm"

    def __init__(self, reply=None, fail=False):
        self.reply = reply or (lambda msgs: "NOT_FOUND")
        self.fail = fail
        self.calls = []
        self.last_usage = {"prompt_tokens": 100, "completion_tokens": 20}

    def stream(self, messages, max_tokens=900):
        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("connection refused")
        text = self.reply(messages)
        for i in range(0, len(text), 7):
            yield text[i:i + 7]

    def complete(self, messages, max_tokens=300):
        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("connection refused")
        return messages[-1]["content"].split("Last message:")[-1].strip()


def run_answer(conn, u, message, llm=None, history=None, as_on=None):
    from app.answer import answer_question
    events = list(answer_question(conn, u, message, history or [], as_on, llm))
    return events, events[-1]["payload"]
