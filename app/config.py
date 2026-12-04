"""All settings come from environment variables (see .env.example)."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


DATA_DIR = env("DATA_DIR", os.path.join(BASE_DIR, "data"))
DB_PATH = env("DB_PATH", os.path.join(DATA_DIR, "rag.db"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
SEED_DIR = env("SEED_DIR", os.path.join(BASE_DIR, "seed"))
SEED_ON_START = env("SEED_ON_START", "1") == "1"
# A database built at image build time (scripts/build_index.py). Copied into
# DATA_DIR on first start so hosts with throw-away disks start ready.
PREBUILT_DB = env("PREBUILT_DB", os.path.join(BASE_DIR, "prebuilt", "rag.db"))

JWT_SECRET = env("JWT_SECRET", "change-me-in-production")
JWT_HOURS = int(env("JWT_HOURS", "12"))

# ---- LLM: any OpenAI-compatible chat endpoint (OpenAI, Groq, Gemini, OpenRouter, Ollama) ----
LLM_BASE_URL = env("LLM_BASE_URL", "")            # e.g. https://api.groq.com/openai/v1
LLM_API_KEY = env("LLM_API_KEY", "")
LLM_MODEL = env("LLM_MODEL", "")                  # e.g. openai/gpt-oss-120b
LLM_TEMPERATURE = float(env("LLM_TEMPERATURE", "0.1"))
LLM_TIMEOUT = int(env("LLM_TIMEOUT", "120"))
# For reasoning models (e.g. openai/gpt-oss-120b): "low" keeps answers fast. Sent only when set.
LLM_REASONING_EFFORT = env("LLM_REASONING_EFFORT", "")
LLM_MAX_TOKENS = int(env("LLM_MAX_TOKENS", "2000"))
PRICE_IN_PER_1M = float(env("PRICE_IN_PER_1M", "0"))   # USD per 1M prompt tokens (for the cost screen)
PRICE_OUT_PER_1M = float(env("PRICE_OUT_PER_1M", "0"))

# ---- Embeddings: "fastembed" (local ONNX), "openai" (OpenAI-compatible /embeddings) or "hashing" ----
EMBEDDER = env("EMBEDDER", "fastembed")
EMBED_MODEL = env("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBED_BASE_URL = env("EMBED_BASE_URL", "")
EMBED_API_KEY = env("EMBED_API_KEY", "")

# ---- Retrieval ----
TOP_K = int(env("TOP_K", "6"))
CHUNK_MAX_CHARS = int(env("CHUNK_MAX_CHARS", "1100"))
OCR_DPI = int(env("OCR_DPI", "300"))
OCR_LANG = env("OCR_LANG", "eng")

# "Dev" mode lets the panel log in with the seeded demo users shown on the login page.
DEV_MODE = env("DEV_MODE", "1") == "1"


def llm_enabled() -> bool:
    """An LLM is used only when it is fully configured. A hosted endpoint
    without a key (e.g. render.yaml before a key is pasted) would fail on
    every question, so it counts as "no LLM": answers are extractive."""
    if not (LLM_BASE_URL and LLM_MODEL):
        return False
    local = any(h in LLM_BASE_URL for h in ("localhost", "127.0.0.1", "ollama", "host.docker.internal"))
    return bool(LLM_API_KEY) or local
