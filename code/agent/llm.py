"""Gemini client with stored-response replay, schema validation and per-call tracing.

Reproducibility: every response is stored under a hash of (model, prompt version, task,
system prompt, input parts, schema, generation settings). The default mode replays stored
responses and only calls the API on a miss, so a rerun with the same inputs reproduces the
same outputs without network access.

Modes:
  replay  - use the stored response; call the API on a miss (needs GEMINI_API_KEY)
  refresh - always call the API and overwrite the stored response
  offline - never call the API; a miss returns None so the caller uses its deterministic fallback
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from .data import REPO_ROOT

CODE_DIR = REPO_ROOT / "code"
CONFIG_PATH = CODE_DIR / "config" / "llm.json"
CACHE_DIR = CODE_DIR / "llm_cache"


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Minimal .env reader (KEY=VALUE lines) so the key can live in a git-ignored file."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():  # tolerate a BOM from Windows editors
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class MediaPart:
    """An image or video from dataset/media, optionally clipped to a time window (seconds)."""
    path: Path
    mime_type: str
    start_s: float | None = None
    end_s: float | None = None

    def fingerprint(self) -> dict:
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        return {"media_sha256": digest, "mime": self.mime_type, "start_s": self.start_s, "end_s": self.end_s}


@dataclass
class Usage:
    calls: int = 0
    cache_hits: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    by_task: dict = field(default_factory=dict)

    def add(self, task: str, meta: dict) -> None:
        bucket = self.by_task.setdefault(task, {"calls": 0, "cache_hits": 0, "input_tokens": 0,
                                                "output_tokens": 0, "thinking_tokens": 0})
        for target in (self.__dict__, bucket):
            if meta.get("cache_hit"):
                target["cache_hits"] += 1
            else:
                target["calls"] += 1
            target["input_tokens"] += meta.get("input_tokens", 0)
            target["output_tokens"] += meta.get("output_tokens", 0)
            target["thinking_tokens"] += meta.get("thinking_tokens", 0)


class LLMUnavailable(RuntimeError):
    pass


class QuotaExhausted(LLMUnavailable):
    """The provider's quota is used up (e.g. a daily free-tier limit); retrying now cannot help."""


class GeminiClient:
    def __init__(self, mode: str = "replay", config: dict | None = None, trace_path: Path | None = None):
        if mode not in ("replay", "refresh", "offline"):
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode
        self.cfg = config or load_config()
        self.model = self.cfg["model"]
        self.trace_path = trace_path
        self.usage = Usage()
        self._lock = threading.Lock()
        self._client = None

    # ---- API client -------------------------------------------------------------------------
    def _api(self):
        if self._client is None:
            _load_dotenv()
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise LLMUnavailable("GEMINI_API_KEY is not set (environment variable or repo-root .env)")
            from google import genai
            self._client = genai.Client(api_key=key)
        return self._client

    def thinking_level(self, task: str) -> str:
        return self.cfg.get("thinking_level_by_task", {}).get(task, self.cfg.get("thinking_level", "LOW"))

    def _gen_config(self, task: str, system: str, schema: type[BaseModel]):
        from google.genai import types
        return types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            seed=self.cfg.get("seed"),
            temperature=self.cfg.get("temperature"),
            max_output_tokens=self.cfg.get("max_output_tokens"),
            thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level(task)),
        )

    @staticmethod
    def _to_parts(parts: list[str | MediaPart]):
        from google.genai import types
        out = []
        for p in parts:
            if isinstance(p, str):
                out.append(types.Part.from_text(text=p))
                continue
            part = types.Part.from_bytes(data=p.path.read_bytes(), mime_type=p.mime_type)
            if p.start_s is not None or p.end_s is not None:
                part.video_metadata = types.VideoMetadata(
                    start_offset=f"{p.start_s or 0:g}s" if p.start_s is not None else None,
                    end_offset=f"{p.end_s:g}s" if p.end_s is not None else None)
            out.append(part)
        return out

    # ---- public -----------------------------------------------------------------------------
    def cache_key(self, task: str, system: str, parts: list[str | MediaPart], schema: type[BaseModel]) -> str:
        payload = {
            "provider": "gemini", "model": self.model, "prompt_version": self.cfg["prompt_version"],
            "task": task, "system": system,
            "parts": [p if isinstance(p, str) else p.fingerprint() for p in parts],
            "schema": schema.model_json_schema(),
            "settings": {"thinking_level": self.thinking_level(task),
                         **{k: self.cfg.get(k) for k in ("seed", "temperature", "max_output_tokens")}},
        }
        blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:32]

    def generate(self, task: str, system: str, parts: list[str | MediaPart], schema: type[BaseModel],
                 case_id: str | None = None) -> BaseModel | None:
        """Return a validated schema object, or None in offline mode on a cache miss."""
        key = self.cache_key(task, system, parts, schema)
        path = CACHE_DIR / task / f"{key}.json"
        if self.mode != "refresh" and path.exists():
            stored = json.loads(path.read_text(encoding="utf-8"))
            obj = schema.model_validate_json(stored["response_text"])
            self._record(task, case_id, key, {**stored["meta"], "cache_hit": True})
            return obj
        if self.mode == "offline":
            self._record(task, case_id, key, {"cache_hit": False, "skipped": "offline"})
            return None

        api = self._api()
        config = self._gen_config(task, system, schema)
        contents = self._to_parts(parts)
        last_err = None
        for attempt in range(1, int(self.cfg.get("max_attempts", 3)) + 1):
            started = time.time()
            try:
                resp = api.models.generate_content(model=self.model, contents=contents, config=config)
                text = resp.text or ""
                obj = schema.model_validate_json(text)
            except ValidationError as exc:
                last_err = exc
                contents = contents + self._to_parts(
                    [f"Your previous reply did not match the required JSON schema: {exc.errors()[:3]}. "
                     "Reply again with JSON that matches the schema exactly."])
                continue
            except Exception as exc:  # network or API error: back off and retry
                last_err = exc
                text = str(exc)
                if "RESOURCE_EXHAUSTED" in text or " 429" in text or text.startswith("429"):
                    if "PerDay" in text or "per day" in text.lower():
                        self._record(task, case_id, key, {"cache_hit": False, "skipped": "daily quota exhausted"})
                        raise QuotaExhausted(f"daily quota exhausted for {self.model}: {text[:300]}") from exc
                    time.sleep(60)  # per-minute limit: wait for the window to reset
                    continue
                time.sleep(min(2 ** attempt, 20))
                continue
            um = resp.usage_metadata
            meta = {
                "cache_hit": False, "attempt": attempt, "latency_s": round(time.time() - started, 2),
                "model_version": getattr(resp, "model_version", None) or self.model,
                "input_tokens": (um.prompt_token_count or 0) if um else 0,
                "output_tokens": (um.candidates_token_count or 0) if um else 0,
                "thinking_tokens": (um.thoughts_token_count or 0) if um else 0,
                "cached_input_tokens": (um.cached_content_token_count or 0) if um else 0,
            }
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"task": task, "case_id": case_id, "key": key, "model": self.model,
                                        "prompt_version": self.cfg["prompt_version"], "meta": meta,
                                        "response_text": text}, ensure_ascii=False, indent=1),
                            encoding="utf-8", newline="\n")
            self._record(task, case_id, key, meta)
            return obj
        raise RuntimeError(f"{task} for {case_id} failed after retries: {last_err}")

    def _record(self, task: str, case_id: str | None, key: str, meta: dict) -> None:
        with self._lock:
            if not meta.get("skipped"):
                self.usage.add(task, meta)
            if self.trace_path:
                self.trace_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.trace_path, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps({"case_id": case_id, "task": task, "key": key, **meta}) + "\n")
