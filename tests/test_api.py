"""End-to-end over HTTP: a real server process, real login, real streaming."""
import json
import os
import socket
import subprocess
import sys
import time

import pytest
import requests

from conftest import ROOT


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    port = _free_port()
    env = {**os.environ, "DATA_DIR": str(tmp_path_factory.mktemp("srv")), "EMBEDDER": "hashing",
           "LLM_BASE_URL": "", "LLM_MODEL": "", "SEED_ON_START": "1", "JWT_SECRET": "test-secret"}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 120
    while time.time() < deadline:
        try:
            h = requests.get(base + "/api/health", timeout=2).json()
            if h["documents"].get("ready", 0) >= 26:
                break
        except Exception:
            pass
        time.sleep(0.5)
    else:
        proc.kill()
        pytest.fail("server did not index the sample documents in time")
    yield base
    proc.terminate()
    proc.wait(10)


def login(base, u, p):
    r = requests.post(base + "/api/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def ask(base, headers, message, **kw):
    r = requests.post(base + "/api/chat", headers=headers, json={"message": message, **kw}, stream=True)
    assert r.status_code == 200
    events = [json.loads(l[5:]) for l in r.iter_lines(decode_unicode=True) if l and l.startswith("data:")]
    return events


def doc_by_code(base, headers, code):
    return next(d for d in requests.get(base + "/api/documents", headers=headers).json() if d["code"] == code)


def test_login_required_and_wrong_password(server):
    assert requests.get(server + "/api/documents").status_code == 401
    assert requests.post(server + "/api/login", json={"username": "eng.pkg1", "password": "nope"}).status_code == 401
    assert requests.get(server + "/api/documents", headers={"Authorization": "Bearer forged.token.here"}).status_code == 401


def test_engineer_cannot_list_open_or_cite_another_packages_document(server):
    pkg1, pkg2 = login(server, "eng.pkg1", "pkg1pass"), login(server, "eng.pkg2", "pkg2pass")
    codes1 = {d["code"] for d in requests.get(server + "/api/documents", headers=pkg1).json()}
    assert "MOM-07" not in codes1 and "SPEC" in codes1
    mom7 = doc_by_code(server, pkg2, "MOM-07")
    assert requests.get(server + f"/api/documents/{mom7['id']}/file", headers=pkg1).status_code == 404
    assert requests.get(server + f"/api/documents/{mom7['id']}/file", headers=pkg2).status_code == 200
    # find a chunk id of MOM-07 through pkg2's chat, then try it as pkg1
    ev = ask(server, pkg2, "Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?")
    final = ev[-1]["payload"]
    cid = next(c["chunk_id"] for c in final["citations"].values() if c["code"] == "MOM-07")
    assert requests.get(server + f"/api/chunks/{cid}", headers=pkg1).status_code == 404
    assert requests.get(server + f"/api/chunks/{cid}", headers=pkg2).json()["boxes"]


def test_chat_stream_for_other_package_never_contains_restricted_text(server):
    pkg1 = login(server, "eng.pkg1", "pkg1pass")
    ev = ask(server, pkg1, "Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?")
    raw = json.dumps(ev)
    assert "maximum blend of 40 per cent" not in raw and "MOM-07" not in raw
    assert ev[0]["type"] == "start" and ev[-1]["type"] == "final"


def test_streamed_answer_with_citations_and_feedback(server):
    h = login(server, "eng.pkg1", "pkg1pass")
    ev = ask(server, h, "What is the compaction requirement for WMM?")
    assert any(e["type"] == "token" for e in ev)
    p = ev[-1]["payload"]
    assert {"SPEC", "CIR-01"} <= {c["code"] for c in p["citations"].values()}
    r = requests.post(server + f"/api/messages/{p['message_id']}/feedback", headers=h,
                      json={"rating": -1, "comment": "should mention the roller weight"})
    assert r.status_code == 200
    admin = login(server, "admin", "admin123")
    fb = requests.get(server + "/api/admin/feedback", headers=admin).json()
    assert fb[0]["comment"] == "should mention the roller weight" and fb[0]["question"].startswith("What is the compaction")
    m = requests.get(server + "/api/admin/metrics", headers=admin).json()
    assert m["summary"]["n"] >= 1 and m["answers"][0]["latency_ms"] is not None


def test_followup_uses_conversation(server):
    h = login(server, "eng.pkg1", "pkg1pass")
    ev = ask(server, h, "What is the compaction requirement for WMM?")
    conv = ev[0]["conversation_id"]
    ev2 = ask(server, h, "and for DBM?", conversation_id=conv)
    p = ev2[-1]["payload"]
    assert "DBM" in p["standalone_query"] and any(c["clause"] == "5.3.3" for c in p["citations"].values())


def test_users_cannot_read_each_others_conversations_or_rate_them(server):
    h1, h2 = login(server, "eng.pkg1", "pkg1pass"), login(server, "eng.pkg2", "pkg2pass")
    ev = ask(server, h1, "What is the defects liability period?")
    conv, mid = ev[0]["conversation_id"], ev[-1]["payload"]["message_id"]
    assert requests.get(server + f"/api/conversations/{conv}/messages", headers=h2).status_code == 404
    assert requests.post(server + "/api/chat", headers=h2, json={"message": "x?", "conversation_id": conv}).status_code == 404
    assert requests.post(server + f"/api/messages/{mid}/feedback", headers=h2, json={"rating": 1}).status_code == 404


def test_admin_only_endpoints(server):
    eng = login(server, "eng.pkg1", "pkg1pass")
    for path in ("/api/admin/feedback", "/api/admin/metrics", "/api/admin/users"):
        assert requests.get(server + path, headers=eng).status_code == 403
    files = {"file": ("x.pdf", b"%PDF-1.4 test", "application/pdf")}
    assert requests.post(server + "/api/documents", headers=eng, files=files,
                         data={"title": "x", "doc_type": "other", "issue_date": "2025-01-01"}).status_code == 403


def test_upload_validation_and_replace_flow(server):
    admin = login(server, "admin", "admin123")
    bad = requests.post(server + "/api/documents", headers=admin, files={"file": ("a.txt", b"hello", "text/plain")},
                        data={"title": "x", "doc_type": "other", "issue_date": "2025-01-01"})
    assert bad.status_code == 400 and "not a PDF" in bad.json()["error"]
    circ = requests.post(server + "/api/documents", headers=admin,
                         files={"file": ("c.pdf", open(os.path.join(ROOT, "seed/docs/circular_cir-01.pdf"), "rb"), "application/pdf")},
                         data={"title": "Circular without target", "doc_type": "circular", "issue_date": "2025-01-01"})
    assert circ.status_code == 400 and "amends" in circ.json()["error"]

    pkg2 = login(server, "eng.pkg2", "pkg2pass")
    q = "How much land is yet to be handed over between Km 31+200 and Km 33?"
    assert "1.8 km" in ask(server, pkg2, q)[-1]["payload"]["answer"]
    with open(os.path.join(ROOT, "seed/corrections/minutes_mom-03_corrected.pdf"), "rb") as f:
        r = requests.post(server + "/api/documents", headers=admin, files={"file": ("mom03.pdf", f, "application/pdf")},
                          data={"title": "Minutes of Meeting No. 03 (2024-06-11) - corrected", "doc_type": "minutes",
                                "issue_date": "2024-06-11", "package": "PKG-2", "code": "MOM-03", "replace": "1"})
    assert r.status_code == 201, r.text
    new_id = r.json()["id"]
    for _ in range(120):
        d = next(x for x in requests.get(server + "/api/documents", headers=admin).json() if x["id"] == new_id)
        if d["status"] in ("ready", "failed"):
            break
        time.sleep(0.5)
    assert d["status"] == "ready" and d["version"] == 2
    p = ask(server, pkg2, q)[-1]["payload"]
    assert "2.3 km" in p["answer"] and "1.8 km" not in json.dumps(p)


def test_user_can_delete_own_chat_but_not_someone_elses(server):
    h1, h2 = login(server, "eng.pkg1", "pkg1pass"), login(server, "eng.pkg2", "pkg2pass")
    ev = ask(server, h1, "What is the defects liability period?")
    conv, mid = ev[0]["conversation_id"], ev[-1]["payload"]["message_id"]
    requests.post(server + f"/api/messages/{mid}/feedback", headers=h1, json={"rating": 1, "comment": "to be deleted"})
    # another user cannot delete it (and learns nothing: 404)
    assert requests.delete(server + f"/api/conversations/{conv}", headers=h2).status_code == 404
    assert requests.delete(server + f"/api/conversations/{conv}").status_code == 401
    # the owner can
    r = requests.delete(server + f"/api/conversations/{conv}", headers=h1)
    assert r.status_code == 200 and r.json()["deleted"] == conv
    assert conv not in [c["id"] for c in requests.get(server + "/api/conversations", headers=h1).json()]
    assert requests.get(server + f"/api/conversations/{conv}/messages", headers=h1).status_code == 404
    admin = login(server, "admin", "admin123")
    assert all(f["comment"] != "to be deleted" for f in requests.get(server + "/api/admin/feedback", headers=admin).json())
    # deleting again is a clean 404
    assert requests.delete(server + f"/api/conversations/{conv}", headers=h1).status_code == 404
