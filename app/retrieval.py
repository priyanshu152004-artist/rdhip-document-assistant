"""Retrieval: access-filtered hybrid search plus the project rules.

Order of work for one question
1. scope      - SQL condition on documents: current version, indexed, user's
                packages (or "ALL"), and in force on the "as on" date.  Every
                query below includes it, so restricted text is never read
                into memory, let alone sent to the model.
2. keyword    - SQLite FTS5 / BM25 (exact words, clause numbers as phrases).
3. vector     - cosine similarity over embeddings of in-scope chunks only.
4. fuse       - reciprocal rank fusion of 2 and 3.
5. clause     - (variant A) a clause named in the question is fetched by its
                number and pinned first, even if both rankers missed it.
6. amendments - a retrieved clause pulls in the in-force circulars that
                amend it, and a retrieved circular pulls in the clause it
                amends.  The latest effective circular is the rule in force.
7. tables     - (variant B) for table chunks, pick the row/column asked for.
8. conflicts  - (variant D) same-rank documents giving different figures for
                the same thing, neither amending the other.
9. coverage   - how much of the question the top passages cover; used to
                say "not found" instead of guessing.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
from dataclasses import asdict, dataclass, field

import numpy as np

from . import config
from .auth import User
from .embedder import from_blob, get_embedder
from .textutil import (clause_refs, content_terms, expand_abbreviations, find_layers, split_sentences, stem,
                       tokenize)

# Precedence of document types (lower number wins when documents of different
# rank disagree).  Documents with the same number are "the same rank".
DOC_RANK = {"contract": 1, "specification": 2, "quality_manual": 3, "circular": 0,
            "minutes": 4, "letter": 4, "plan": 5, "register": 5, "other": 6}
DOC_TYPE_LABEL = {"contract": "Contract", "specification": "Specification", "quality_manual": "Quality manual",
                  "circular": "Circular", "minutes": "Minutes of meeting", "letter": "Letter", "plan": "Plan",
                  "register": "Register", "other": "Other"}


@dataclass
class Passage:
    chunk_id: int
    doc_id: int
    code: str
    version: int
    doc_title: str
    doc_type: str
    package: str
    issue_date: str
    effective_date: str
    page_no: int
    page_end: int
    kind: str
    clause_no: str | None
    heading: str | None
    text: str
    table: dict | None = None
    score: float = 0.0
    role: str = "retrieved"           # retrieved | exact_clause | amendment | amended_clause
    reasons: list = field(default_factory=list)
    amended_by: list = field(default_factory=list)   # chunk ids of circular passages
    amends: dict | None = None        # for circular passages: {"code","clause"}
    matched_rows: list | None = None  # variant B
    matched_column: str | None = None
    label: str = ""                   # S1, S2 ... assigned when the prompt is built

    def cite(self) -> str:
        pg = f"p. {self.page_no}" if self.page_end == self.page_no else f"pp. {self.page_no}-{self.page_end}"
        return f"{self.doc_title}, {pg}"

    def to_dict(self):
        return asdict(self)


@dataclass
class Amendment:
    clause: str
    target_code: str
    target_title: str
    circular_code: str
    circular_title: str
    effective_date: str
    old_text: str | None
    new_text: str | None
    clause_chunk_id: int | None
    circular_chunk_id: int | None


@dataclass
class Conflict:
    topic: str
    a: dict   # {"chunk_id", "doc_title", "date", "value", "sentence"}
    b: dict


@dataclass
class SearchResult:
    query: str
    as_on: str
    passages: list[Passage]
    coverage: float
    amendments: list[Amendment] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    exact_clause: str | None = None
    allowed_doc_count: int = 0

    def to_dict(self):
        return {"query": self.query, "as_on": self.as_on, "coverage": round(self.coverage, 3),
                "exact_clause": self.exact_clause,
                "passages": [p.to_dict() for p in self.passages],
                "amendments": [asdict(a) for a in self.amendments],
                "conflicts": [asdict(c) for c in self.conflicts]}


# ------------------------------------------------------------------ scope ---
def scope_sql(user: User, as_on: str | None, alias: str = "d") -> tuple[str, list]:
    """SQL condition that limits every search to documents the user may see
    and that are in force on the as-on date."""
    as_on = as_on or dt.date.today().isoformat()
    cond = [f"{alias}.is_current = 1", f"{alias}.status = 'ready'", f"{alias}.effective_date <= ?"]
    params: list = [as_on]
    if not user.sees_everything:
        if user.packages:
            cond.append(f"({alias}.package = 'ALL' OR {alias}.package IN ({','.join('?' * len(user.packages))}))")
            params.extend(user.packages)
        else:
            cond.append(f"{alias}.package = 'ALL'")
    return " AND ".join(cond), params


PASSAGE_SQL = """SELECT c.id, c.doc_id, c.page_no, c.page_end, c.kind, c.clause_no, c.heading, c.text, c.table_json,
                        d.code, d.version, d.title, d.doc_type, d.package, d.issue_date, d.effective_date,
                        d.amends_code, d.amends_clause
                 FROM chunks c JOIN documents d ON d.id = c.doc_id"""


def _passage(r, score=0.0, role="retrieved") -> Passage:
    p = Passage(chunk_id=r["id"], doc_id=r["doc_id"], code=r["code"], version=r["version"], doc_title=r["title"],
                doc_type=r["doc_type"], package=r["package"], issue_date=r["issue_date"],
                effective_date=r["effective_date"], page_no=r["page_no"], page_end=r["page_end"], kind=r["kind"],
                clause_no=r["clause_no"], heading=r["heading"], text=r["text"],
                table=json.loads(r["table_json"]) if r["table_json"] else None, score=score, role=role)
    if r["amends_code"]:
        p.amends = {"code": r["amends_code"], "clause": r["amends_clause"]}
    return p


def _fts_query(query: str) -> str | None:
    terms = [t for t in content_terms(query) if not re.fullmatch(r"\d+(\.\d+)+", t)]
    parts = [f'"{t}"' for t in terms if re.fullmatch(r"[a-z0-9]+", t)]
    for ref in clause_refs(query):
        parts.append('"' + " ".join(ref.split(".")) + '"')
    return " OR ".join(dict.fromkeys(parts)) or None


def keyword_search(conn, scope, params, query: str, limit: int = 30) -> list[tuple[int, float]]:
    q = _fts_query(query)
    if not q:
        return []
    rows = conn.execute(
        f"""SELECT c.id, bm25(chunks_fts, 1.0, 0.6, 2.0) AS s
            FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid JOIN documents d ON d.id = c.doc_id
            WHERE chunks_fts MATCH ? AND {scope} ORDER BY s LIMIT ?""", [q, *params, limit]).fetchall()
    return [(r["id"], -r["s"]) for r in rows]


def vector_search(conn, scope, params, query: str, limit: int = 30) -> list[tuple[int, float]]:
    rows = conn.execute(f"SELECT c.id, c.embedding FROM chunks c JOIN documents d ON d.id = c.doc_id "
                        f"WHERE c.embedding IS NOT NULL AND {scope}", params).fetchall()
    if not rows:
        return []
    qv = get_embedder().embed([query])[0]
    mat = np.vstack([from_blob(r["embedding"]) for r in rows])
    if mat.shape[1] != qv.shape[0]:
        return []
    sims = mat @ qv
    order = np.argsort(-sims)[:limit]
    return [(rows[i]["id"], float(sims[i])) for i in order]


def rrf(*rankings: list[tuple[int, float]], k: int = 60) -> dict[int, float]:
    out: dict[int, float] = {}
    for ranking in rankings:
        for rank, (cid, _) in enumerate(ranking):
            out[cid] = out.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return out


def _fetch(conn, ids: list[int], scope, params) -> dict[int, any]:
    if not ids:
        return {}
    rows = conn.execute(f"{PASSAGE_SQL} WHERE c.id IN ({','.join('?' * len(ids))}) AND {scope}",
                        [*ids, *params]).fetchall()
    return {r["id"]: r for r in rows}


# ------------------------------------------------------- clause (variant A) -
def exact_clause_passages(conn, scope, params, query: str) -> list[Passage]:
    out = []
    qlow = query.lower()
    for ref in clause_refs(query):
        rows = conn.execute(f"{PASSAGE_SQL} WHERE (c.clause_no = ? OR c.clause_no LIKE ?) AND {scope} "
                            f"ORDER BY d.doc_type <> 'circular' DESC, c.clause_no = ? DESC, c.seq",
                            [ref, ref + ".%", *params, ref]).fetchall()
        rows = [r for r in rows if r["doc_type"] != "circular"]
        if not rows:
            continue
        # several documents may use the same number: prefer the one the question names
        def named(r):
            title = r["title"].lower()
            hints = {"contract": ["contract", "gcc", "conditions"], "specification": ["spec", "specification"],
                     "quality_manual": ["quality", "manual", "qam"]}
            return any(h in qlow for h in hints.get(r["doc_type"], [])) or any(
                w in qlow for w in tokenize(title) if len(w) > 5)
        named_rows = [r for r in rows if named(r)]
        rows = named_rows or rows
        for r in rows[:6]:
            p = _passage(r, score=10.0, role="exact_clause")
            p.reasons.append(f"clause {ref} named in the question")
            out.append(p)
    return out


# --------------------------------------------------------------- amendments --
CHANGE_RES = [
    re.compile(r'in place of\s+"([^"]+)"\s+read\s+"([^"]+)"', re.I),
    re.compile(r'from\s+"([^"]+)"\s+to\s+"([^"]+)"', re.I),
]


def parse_change(text: str) -> tuple[str | None, str | None]:
    t = text.replace("\n", " ").replace("“", '"').replace("”", '"')
    for rx in CHANGE_RES:
        m = rx.search(t)
        if m:
            return m.group(1), m.group(2)
    return None, None


def _clause_matches(clause_no: str | None, amended: str | None) -> bool:
    if not clause_no or not amended:
        return False
    return clause_no == amended or clause_no.startswith(amended + ".")


def apply_amendments(conn, scope, params, passages: list[Passage],
                     strong: set[int] | None = None) -> tuple[list[Passage], list[Amendment]]:
    by_id = {p.chunk_id: p for p in passages}
    added: list[Passage] = []
    amendments: list[Amendment] = []
    seen = set()

    def add(p: Passage):
        if p.chunk_id not in by_id:
            by_id[p.chunk_id] = p
            added.append(p)
        return by_id[p.chunk_id]

    # (a) a retrieved clause -> circulars that amend it (in force, visible)
    for p in list(passages):
        if p.doc_type == "circular" or not p.clause_no:
            continue
        if strong is not None and p.chunk_id not in strong:
            continue
        circ = conn.execute(f"{PASSAGE_SQL} WHERE d.doc_type='circular' AND d.amends_code = ? AND {scope} "
                            f"ORDER BY d.effective_date, c.seq", [p.code, *params]).fetchall()
        circ = [r for r in circ if _clause_matches(p.clause_no, r["amends_clause"])]
        for r in circ:
            cp = add(_passage(r, score=p.score, role="amendment"))
            cp.reasons.append(f"amends {p.code} clause {r['amends_clause']}")
            if cp.chunk_id not in p.amended_by:
                p.amended_by.append(cp.chunk_id)

    # (b) a retrieved circular -> the clause it amends (if visible)
    for p in list(passages):
        if p.doc_type != "circular" or not p.amends:
            continue
        if strong is not None and p.chunk_id not in strong:
            continue
        rows = conn.execute(f"{PASSAGE_SQL} WHERE d.code = ? AND (c.clause_no = ? OR c.clause_no LIKE ?) AND {scope} "
                            f"ORDER BY c.seq", [p.amends["code"], p.amends["clause"], p.amends["clause"] + ".%",
                                                *params]).fetchall()
        for r in rows[:2]:
            op = add(_passage(r, score=p.score, role="amended_clause"))
            op.reasons.append(f"amended by {p.code}")
            if p.chunk_id not in op.amended_by:
                op.amended_by.append(p.chunk_id)

    allp = list(passages) + added
    for p in allp:
        for cid in p.amended_by:
            cp = by_id[cid]
            key = (p.code, cp.amends["clause"], cp.code)
            if key in seen:
                continue
            seen.add(key)
            old, new = parse_change(cp.text)
            amendments.append(Amendment(clause=cp.amends["clause"], target_code=p.code, target_title=p.doc_title,
                                        circular_code=cp.code, circular_title=cp.doc_title,
                                        effective_date=cp.effective_date, old_text=old, new_text=new,
                                        clause_chunk_id=p.chunk_id, circular_chunk_id=cp.chunk_id))
    amendments.sort(key=lambda a: (a.target_code, a.clause, a.effective_date))
    return allp, amendments


# ---------------------------------------------------------- tables (var. B) --
COLUMN_HINTS = {
    "frequency": ["often", "frequency", "how many tests", "rate of testing", "how frequently"],
    "acceptance": ["acceptance", "criterion", "criteria", "minimum", "required", "requirement", "pass"],
    "tolerance": ["tolerance", "deviation", "allowed variation"],
    "rate": ["rate", "price", "cost", "rs"],
    "status": ["status", "approved", "pending"],
    "source": ["source", "where from", "supplier", "quarry"],
}


def match_table_rows(p: Passage, query: str) -> None:
    if not p.table or not p.table.get("rows"):
        return
    q_stems = {stem(t) for t in content_terms(query)}
    q_layers = {l.lower() for l in find_layers(query)}
    header = p.table["header"]
    scored = []
    for row in p.table["rows"]:
        cell_layers = {l.lower() for l in find_layers(row[0])} if row else set()
        if q_layers and cell_layers and not (q_layers & cell_layers):
            continue        # the question names a different layer
        toks = {stem(t) for c in row for t in content_terms(c)}
        score = len(q_stems & toks) + (3 if q_layers & cell_layers else 0)
        scored.append((score, row))
    if not scored:
        return
    best = max(s for s, _ in scored)
    if best < 2:
        return
    p.matched_rows = [r for s, r in scored if s == best][:3]
    ql = query.lower()
    for col in header:
        cl = col.lower()
        for key, hints in COLUMN_HINTS.items():
            if key in cl and any(h in ql for h in hints):
                p.matched_column = col
                break
        if p.matched_column:
            break


# ------------------------------------------------------- conflicts (var. D) -
QTY_RE = re.compile(r"(?<![\d+.])\b(\d+(?:\.\d+)?)\s*(per\s*cent|%)?\s+([a-z]+(?:\s+[a-z]+)?)", re.I)
QTY_SKIP = {"km", "and", "to", "or", "of", "the", "a", "per", "in", "on", "at", "by", "from", "with"}


def _quantities(text: str) -> dict[str, tuple[str, str, str]]:
    out = {}
    for s in split_sentences(text):
        for m in QTY_RE.finditer(s):
            raw = m.group(3).lower().split()
            if raw[0] in QTY_SKIP:
                continue
            words = [stem(w) for w in raw if w not in QTY_SKIP]
            if not words:
                continue
            out[" ".join(words)] = (m.group(1) + (" per cent" if m.group(2) else ""), s,
                                    " ".join(w for w in raw if w not in QTY_SKIP))
    return out


def detect_conflicts(passages: list[Passage], query: str, top_n: int = 6) -> list[Conflict]:
    q_stems = {stem(t) for t in content_terms(query)}
    cands = [p for p in passages if p.role in ("retrieved", "exact_clause") and p.doc_type != "circular"][:top_n]
    out, seen = [], set()
    for i, a in enumerate(cands):
        for b in cands[i + 1:]:
            if a.code == b.code or DOC_RANK.get(a.doc_type, 6) != DOC_RANK.get(b.doc_type, 6):
                continue
            if b.chunk_id in a.amended_by or a.chunk_id in b.amended_by:
                continue
            qa, qb = _quantities(a.text), _quantities(b.text)
            for key in set(qa) & set(qb):
                if qa[key][0] == qb[key][0]:
                    continue
                if not (set(key.split()) & q_stems):
                    continue             # disagreement unrelated to the question
                k = (min(a.code, b.code), max(a.code, b.code), key)
                if k in seen:
                    continue
                seen.add(k)
                first, second = sorted([(a, qa[key]), (b, qb[key])], key=lambda x: x[0].issue_date)
                out.append(Conflict(topic=qa[key][2], a={"chunk_id": first[0].chunk_id, "doc_title": first[0].doc_title,
                                                  "date": first[0].issue_date, "value": first[1][0], "sentence": first[1][1]},
                                    b={"chunk_id": second[0].chunk_id, "doc_title": second[0].doc_title,
                                       "date": second[0].issue_date, "value": second[1][0], "sentence": second[1][1]}))
    return out


# ---------------------------------------------------------------- coverage --
def term_weights(conn, query: str) -> dict[str, float]:
    """IDF weight of each question term.  Terms that occur nowhere in the
    corpus get the highest weight, so a question about something absent from
    the documents scores low."""
    terms = [t for t in content_terms(query) if not t.isdigit()]
    total_chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] or 1
    out = {}
    for t in terms:
        try:
            df = conn.execute("SELECT COUNT(*) FROM chunks_fts WHERE chunks_fts MATCH ?", [f'"{t}"']).fetchone()[0]
        except Exception:
            df = 0
        out[t] = math.log((total_chunks + 1) / (df + 0.5))
    return out


def _stems_of(passages: list[Passage]) -> set[str]:
    have = set()
    for p in passages:
        have |= {stem(t) for t in tokenize(expand_abbreviations(f"{p.doc_title} {p.heading or ''} {p.text}"))}
    return have


def text_overlap(weights: dict[str, float], text: str) -> float:
    if not weights:
        return 0.0
    have = {stem(t) for t in tokenize(expand_abbreviations(text))}
    den = sum(weights.values())
    return sum(w for t, w in weights.items() if stem(t) in have) / den if den else 0.0


def weighted_overlap(weights: dict[str, float], passages: list[Passage]) -> float:
    if not weights or not passages:
        return 0.0
    have = _stems_of(passages)
    den = sum(weights.values())
    num = sum(w for t, w in weights.items() if stem(t) in have)
    return num / den if den else 0.0


def coverage(conn, passages: list[Passage], query: str) -> float:
    w = term_weights(conn, query)
    return max([weighted_overlap(w, [p]) for p in passages[:4]] or [0.0])


# ------------------------------------------------------------------ search --
def search(conn, user: User, query: str, as_on: str | None = None, top_k: int | None = None) -> SearchResult:
    top_k = top_k or config.TOP_K
    as_on = as_on or dt.date.today().isoformat()
    scope, params = scope_sql(user, as_on)
    allowed = conn.execute(f"SELECT COUNT(*) FROM documents d WHERE {scope}", params).fetchone()[0]

    kw = keyword_search(conn, scope, params, query)
    vec = vector_search(conn, scope, params, query)
    fused = rrf(kw, vec)
    ranked_ids = sorted(fused, key=lambda i: -fused[i])[: top_k * 2]
    rows = _fetch(conn, ranked_ids, scope, params)
    passages = [_passage(rows[i], score=fused[i]) for i in ranked_ids if i in rows]

    # drop weakly related passages (but always keep the two best) so that
    # unrelated circulars do not drag their amended clauses into the answer
    weights = term_weights(conn, query)
    for p in passages:
        p.reasons.append(f"relevance {weighted_overlap(weights, [p]):.2f}")
    rel = {p.chunk_id: weighted_overlap(weights, [p]) for p in passages}
    best_rel = max(rel.values(), default=0.0)
    passages = [p for i, p in enumerate(passages) if i < 2 or rel[p.chunk_id] >= max(0.25, 0.5 * best_rel)]

    exact = exact_clause_passages(conn, scope, params, query)
    exact_ids = {p.chunk_id for p in exact}
    passages = exact + [p for p in passages if p.chunk_id not in exact_ids]
    # keep exact-clause chunks plus the best top_k others
    passages = passages[: len(exact) + top_k]

    # only circulars that are themselves relevant pull in the clause they amend
    strong = {p.chunk_id for p in passages
              if p.role == "exact_clause" or rel.get(p.chunk_id, 0) >= max(0.35, 0.6 * best_rel)}
    passages, amendments = apply_amendments(conn, scope, params, passages, strong)
    for p in passages:
        if p.kind == "table":
            match_table_rows(p, query)
    conflicts = detect_conflicts(passages, query)
    # coverage = best single passage, so scattered words across unrelated
    # passages do not add up to a false "answer found"
    cov = max([weighted_overlap(weights, [p]) for p in passages if p.role in ("retrieved", "exact_clause")][:4] or [0.0])
    return SearchResult(query=query, as_on=as_on, passages=passages, coverage=cov, amendments=amendments,
                        conflicts=conflicts, exact_clause=(clause_refs(query) or [None])[0] if exact else None,
                        allowed_doc_count=allowed)


def chunk_for_user(conn, user: User, chunk_id: int):
    """A chunk with its boxes, only if the user may see its document.
    Superseded versions stay viewable (old chats cite them) but never searchable."""
    r = conn.execute("SELECT c.*, d.package, d.title, d.code, d.version FROM chunks c JOIN documents d ON d.id=c.doc_id "
                     "WHERE c.id=?", (chunk_id,)).fetchone()
    if not r or not can_see_package(user, r["package"]):
        return None
    return r


def can_see_package(user: User, package: str) -> bool:
    return user.sees_everything or package == "ALL" or package in user.packages
