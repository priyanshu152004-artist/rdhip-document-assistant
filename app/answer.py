"""Turning retrieved passages into a cited answer.

Guarantees, enforced in code rather than trusted to the model:
* Citations: the model may only cite labels [S1]..[Sn] of passages that were
  actually retrieved.  Any other label is removed; each label is mapped back
  to (document, page) by the server, never parsed from model text.
* No guessing: if retrieval coverage is low, the model is not called and the
  user gets "not found" plus the closest passages.  The model can also answer
  NOT_FOUND itself.
* Latest rule: if an in-force circular amends a cited clause and the answer
  does not cite the circular, a server-written note with both citations and
  the old/new wording is appended.
* Conflicts (variant D): if the answer does not cite both sides, a note
  presenting both with dates is appended.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict
from typing import Iterator

from . import config
from .llm import LLMError
from .retrieval import DOC_TYPE_LABEL, Passage, SearchResult, search, term_weights, text_overlap, weighted_overlap
from .textutil import DEVANAGARI_RE, LAYER_NAMES, find_layers, split_sentences

log = logging.getLogger("answer")
NOT_FOUND_TOKEN = "NOT_FOUND"
GATE_COVERAGE = 0.35          # below this the model is not called at all
EXTRACTIVE_COVERAGE = 0.55    # stricter bar when answering without a model
STRONG_COVERAGE = 0.65        # model said NOT_FOUND but passages match this well -> quote the passage

SYSTEM_PROMPT = """You are the document assistant for a road construction project. You answer engineers'
questions ONLY from the numbered source passages provided. Rules:
1. EVERY sentence of your answer, including sentences that explain a change or a date, must end with the
   citations of the passages it relies on, written exactly as [S1] or [S1][S3] (square brackets, no spaces).
   Never write a sentence without a citation. Cite only labels that appear in the sources. Never invent a
   document name, clause, page or figure.
   Example: "WMM must be compacted to 100 per cent of MDD [S1][S4]. Circular CIR-01 raised it from 98 per cent
   with effect from 1 July 2024 [S4]."
2. If the sources do not contain the answer, reply with exactly: NOT_FOUND
3. If a passage is marked AMENDED, the amended wording from the circular is the rule in force. State the
   amended rule, cite BOTH the original clause and the circular, and say what changed (old value -> new value)
   and from which date.
4. If a CONFLICT note is given, the documents have the same rank and neither amends the other: present both
   statements with their documents and dates, and do not choose between them.
5. If a MATCHED ROW is given for a table, answer from that row and column and quote the row's values.
6. If the question asks what a clause says, quote the clause text word for word.
7. If documents of DIFFERENT rank disagree, the higher rank prevails: contract > specification > quality manual >
   minutes and letters > plans and registers. Say which document you followed.
8. Be concise: short sentences, no preamble. Answer in the same language as the user's question."""


def label_passages(result: SearchResult) -> list[Passage]:
    for i, p in enumerate(result.passages, start=1):
        p.label = f"S{i}"
    return result.passages


def _by_id(result: SearchResult) -> dict[int, Passage]:
    return {p.chunk_id: p for p in result.passages}


def build_sources(result: SearchResult) -> str:
    by_id = _by_id(result)
    blocks = []
    for p in result.passages:
        head = (f"[{p.label}] {p.doc_title} | page {p.page_no} | {DOC_TYPE_LABEL.get(p.doc_type, p.doc_type)}"
                f" | issued {p.issue_date}, effective {p.effective_date} | package {p.package}")
        if p.clause_no:
            head += f" | clause {p.clause_no}"
        body = p.text
        if p.kind == "table" and p.table:
            body = (p.table.get("caption") or "Table") + "\n" + " | ".join(p.table["header"]) + "\n" + \
                   "\n".join(" | ".join(r) for r in p.table["rows"])
        notes = []
        circs = sorted([by_id[c] for c in p.amended_by if c in by_id], key=lambda c: c.effective_date)
        for i, c in enumerate(circs):
            if p.doc_type != "circular":
                latest = " This is the LATEST amendment and is the rule in force." if i == len(circs) - 1 and len(circs) > 1 else ""
                notes.append(f"AMENDED by [{c.label}] {c.doc_title} with effect from {c.effective_date}. "
                             f"Apply the amended wording.{latest}")
        if p.matched_rows:
            for r in p.matched_rows:
                notes.append("MATCHED ROW: " + " | ".join(f"{h} = {v}" for h, v in zip(p.table["header"], r)))
            if p.matched_column:
                notes.append(f"MATCHED COLUMN: {p.matched_column}")
        blocks.append(head + "\n" + body + ("\n" + "\n".join(notes) if notes else ""))
    for c in result.conflicts:
        a, b = by_id[c.a["chunk_id"]], by_id[c.b["chunk_id"]]
        blocks.append(f"CONFLICT on '{c.topic}': [{a.label}] {a.doc_title} ({c.a['date']}) says {c.a['value']}; "
                      f"[{b.label}] {b.doc_title} ({c.b['date']}) says {c.b['value']}. Same rank, neither amends "
                      f"the other: show both with dates and do not choose.")
    if result.as_on:
        blocks.append(f"Answer as on {result.as_on}: only documents and amendments in force on that date are given.")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------- follow-ups --
FOLLOWUP_RE = re.compile(r"^\s*(and|what about|how about|also|same for|and for|what of|for)\b", re.I)


def heuristic_standalone(prev_query: str | None, message: str) -> str:
    """'and for DBM?' after 'What is the compaction requirement for WMM?' ->
    'What is the compaction requirement for DBM?'"""
    if not prev_query:
        return message
    words = re.findall(r"\w+", message)
    if not (FOLLOWUP_RE.match(message) or len(words) <= 4):
        return message
    new_layers = find_layers(message)
    old_layers = find_layers(prev_query)
    if new_layers and old_layers:
        out = prev_query
        for k, v in LAYER_NAMES.items():
            if v == old_layers[0]:
                out = re.sub(r"\b" + re.escape(k) + r"\b", new_layers[0], out, flags=re.I)
        return out
    clean = FOLLOWUP_RE.sub("", message).strip(" ?")
    return f"{prev_query.rstrip(' ?')} - {clean}?"


def standalone_query(llm, history: list[dict], message: str) -> tuple[str, dict]:
    """Rewrite a follow-up into a self-contained English search query."""
    prev = next((h.get("standalone_query") or h["content"] for h in reversed(history) if h["role"] == "user"), None)
    needs_translation = bool(DEVANAGARI_RE.search(message))
    if llm is None or (not prev and not needs_translation):
        return heuristic_standalone(prev, message), {}
    convo = "\n".join(f"{h['role']}: {h['content'][:400]}" for h in history[-6:])
    prompt = [{"role": "system", "content": "Rewrite the user's last message as one standalone question in English "
                                            "that can be understood without the conversation. Keep clause numbers, "
                                            "layer names, chainages and dates. Reply with the question only."},
              {"role": "user", "content": f"Conversation:\n{convo}\n\nLast message: {message}"}]
    try:
        q = llm.complete(prompt, max_tokens=600).strip().strip('"')
        # a rewrite that is empty or still a bare follow-up ("and for DBM?") is no rewrite
        if not q or q.lower() == message.strip().lower() or (prev and FOLLOWUP_RE.match(q)):
            q = heuristic_standalone(prev, message)
        return q, dict(llm.last_usage or {})
    except Exception:
        return heuristic_standalone(prev, message), {}


# ----------------------------------------------------------- validate output --
CITE_RE = re.compile(r"\[(S\d+(?:\s*[,;]\s*S\d+)*)\]")
# Variants some models emit: 【S1】, [S1†L3], [S1, S3], (S1), [S1-S3], [source S1]
_ALT_CITE_RE = re.compile(r"[\[【(]\s*(?:source\s*|sources\s*)?(S\d+(?:\s*(?:[,;]|and|[-\u2013])\s*S?\d+)*)\s*(?:\u2020[^\]】)]*)?[\]】)]", re.I)


def normalize_citations(text: str) -> str:
    """Rewrite citation variants into the canonical [S1][S2] form."""
    def rep(m):
        inner = m.group(1)
        out = []
        for part in re.split(r"\s*(?:[,;]|and)\s*", inner):
            rng = re.match(r"S?(\d+)\s*[-\u2013]\s*S?(\d+)$", part.strip(), re.I)
            if rng:
                a, b = int(rng.group(1)), int(rng.group(2))
                out.extend(f"S{i}" for i in range(a, min(b, a + 10) + 1))
            else:
                d = re.search(r"\d+", part)
                if d:
                    out.append(f"S{d.group(0)}")
        return "".join(f"[{l}]" for l in out)
    return _ALT_CITE_RE.sub(rep, text)


def validate_citations(text: str, result: SearchResult) -> tuple[str, list[str], list[str]]:
    """Drop citations of labels that were not retrieved.  Returns
    (clean text, used labels, sentences without any citation)."""
    valid = {p.label for p in result.passages}
    used: list[str] = []
    text = normalize_citations(text)

    def fix(m):
        labels = [l.strip() for l in re.split(r"[,;]", m.group(1))]
        ok = [l for l in labels if l in valid]
        for l in ok:
            if l not in used:
                used.append(l)
        return "".join(f"[{l}]" for l in ok)

    clean = CITE_RE.sub(fix, text)
    # also strip free-form fake citations such as [Contract, p. 9]
    clean = re.sub(r"\[(?!S\d+\])[^\[\]\n]{1,80}?(?:p\.|page)\s*\d+[^\[\]\n]*\]", "", clean, flags=re.I)
    uncited = []
    # "... sentence. [S1][S2]" -> attach trailing citations to their sentence
    check = re.sub(r"([.!?])\s*((?:\[S\d+\])+)", r" \2\1", clean)
    for para in check.split("\n"):
        for s in split_sentences(para):
            if len(re.findall(r"\w+", s)) >= 4 and not re.search(r"\[S\d+\]", s) and not s.rstrip().endswith(":"):
                uncited.append(s)
    return clean.strip(), used, uncited


NUM_RE = re.compile(r"\d+(?:[.,:/-]\d+)*")


def _nums(text: str) -> set[str]:
    out = set()
    for n in NUM_RE.findall(text or ""):
        n = n.replace(",", "")
        out.add(n)
        out.update(re.split(r"[.:/-]", n))       # 2024-07-01 also allows 2024, 07, 01
    return out


def drop_ungrounded(text: str, result: SearchResult, question: str) -> tuple[str, list[str]]:
    """Remove sentences whose figures do not occur in the passages they cite.
    A citation alone does not make a number true: "Rs 85 per car [S1]" is
    dropped if 85 is not in S1."""
    by_label = {p.label: p for p in result.passages}
    q_nums = _nums(question)
    dropped, out_lines = [], []
    for line in text.split("\n"):
        norm = re.sub(r"([.!?])\s*((?:\[S\d+\])+)", r" \2\1", line)
        kept = []
        for sent in split_sentences(norm):
            labels = re.findall(r"\[(S\d+)\]", sent)
            if not labels:
                kept.append(sent)
                continue
            allowed = set(q_nums)
            for l in labels:
                p = by_label.get(l)
                if p:
                    allowed |= _nums(" ".join([p.text, p.doc_title, p.issue_date, p.effective_date,
                                               p.clause_no or "", str(p.page_no), json.dumps(p.table or {})]))
            body = re.sub(r"\[S\d+\]", "", sent)
            if _nums(body) - allowed:
                dropped.append(sent)
            else:
                kept.append(sent)
        if kept or not line.strip():
            out_lines.append(" ".join(kept))
    return "\n".join(out_lines).strip(), dropped


def enforce_rules(text: str, result: SearchResult, used: list[str]) -> tuple[str, list[str]]:
    """Append server-written notes when the model skipped an amendment or a conflict."""
    by_id = _by_id(result)
    used_ids = {p.chunk_id for p in result.passages if p.label in used}
    notes = []
    for a in result.amendments:
        clause_p, circ_p = by_id.get(a.clause_chunk_id), by_id.get(a.circular_chunk_id)
        if not clause_p or not circ_p:
            continue
        relevant = clause_p.chunk_id in used_ids or circ_p.chunk_id in used_ids or clause_p.role == "exact_clause"
        if relevant and circ_p.chunk_id not in used_ids:
            notes.append(amendment_sentence(a, clause_p, circ_p))
            for l in (clause_p.label, circ_p.label):
                if l not in used:
                    used.append(l)
    for c in result.conflicts:
        pa, pb = by_id[c.a["chunk_id"]], by_id[c.b["chunk_id"]]
        if not (pa.chunk_id in used_ids and pb.chunk_id in used_ids):
            notes.append(conflict_sentence(c, pa, pb))
            for l in (pa.label, pb.label):
                if l not in used:
                    used.append(l)
    if notes:
        text = text.rstrip() + "\n\n" + "\n".join(notes)
    return text, used


def amendment_sentence(a, clause_p: Passage, circ_p: Passage) -> str:
    if a.old_text and a.new_text:
        change = f'"{a.old_text}" now reads "{a.new_text}"'
    else:
        change = "see the circular for the amended wording"
    return (f"Note: clause {a.clause} of {a.target_title} was amended by {circ_p.doc_title.split(':')[0]} "
            f"with effect from {a.effective_date}; {change} [{clause_p.label}][{circ_p.label}].")


def conflict_sentence(c, pa: Passage, pb: Passage) -> str:
    return (f"Note: the documents disagree on {c.topic}. {pa.doc_title} (dated {c.a['date']}) gives {c.a['value']} "
            f"[{pa.label}], while {pb.doc_title} (dated {c.b['date']}) gives {c.b['value']} [{pb.label}]. "
            f"They have the same rank and neither amends the other, so both are shown [{pa.label}][{pb.label}].")


# ----------------------------------------------------- answer without a model --
def extractive_answer(conn, result: SearchResult) -> str:
    """Deterministic fallback used when no LLM is configured or the LLM fails:
    quotes the best-matching sentences with their citations."""
    by_id = _by_id(result)
    weights = term_weights(conn, result.query)
    core = [p for p in result.passages if p.role in ("retrieved", "exact_clause")]
    if not core:
        return NOT_FOUND_TOKEN
    lines = []
    primary = core[0]
    if primary.role != "exact_clause":
        # the best-covering of the top three passages leads the answer
        primary = max(core[:3], key=lambda p: (weighted_overlap(weights, [p]), -core.index(p)))
    if primary.role == "exact_clause":
        for p in [x for x in core if x.role == "exact_clause"][:3]:
            title = re.sub(r"^\d+(\.\d+)*\s*", "", p.text.split(".")[0]).strip()
            lines.append(f"Clause {p.clause_no} ({title}) of the {p.doc_title} is quoted word for word below [{p.label}].")
    elif primary.kind == "table" and primary.matched_rows:
        pass
    else:
        sents = [s for s in split_sentences(primary.text) if len(s.split()) >= 6] or split_sentences(primary.text)
        scored = sorted(sents, key=lambda s: -text_overlap(weights, s))
        amends = sorted([a for a in result.amendments if a.clause_chunk_id == primary.chunk_id
                         and a.old_text and a.new_text], key=lambda a: a.effective_date)
        for s in scored[:2]:
            flat = " ".join(s.split())
            applied = []
            for a in amends:                          # apply circulars in date order: the latest wins
                old = " ".join(a.old_text.split())
                if old in flat:
                    flat = flat.replace(old, " ".join(a.new_text.split()))
                    applied.append(a)
            if applied:
                last = applied[-1]
                labels = "".join(f"[{by_id[a.circular_chunk_id].label}]" for a in applied)
                lines.append(f"As amended by {', '.join(a.circular_code for a in applied)} (in force from "
                             f"{last.effective_date}): {flat} [{primary.label}]{labels}")
            else:
                lines.append(f"{flat} [{primary.label}]")
    for p in core:
        if p.matched_rows:
            for r in p.matched_rows[:2]:
                cells = "; ".join(f"{h}: {v}" for h, v in zip(p.table["header"], r))
                lines.append(f"{p.table.get('caption') or 'The table'} gives: {cells} [{p.label}]")
            break
    # a second document that is also a strong match
    for p in core[:3]:
        if p is not primary and p.code != primary.code and weighted_overlap(weights, [p]) >= 0.6 and not p.matched_rows:
            best = max(split_sentences(p.text), key=lambda s: text_overlap(weights, s))
            lines.append(f"{p.doc_title}: {best} [{p.label}]")
            break
    return "\n".join(lines) or NOT_FOUND_TOKEN


# ------------------------------------------------------------------ payload --
def passage_card(p: Passage) -> dict:
    return {"label": p.label, "chunk_id": p.chunk_id, "doc_id": p.doc_id, "code": p.code, "version": p.version,
            "doc_title": p.doc_title, "doc_type": p.doc_type, "page": p.page_no, "page_end": p.page_end,
            "clause": p.clause_no, "issue_date": p.issue_date, "effective_date": p.effective_date,
            "package": p.package, "role": p.role, "text": p.text, "kind": p.kind}


def build_payload(result: SearchResult, text: str, used: list[str], uncited: list[str], not_found: bool) -> dict:
    by_label = {p.label: p for p in result.passages}
    by_id = _by_id(result)
    payload = {
        "type": "not_found" if not_found else "answer",
        "answer": "" if not_found else text,
        "citations": {l: passage_card(by_label[l]) for l in used if l in by_label},
        "uncited_sentences": [] if not_found else uncited,
        "as_on": result.as_on,
        "coverage": round(result.coverage, 3),
    }
    if not_found:
        payload["closest"] = [passage_card(p) for p in result.passages if p.role == "retrieved"][:3]
        return payload
    payload["amendments"] = []
    for a in result.amendments:
        cp, op = by_id.get(a.circular_chunk_id), by_id.get(a.clause_chunk_id)
        if cp and op and (cp.label in used or op.label in used):
            payload["amendments"].append({**asdict(a), "clause_label": op.label, "circular_label": cp.label})
            for l in (op.label, cp.label):
                payload["citations"].setdefault(l, passage_card(by_label[l]))
    exact = [p for p in result.passages if p.role == "exact_clause"]
    if exact:
        payload["verbatim"] = [{"label": p.label, "clause": p.clause_no, "doc_title": p.doc_title, "page": p.page_no,
                                "text": " ".join(p.text.split())} for p in exact[:4]]
        for p in exact[:4]:
            payload["citations"].setdefault(p.label, passage_card(p))
    rows = [p for p in result.passages if p.matched_rows and p.label in used]
    if rows:
        payload["table_rows"] = [{"label": p.label, "doc_title": p.doc_title, "page": p.page_no,
                                  "caption": p.table.get("caption"), "header": p.table["header"],
                                  "rows": p.matched_rows, "column": p.matched_column} for p in rows]
    if result.conflicts:
        payload["conflicts"] = []
        for c in result.conflicts:
            pa, pb = by_id[c.a["chunk_id"]], by_id[c.b["chunk_id"]]
            payload["conflicts"].append({"topic": c.topic, "a": {**c.a, "label": pa.label}, "b": {**c.b, "label": pb.label}})
            for p in (pa, pb):
                payload["citations"].setdefault(p.label, passage_card(p))
    return payload


# --------------------------------------------------------------- small talk --
GREETING_RE = re.compile(
    r"^\s*(hi+|hii+|hello+|hey+|hola|namaste|namaskar|good\s+(morning|afternoon|evening)|yo|sup|hlo|helo)\b[\s!.,?]*"
    r"(there|bot|assistant|team)?[\s!.,?]*$", re.I)
THANKS_RE = re.compile(r"^\s*(thanks?|thank\s+you|thx|ty|ok(ay)?|cool|great|nice|got\s+it|bye|goodbye)\b[\s!.,]*\w*[\s!.]*$", re.I)
HELP_RE = re.compile(
    r"^\s*(help|what\s+can\s+you\s+do|who\s+are\s+you|what\s+are\s+you|how\s+(do|can)\s+i\s+use\s+(you|this)|"
    r"what\s+do\s+you\s+do)\b[\s?!.]*$", re.I)

HELP_TEXT = ("I answer questions about the project documents (contract, specification, quality manual, circulars, "
             "minutes and letters). Every statement I make is cited to a document and page, and clicking a citation "
             "opens the PDF at that spot. When a circular has amended a clause, I give the amended rule. If the "
             "documents don't answer a question, I say so instead of guessing.")


GREETING_PREFIX_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|namaste|good\s+(morning|afternoon|evening)|dear\s+\w+|please)\b[\s,!.:-]*", re.I)


def strip_greeting(message: str) -> str:
    """'hi, what is ...' -> 'what is ...' so the greeting does not skew search."""
    rest = GREETING_PREFIX_RE.sub("", message, count=1)
    return rest if len(rest.split()) >= 2 else message


def small_talk_reply(message: str, user) -> str | None:
    """Greetings, thanks and 'what can you do' get a fixed reply. They are not
    questions about the documents, so they make no factual claim to cite."""
    m = message.strip()
    if len(m) > 60:
        return None
    if GREETING_RE.match(m):
        return f"Hello {user.display_name}! {HELP_TEXT}"
    if HELP_RE.match(m):
        return HELP_TEXT
    if THANKS_RE.match(m):
        return "You're welcome. Ask me anything else about the project documents."
    return None


SMALL_TALK_EXAMPLES = [
    "What is the compaction requirement for WMM?",
    "What does clause 13.3 say?",
    "How often should field density be tested on WMM?",
    "Which quarry is approved for PKG-3 and what is its Los Angeles abrasion value?",
]


# --------------------------------------------------------------------- run --
def answer_question(conn, user, message: str, history: list[dict], as_on: str | None, llm) -> Iterator[dict]:
    """Generator of events: {"type":"status"|"token"|"final", ...}."""
    t0 = time.time()
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    reply = small_talk_reply(message, user)
    if reply:
        yield {"type": "token", "text": reply}
        yield {"type": "final", "payload": {
            "type": "chat", "answer": reply, "examples": SMALL_TALK_EXAMPLES, "citations": {},
            "uncited_sentences": [], "dropped_sentences": [], "as_on": as_on, "coverage": None,
            "standalone_query": message, "note": None, "model": None, "usage": usage, "cost_usd": 0.0,
            "latency_ms": int((time.time() - t0) * 1000), "retrieved": []}}
        return
    message = strip_greeting(message)

    def add_usage(u):
        usage["prompt_tokens"] += int(u.get("prompt_tokens") or 0)
        usage["completion_tokens"] += int(u.get("completion_tokens") or 0)

    query, u = standalone_query(llm, history, message)
    add_usage(u)
    yield {"type": "status", "stage": "searching", "standalone_query": query}
    result = search(conn, user, query, as_on)
    label_passages(result)
    yield {"type": "status", "stage": "retrieved", "passages": len(result.passages),
           "coverage": round(result.coverage, 3)}

    has_exact = any(p.role == "exact_clause" for p in result.passages)
    text, note, model_used = "", None, None
    gate = GATE_COVERAGE if llm else EXTRACTIVE_COVERAGE
    if result.coverage < gate and not has_exact:
        text = NOT_FOUND_TOKEN
    elif llm is not None:
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for h in history[-4:]:
            msgs.append({"role": h["role"], "content": h["content"][:600]})
        # The model gets the rewritten, self-contained question; a bare follow-up such as
        # "and for DBM?" on its own made some models answer NOT_FOUND.
        question = query if query != message else message
        followup = (f'\n(The user typed "{message}" as a follow-up; answer the question above.)'
                    if query != message else "")
        msgs.append({"role": "user", "content": f"Sources:\n\n{build_sources(result)}\n\nQuestion: {question}{followup}"})
        try:
            buf = []
            for delta in llm.stream(msgs):
                buf.append(delta)
                yield {"type": "token", "text": delta}
            text = "".join(buf)
            log.info("LLM raw answer (%d chars): %r", len(text), text[:600])
            add_usage(llm.last_usage or {"prompt_tokens": sum(len(m["content"]) for m in msgs) // 4,
                                         "completion_tokens": len(text) // 4})
            model_used = llm.name
        except (LLMError, Exception) as exc:  # network, key, quota ... -> still answer
            note = f"The language model could not be reached ({str(exc)[:160]}); showing an extractive answer."
            yield {"type": "reset"}
            text = extractive_answer(conn, result)
            if result.coverage < EXTRACTIVE_COVERAGE and not has_exact:
                text = NOT_FOUND_TOKEN
    else:
        text = extractive_answer(conn, result)
        for i in range(0, len(text), 24):          # stream the extractive answer too
            yield {"type": "token", "text": text[i:i + 24]}
        model_used = "extractive (no LLM configured)"

    def finalize(t: str):
        """Citation and number checks. Returns (text, used, uncited, dropped, not_found)."""
        if t.strip().upper().startswith(NOT_FOUND_TOKEN) or not t.strip():
            return t, [], [], [], True
        t, u, unc = validate_citations(t, result)
        t, drp = drop_ungrounded(t, result, query + " " + message)
        t, u, unc = validate_citations(t, result)
        if not u:                                     # an answer with no valid citation is not an answer
            log.info("answer rejected: no valid citation; dropped=%d", len(drp))
            return t, [], [], drp, True
        t, u = enforce_rules(t, result, u)
        t, u, unc = validate_citations(t, result)
        return t, u, unc, drp, False

    text, used, uncited, dropped, not_found = finalize(text)
    # The model declined (or gave no usable citation) although retrieval matched the question
    # strongly: show the best matching passage, quoted with its citation, instead of "not found".
    if not_found and model_used and llm is not None and (result.coverage >= STRONG_COVERAGE or has_exact):
        ex = extractive_answer(conn, result)
        t2, u2, unc2, d2, nf2 = finalize(ex)
        if not nf2:
            log.info("model declined at coverage %.2f; showing extractive answer", result.coverage)
            text, used, uncited, dropped, not_found = t2, u2, unc2, d2, False
            note = "The model did not give a cited answer, so the best matching passage is quoted instead."
            yield {"type": "reset"}
    payload = build_payload(result, text, used, uncited, not_found)
    payload["standalone_query"] = query
    payload["dropped_sentences"] = dropped
    payload["note"] = note
    payload["model"] = model_used
    payload["latency_ms"] = int((time.time() - t0) * 1000)
    payload["usage"] = usage
    payload["cost_usd"] = round(usage["prompt_tokens"] / 1e6 * config.PRICE_IN_PER_1M
                                + usage["completion_tokens"] / 1e6 * config.PRICE_OUT_PER_1M, 6)
    payload["retrieved"] = [passage_card(p) for p in result.passages]
    yield {"type": "final", "payload": payload}
