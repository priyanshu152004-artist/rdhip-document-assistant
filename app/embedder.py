"""Embedding back ends, all returning L2-normalised float32 vectors.

* fastembed  - local ONNX model (default BAAI/bge-small-en-v1.5); no key needed.
* openai     - any OpenAI-compatible /embeddings endpoint (OpenAI, Gemini, Ollama ...).
* hashing    - dependency-free fallback: hashed word unigrams + bigrams.  Used by
               the test-suite and when nothing else is available.
"""
from __future__ import annotations

import hashlib
import logging
import re
import threading

import numpy as np

from . import config
from .textutil import expand_abbreviations, tokenize

log = logging.getLogger("embedder")


class HashingEmbedder:
    name = "hashing-1024"
    dim = 1024

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        toks = tokenize(expand_abbreviations(text))
        feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
        for f in feats:
            h = int.from_bytes(hashlib.md5(f.encode()).digest()[:4], "little")
            v[h % self.dim] += 1.0 if (h >> 31) & 1 else -1.0
        v = np.sign(v) * np.log1p(np.abs(v))
        n = np.linalg.norm(v)
        return v / n if n else v

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.vstack([self._vec(t) for t in texts]) if texts else np.zeros((0, self.dim), np.float32)


class FastEmbedEmbedder:
    def __init__(self, model: str):
        import os
        from fastembed import TextEmbedding  # imported lazily
        self.model = TextEmbedding(model_name=model, cache_dir=os.environ.get("FASTEMBED_CACHE_PATH") or None)
        self.name = f"fastembed:{model}"

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 384), np.float32)
        arr = np.array(list(self.model.embed([expand_abbreviations(t) for t in texts])), dtype=np.float32)
        return arr / np.clip(np.linalg.norm(arr, axis=1, keepdims=True), 1e-9, None)


class OpenAIEmbedder:
    def __init__(self, base_url: str, model: str, key: str):
        self.base_url, self.model, self.key = base_url.rstrip("/"), model, key
        self.name = f"openai:{model}"

    def embed(self, texts: list[str]) -> np.ndarray:
        import requests
        out = []
        for i in range(0, len(texts), 64):
            batch = [expand_abbreviations(t) for t in texts[i:i + 64]]
            r = requests.post(f"{self.base_url}/embeddings", json={"model": self.model, "input": batch},
                              headers={"Authorization": f"Bearer {self.key}"} if self.key else {}, timeout=120)
            r.raise_for_status()
            out.extend(d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"]))
        arr = np.array(out, dtype=np.float32)
        return arr / np.clip(np.linalg.norm(arr, axis=1, keepdims=True), 1e-9, None)


_lock = threading.Lock()
_instance = {"e": None}


def get_embedder():
    with _lock:
        if _instance["e"] is None:
            choice = config.EMBEDDER
            e = None
            if choice == "fastembed":
                try:
                    e = FastEmbedEmbedder(config.EMBED_MODEL)
                except Exception as exc:  # package or model missing -> fall back
                    log.warning("fastembed unavailable (%s); using hashing embedder", exc)
            elif choice == "openai" and config.EMBED_BASE_URL:
                e = OpenAIEmbedder(config.EMBED_BASE_URL, config.EMBED_MODEL, config.EMBED_API_KEY)
            _instance["e"] = e or HashingEmbedder()
        return _instance["e"]


def set_embedder(e) -> None:
    with _lock:
        _instance["e"] = e


def to_blob(v: np.ndarray) -> bytes:
    return np.asarray(v, dtype=np.float32).tobytes()


def from_blob(b: bytes) -> np.ndarray:
    return np.frombuffer(b, dtype=np.float32)
