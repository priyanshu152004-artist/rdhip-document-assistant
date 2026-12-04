"""Small text helpers shared by search, chunking and answering."""
from __future__ import annotations

import re

# Project abbreviations -> full words.  Applied to both documents and queries
# so "WMM" and "wet mix macadam" meet in keyword and vector space.
ABBREVIATIONS = {
    "wmm": "wet mix macadam",
    "gsb": "granular sub-base",
    "dbm": "dense bituminous macadam",
    "bc": "bituminous concrete",
    "mdd": "maximum dry density",
    "omc": "optimum moisture content",
    "cbr": "california bearing ratio",
    "ipc": "interim payment certificate",
    "eot": "extension of time",
    "mom": "minutes of meeting",
    "hmp": "hot mix plant",
    "rfi": "request for inspection",
    "ncr": "non-conformance report",
    "gcc": "general conditions of contract",
    "dlp": "defects liability period",
    "hse": "health and safety",
}
LAYERS = ["embankment", "subgrade", "gsb", "wmm", "dbm", "bc"]
LAYER_NAMES = {
    "embankment": "embankment", "subgrade": "subgrade",
    "gsb": "GSB", "granular sub-base": "GSB", "granular subbase": "GSB",
    "wmm": "WMM", "wet mix macadam": "WMM",
    "dbm": "DBM", "dense bituminous macadam": "DBM",
    "bc": "BC", "bituminous concrete": "BC",
}

STOPWORDS = set("""a an the of to in on for and or is are was were be been by with as at from that this these those it its
what which who whom whose when where why how does do did can could shall should will would may might must
please tell me about any there their they than then also per under over into upon our we you your i
say says said give show list find according document documents rule rules requirement requirements
many much need needed needs long often kind sort mention mentioned explain describe""".split())

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.+][0-9]+)*", re.I)
CLAUSE_REF_RE = re.compile(r"\b(\d{1,2}(?:\.\d{1,3}){1,4})\b")
DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "")]


def expand_abbreviations(text: str) -> str:
    def rep(m):
        w = m.group(0)
        full = ABBREVIATIONS.get(w.lower())
        return f"{w} ({full})" if full else w
    return re.sub(r"\b[A-Za-z]{2,4}\b", rep, text or "")


def content_terms(text: str) -> list[str]:
    """Meaningful query terms (no stop-words), abbreviations expanded."""
    out = []
    for t in tokenize(expand_abbreviations(text)):
        if t in STOPWORDS or len(t) < 2 and not t.isdigit():
            continue
        out.append(t)
    return list(dict.fromkeys(out))


def stem(t: str) -> str:
    """Light suffix stripping so insure/insured/insurance or compact/compaction meet."""
    for suf in ("ances", "ance", "ation", "ions", "ion", "ing", "ies", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            t = t[: -len(suf)]
            break
    if len(t) > 4 and t.endswith("e"):
        t = t[:-1]
    return t


def clause_refs(text: str) -> list[str]:
    """Clause numbers named in a question ("clause 13.3", "Sub-Clause 14.7")."""
    refs = CLAUSE_REF_RE.findall(text or "")
    # ignore decimals that are obviously quantities ("4.5 per cent", "0.05%")
    out = []
    for r in refs:
        after = text[text.find(r) + len(r):][:12].lower()
        if re.match(r"\s*(per\s*cent|%|kg|mm|m\b|km|crore|lakh|kn)", after):
            continue
        out.append(r)
    return list(dict.fromkeys(out))


def find_layers(text: str) -> list[str]:
    t = (text or "").lower()
    found = []
    for k, v in LAYER_NAMES.items():
        if re.search(r"\b" + re.escape(k) + r"\b", t) and v not in found:
            found.append(v)
    return found


ABBREV_END = re.compile(r"(?:\b(?:No|Nos|Km|km|cl|Cl|p|pp|e\.g|i\.e|viz|vs|Rs|approx|Sr|Dr|Mr|Ms|St)\.|\b[A-Z]\.)$")


def split_sentences(text: str) -> list[str]:
    # a numbered list item on a new line ("\n2. Sitapur quarry") always starts a new sentence
    blocks = re.split(r"\n(?=\s*\d{1,2}\.\s+[A-Z])", text or "")
    parts = []
    for b in blocks:
        b = re.sub(r"\s+", " ", b).strip()
        parts.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"(\[])", b))
    out: list[str] = []
    for p in parts:
        if out and (ABBREV_END.search(out[-1]) or re.fullmatch(r"\d{1,2}\.", out[-1])):      # "Meeting No. 05" is one sentence
            out[-1] += " " + p
        elif p:
            out.append(p)
    return out
