"""HTTP API and static web UI (Starlette + Uvicorn)."""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import logging
import os
import re
import tempfile

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import auth, config, db, indexer
from .answer import answer_question
from .embedder import get_embedder
from .llm import get_llm
from .retrieval import can_see_package, chunk_for_user, scope_sql

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")
STATIC = os.path.join(os.path.dirname(__file__), "static")
DOC_TYPES = ["contract", "specification", "quality_manual", "circular", "minutes", "letter", "plan", "register", "other"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class HTTPError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


def err(status, message):
    return JSONResponse({"error": message}, status_code=status)


def current_user(request: Request) -> auth.User:
    h = request.headers.get("authorization", "")
    token = h[7:] if h.lower().startswith("bearer ") else request.query_params.get("token", "")
    user = auth.user_from_token(token) if token else None
    if not user:
        raise HTTPError(401, "please log in")
    return user


def require_admin(user: auth.User):
    if user.role != "admin":
        raise HTTPError(403, "admin only")


def endpoint(fn):
    async def wrapper(request: Request):
        try:
            return await fn(request)
        except HTTPError as e:
            return err(e.status, e.message)
        except ValueError as e:
            return err(400, str(e))
    return wrapper


def _valid_date(s: str | None, name: str, required=True) -> str | None:
    if not s:
        if required:
            raise ValueError(f"{name} is required (YYYY-MM-DD)")
        return None
    if not DATE_RE.match(s):
        raise ValueError(f"{name} must be YYYY-MM-DD")
    dt.date.fromisoformat(s)
    return s


# ------------------------------------------------------------------- auth ---
@endpoint
async def login(request: Request):
    body = await request.json()
    res = auth.login(str(body.get("username", "")), str(body.get("password", "")))
    if not res:
        return err(401, "wrong username or password")
    token, user = res
    return JSONResponse({"token": token, "user": user.to_dict()})


@endpoint
async def me(request: Request):
    user = current_user(request)
    llm = get_llm()
    return JSONResponse({"user": user.to_dict(), "llm": llm.name if llm else None,
                         "embedder": get_embedder().name,
                         "today": dt.date.today().isoformat()})


async def demo_users(request: Request):
    if not config.DEV_MODE:
        return JSONResponse([])
    return JSONResponse([
        {"username": "eng.pkg1", "password": "pkg1pass", "role": "Engineer, PKG-1"},
        {"username": "eng.pkg2", "password": "pkg2pass", "role": "Engineer, PKG-2"},
        {"username": "eng.pkg13", "password": "pkg13pass", "role": "Engineer, PKG-1 and PKG-3"},
        {"username": "ho", "password": "hopass", "role": "Head office (all documents)"},
        {"username": "admin", "password": "admin123", "role": "Admin (uploads, feedback, metrics)"},
    ])


# -------------------------------------------------------------- documents ---
def _doc_row(r) -> dict:
    d = dict(r)
    d.pop("file_path", None)
    return d


@endpoint
async def list_documents(request: Request):
    user = current_user(request)
    with db.session() as conn:
        if user.role == "admin":
            rows = conn.execute("SELECT * FROM documents ORDER BY code, version DESC").fetchall()
        else:
            scope, params = scope_sql(user, "9999-12-31")
            rows = conn.execute(f"SELECT * FROM documents d WHERE {scope} ORDER BY doc_type, code", params).fetchall()
    return JSONResponse([_doc_row(r) for r in rows])


@endpoint
async def upload_document(request: Request):
    user = current_user(request)
    require_admin(user)
    form = await request.form()
    up = form.get("file")
    if up is None or not hasattr(up, "read"):
        raise ValueError("choose a PDF file")
    data = await up.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("the file is not a PDF")
    if len(data) > 60 * 1024 * 1024:
        raise ValueError("the file is larger than 60 MB")
    doc_type = form.get("doc_type", "other")
    if doc_type not in DOC_TYPES:
        raise ValueError(f"document type must be one of {', '.join(DOC_TYPES)}")
    title = (form.get("title") or "").strip() or os.path.splitext(up.filename or "document")[0]
    issue = _valid_date(form.get("issue_date"), "date of issue")
    eff = _valid_date(form.get("effective_date") or issue, "effective date")
    amends_code = (form.get("amends_code") or "").strip() or None
    amends_clause = (form.get("amends_clause") or "").strip() or None
    if doc_type == "circular" and not (amends_code and amends_clause):
        raise ValueError("a circular needs the document and clause it amends")
    replace = str(form.get("replace", "")).lower() in ("1", "true", "on", "yes")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        with db.session() as conn:
            if amends_code and not conn.execute("SELECT 1 FROM documents WHERE code=?", (amends_code.upper(),)).fetchone():
                raise ValueError(f"no document with code {amends_code} to amend")
            doc_id = indexer.register_document(
                conn, src_path=tmp_path, original_name=up.filename, title=title, doc_type=doc_type,
                issue_date=issue, effective_date=eff, package=form.get("package") or "ALL",
                amends_code=amends_code, amends_clause=amends_clause, code=form.get("code") or None,
                replace=replace, uploaded_by=user.id, copy=False)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    indexer.worker.wake()
    return JSONResponse({"id": doc_id, "status": "queued"}, status_code=201)


@endpoint
async def reindex_document(request: Request):
    user = current_user(request)
    require_admin(user)
    doc_id = int(request.path_params["doc_id"])
    with db.session() as conn:
        r = conn.execute("SELECT status FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not r:
            raise HTTPError(404, "no such document")
        if r["status"] == "superseded":
            raise ValueError("a superseded version cannot be re-indexed")
        conn.execute("UPDATE documents SET status='queued', status_reason=NULL WHERE id=?", (doc_id,))
        db.audit(conn, user.id, "reindex", str(doc_id))
    indexer.worker.wake()
    return JSONResponse({"id": doc_id, "status": "queued"})


@endpoint
async def document_file(request: Request):
    user = current_user(request)
    doc_id = int(request.path_params["doc_id"])
    with db.session() as conn:
        r = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not r or not can_see_package(user, r["package"]):
        raise HTTPError(404, "document not found")       # 404, not 403: do not confirm it exists
    return FileResponse(r["file_path"], media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{r["code"]}_v{r["version"]}.pdf"',
                                 "Cache-Control": "private, no-store"})


@endpoint
async def chunk_detail(request: Request):
    user = current_user(request)
    with db.session() as conn:
        r = chunk_for_user(conn, user, int(request.path_params["chunk_id"]))
    if not r:
        raise HTTPError(404, "passage not found")
    return JSONResponse({"id": r["id"], "doc_id": r["doc_id"], "page": r["page_no"], "page_end": r["page_end"],
                         "boxes": json.loads(r["boxes_json"] or "[]"), "text": r["text"], "title": r["title"]})


# ------------------------------------------------------------------- chat ---
@endpoint
async def list_conversations(request: Request):
    user = current_user(request)
    with db.session() as conn:
        rows = conn.execute("SELECT * FROM conversations WHERE user_id=? ORDER BY id DESC LIMIT 50", (user.id,)).fetchall()
    return JSONResponse([dict(r) for r in rows])


def _own_conversation(conn, user, conv_id):
    r = conn.execute("SELECT * FROM conversations WHERE id=? AND user_id=?", (conv_id, user.id)).fetchone()
    if not r:
        raise HTTPError(404, "conversation not found")
    return r


@endpoint
async def conversation_messages(request: Request):
    user = current_user(request)
    cid = int(request.path_params["conv_id"])
    with db.session() as conn:
        _own_conversation(conn, user, cid)
        rows = conn.execute("""SELECT m.*, f.rating, f.comment FROM messages m
                               LEFT JOIN feedback f ON f.message_id=m.id AND f.user_id=?
                               WHERE conversation_id=? ORDER BY m.id""", (user.id, cid)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["payload"] = json.loads(d.pop("payload_json") or "null")
        out.append(d)
    return JSONResponse(out)


@endpoint
async def delete_conversation(request: Request):
    """Delete one of the user's own chats, with its messages and their feedback."""
    user = current_user(request)
    cid = int(request.path_params["conv_id"])
    with db.session() as conn:
        _own_conversation(conn, user, cid)          # 404 if it is not this user's chat
        n = conn.execute("SELECT COUNT(*) FROM messages WHERE conversation_id=?", (cid,)).fetchone()[0]
        conn.execute("DELETE FROM feedback WHERE message_id IN (SELECT id FROM messages WHERE conversation_id=?)", (cid,))
        conn.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        conn.execute("DELETE FROM conversations WHERE id=?", (cid,))
        db.audit(conn, user.id, "delete_conversation", f"{cid} ({n} messages)")
    return JSONResponse({"ok": True, "deleted": cid})


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@endpoint
async def chat(request: Request):
    user = current_user(request)
    body = await request.json()
    message = str(body.get("message", "")).strip()
    if not message:
        raise ValueError("type a question")
    if len(message) > 2000:
        raise ValueError("the question is too long (2000 characters at most)")
    as_on = _valid_date(body.get("as_on") or None, "as-on date", required=False)
    conv_id = body.get("conversation_id")
    with db.session() as conn:
        if conv_id:
            _own_conversation(conn, user, int(conv_id))
        else:
            conv_id = conn.execute("INSERT INTO conversations(user_id,title) VALUES (?,?)",
                                   (user.id, message[:80])).lastrowid
        hist_rows = conn.execute("SELECT role, content, standalone_query FROM messages WHERE conversation_id=? "
                                 "ORDER BY id DESC LIMIT 8", (conv_id,)).fetchall()
        history = [dict(r) for r in reversed(hist_rows)]
        user_msg_id = conn.execute("INSERT INTO messages(conversation_id,role,content,as_on) VALUES (?,?,?,?)",
                                   (conv_id, "user", message, as_on)).lastrowid

    def run():
        yield sse({"type": "start", "conversation_id": conv_id, "user_message_id": user_msg_id})
        conn = db.connect()
        try:
            llm = get_llm()
            final = None
            for ev in answer_question(conn, user, message, history, as_on, llm):
                if ev["type"] == "final":
                    final = ev["payload"]
                else:
                    yield sse(ev)
            content = final["answer"] if final["type"] in ("answer", "chat") else "Not found in the documents."
            with db.session() as c2:
                c2.execute("UPDATE messages SET standalone_query=? WHERE id=?", (final["standalone_query"], user_msg_id))
                mid = c2.execute(
                    """INSERT INTO messages(conversation_id,role,content,payload_json,as_on,latency_ms,prompt_tokens,
                                            completion_tokens,cost_usd,model) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (conv_id, "assistant", content, json.dumps(final), as_on, final["latency_ms"],
                     final["usage"]["prompt_tokens"], final["usage"]["completion_tokens"], final["cost_usd"],
                     final["model"])).lastrowid
            final["message_id"] = mid
            yield sse({"type": "final", "payload": final})
        except Exception as exc:
            log.exception("chat failed")
            yield sse({"type": "error", "error": f"Something went wrong while answering: {exc}"})
        finally:
            conn.close()

    return StreamingResponse(run(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@endpoint
async def feedback(request: Request):
    user = current_user(request)
    mid = int(request.path_params["message_id"])
    body = await request.json()
    rating = int(body.get("rating", 0))
    if rating not in (-1, 1):
        raise ValueError("rating must be 1 or -1")
    comment = str(body.get("comment") or "")[:1000]
    with db.session() as conn:
        r = conn.execute("""SELECT m.id FROM messages m JOIN conversations c ON c.id=m.conversation_id
                            WHERE m.id=? AND c.user_id=? AND m.role='assistant'""", (mid, user.id)).fetchone()
        if not r:
            raise HTTPError(404, "message not found")
        conn.execute("""INSERT INTO feedback(message_id,user_id,rating,comment) VALUES (?,?,?,?)
                        ON CONFLICT(message_id,user_id) DO UPDATE SET rating=excluded.rating,
                        comment=excluded.comment, created_at=datetime('now')""", (mid, user.id, rating, comment))
    return JSONResponse({"ok": True})


# ------------------------------------------------------------------ admin ---
@endpoint
async def admin_feedback(request: Request):
    require_admin(current_user(request))
    with db.session() as conn:
        rows = conn.execute("""SELECT f.id, f.rating, f.comment, f.created_at, u.username, m.content AS answer,
                                      m.id AS message_id,
                                      (SELECT q.content FROM messages q WHERE q.conversation_id=m.conversation_id
                                         AND q.id<m.id AND q.role='user' ORDER BY q.id DESC LIMIT 1) AS question
                               FROM feedback f JOIN messages m ON m.id=f.message_id JOIN users u ON u.id=f.user_id
                               ORDER BY f.id DESC LIMIT 200""").fetchall()
    return JSONResponse([dict(r) for r in rows])


@endpoint
async def admin_metrics(request: Request):
    require_admin(current_user(request))
    with db.session() as conn:
        rows = conn.execute("""SELECT m.id, m.created_at, m.latency_ms, m.prompt_tokens, m.completion_tokens, m.cost_usd,
                                      m.model, u.username,
                                      (SELECT q.content FROM messages q WHERE q.conversation_id=m.conversation_id
                                         AND q.id<m.id AND q.role='user' ORDER BY q.id DESC LIMIT 1) AS question
                               FROM messages m JOIN conversations c ON c.id=m.conversation_id JOIN users u ON u.id=c.user_id
                               WHERE m.role='assistant' ORDER BY m.id DESC LIMIT 200""").fetchall()
        agg = conn.execute("""SELECT COUNT(*) n, AVG(latency_ms) avg_ms, SUM(cost_usd) cost,
                                     SUM(prompt_tokens) pt, SUM(completion_tokens) ct
                              FROM messages WHERE role='assistant'""").fetchone()
        fb = conn.execute("SELECT SUM(rating=1) up, SUM(rating=-1) down FROM feedback").fetchone()
    return JSONResponse({"answers": [dict(r) for r in rows], "summary": dict(agg), "feedback": dict(fb)})


@endpoint
async def admin_users(request: Request):
    require_admin(current_user(request))
    with db.session() as conn:
        rows = conn.execute("""SELECT u.id, u.username, u.display_name, u.role, GROUP_CONCAT(p.package) packages
                               FROM users u LEFT JOIN user_packages p ON p.user_id=u.id GROUP BY u.id""").fetchall()
    return JSONResponse([dict(r) for r in rows])


@endpoint
async def admin_create_user(request: Request):
    admin = current_user(request)
    require_admin(admin)
    b = await request.json()
    username = str(b.get("username", "")).strip()
    if not re.fullmatch(r"[a-zA-Z0-9._-]{3,40}", username):
        raise ValueError("username: 3-40 letters, digits, dot, dash or underscore")
    if b.get("role") not in ("admin", "engineer", "head_office"):
        raise ValueError("role must be admin, engineer or head_office")
    if len(str(b.get("password", ""))) < 6:
        raise ValueError("password must have at least 6 characters")
    pkgs = [p.strip().upper() for p in str(b.get("packages", "")).split(",") if p.strip()]
    with db.session() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            raise ValueError("username already taken")
        uid = conn.execute("INSERT INTO users(username,display_name,password_hash,role) VALUES (?,?,?,?)",
                           (username, b.get("display_name") or username, auth.hash_password(b["password"]), b["role"])).lastrowid
        conn.executemany("INSERT INTO user_packages VALUES (?,?)", [(uid, p) for p in pkgs])
        db.audit(conn, admin.id, "create_user", username)
    return JSONResponse({"id": uid}, status_code=201)


async def health(request: Request):
    with db.session() as conn:
        counts = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) n FROM documents GROUP BY status")}
    return JSONResponse({"ok": True, "documents": counts})


async def index_page(request: Request):
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-cache"})


@contextlib.asynccontextmanager
async def lifespan(app):
    if not os.path.exists(db.db_path()) and os.path.exists(config.PREBUILT_DB):
        import shutil
        os.makedirs(os.path.dirname(os.path.abspath(db.db_path())), exist_ok=True)
        shutil.copyfile(config.PREBUILT_DB, db.db_path())
        log.info("started from the prebuilt index %s", config.PREBUILT_DB)
    db.init_db()
    if config.SEED_ON_START:
        n = indexer.seed()
        if n:
            log.info("queued %d sample documents for indexing", n)
    indexer.worker.start()
    yield
    indexer.worker.stop()


routes = [
    Route("/", index_page),
    Route("/api/health", health),
    Route("/api/login", login, methods=["POST"]),
    Route("/api/demo-users", demo_users),
    Route("/api/me", me),
    Route("/api/documents", list_documents),
    Route("/api/documents", upload_document, methods=["POST"]),
    Route("/api/documents/{doc_id:int}/file", document_file),
    Route("/api/documents/{doc_id:int}/reindex", reindex_document, methods=["POST"]),
    Route("/api/chunks/{chunk_id:int}", chunk_detail),
    Route("/api/conversations", list_conversations),
    Route("/api/conversations/{conv_id:int}/messages", conversation_messages),
    Route("/api/conversations/{conv_id:int}", delete_conversation, methods=["DELETE"]),
    Route("/api/chat", chat, methods=["POST"]),
    Route("/api/messages/{message_id:int}/feedback", feedback, methods=["POST"]),
    Route("/api/admin/feedback", admin_feedback),
    Route("/api/admin/metrics", admin_metrics),
    Route("/api/admin/users", admin_users),
    Route("/api/admin/users", admin_create_user, methods=["POST"]),
    Mount("/static", StaticFiles(directory=STATIC), name="static"),
]

app = Starlette(routes=routes, lifespan=lifespan)
