"""Minimal client for any OpenAI-compatible chat endpoint, with streaming.

Works with OpenAI, Groq, Google Gemini (OpenAI-compatible endpoint),
OpenRouter, Together, and a local Ollama server (http://ollama:11434/v1).
"""
from __future__ import annotations

import json
from typing import Iterator

import requests

from . import config


class LLMError(RuntimeError):
    pass


class OpenAICompatLLM:
    def __init__(self, base_url: str | None = None, model: str | None = None, key: str | None = None):
        self.base_url = (base_url or config.LLM_BASE_URL).rstrip("/")
        self.model = model or config.LLM_MODEL
        self.key = key if key is not None else config.LLM_API_KEY
        self.last_usage: dict = {}

    @property
    def name(self) -> str:
        return self.model

    def _headers(self):
        h = {"Content-Type": "application/json"}
        if self.key:
            h["Authorization"] = f"Bearer {self.key}"
        return h

    def _extra(self) -> dict:
        return {"reasoning_effort": config.LLM_REASONING_EFFORT} if config.LLM_REASONING_EFFORT else {}

    def complete(self, messages: list[dict], max_tokens: int = 600) -> str:
        r = requests.post(f"{self.base_url}/chat/completions", headers=self._headers(), timeout=config.LLM_TIMEOUT,
                          json={"model": self.model, "messages": messages, "temperature": 0,
                                "max_tokens": max_tokens, **self._extra()})
        if r.status_code >= 400:
            raise LLMError(f"LLM returned HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        self.last_usage = data.get("usage") or {}
        return data["choices"][0]["message"]["content"] or ""

    def stream(self, messages: list[dict], max_tokens: int | None = None) -> Iterator[str]:
        self.last_usage = {}
        body = {"model": self.model, "messages": messages, "temperature": config.LLM_TEMPERATURE,
                "max_tokens": max_tokens or config.LLM_MAX_TOKENS, "stream": True,
                "stream_options": {"include_usage": True}, **self._extra()}
        r = requests.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=body,
                          stream=True, timeout=config.LLM_TIMEOUT)
        if r.status_code == 400 and "stream_options" in r.text:      # providers that reject it
            body.pop("stream_options")
            r = requests.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=body,
                              stream=True, timeout=config.LLM_TIMEOUT)
        if r.status_code >= 400:
            raise LLMError(f"LLM returned HTTP {r.status_code}: {r.text[:300]}")
        r.encoding = "utf-8"
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except json.JSONDecodeError:
                continue
            if obj.get("usage"):
                self.last_usage = obj["usage"]
            for ch in obj.get("choices") or []:
                delta = (ch.get("delta") or {}).get("content")
                if delta:
                    yield delta


def get_llm():
    return OpenAICompatLLM() if config.llm_enabled() else None
