"""Provider-independent LLM client: stored-response replay, schema validation, tracing, usage.

Every live response is also stored under a hash of (prompt version, task, system prompt, input
parts, schema), so a finished run can be replayed exactly. The provider and model are NOT part of
the key; the stored record names the provider and model that produced it.

Modes:
  live    - call the models for every request (default). Stored responses are written, never read.
  resume  - reuse stored responses where they exist and call the models for the rest; for finishing
            a long run that stopped on free-tier quotas.
  replay  - stored responses only, for reproducing a finished run without keys or network. A missing
            response raises StoredResponseMissing; nothing is ever substituted for a model answer.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .data import REPO_ROOT
from .providers import Image
from .router import AllQuotasExhausted, Router

CODE_DIR = REPO_ROOT / "code"
CONFIG_PATH = CODE_DIR / "config" / "llm.json"
PROVIDERS_PATH = CODE_DIR / "config" / "providers.json"
CACHE_DIR = CODE_DIR / "llm_cache"
USAGE_DIR = CODE_DIR / "llm_usage"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


MODES = ("live", "resume", "replay")


class StoredResponseMissing(RuntimeError):
    """--llm-mode replay found no stored response for a call (the input differs from the stored run)."""


@dataclass
class MediaPart:
    """A dataset image, or a video window (seconds) that is sent as a few JPEG keyframes."""
    path: Path
    start_s: float | None = None
    end_s: float | None = None

    def fingerprint(self) -> dict:
        return {"media_sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
                "start_s": self.start_s, "end_s": self.end_s}

    @property
    def is_video(self) -> bool:
        return self.path.suffix.lower() in (".mp4", ".mov", ".webm")

    def frames(self, max_side: int = 640) -> list[tuple[float | None, Image]]:
        """(time in seconds, JPEG) pairs: the image itself, or video frames from the window.

        A window gives 3 frames (just after its start, its middle, just before its end); the whole
        video gives up to 6 evenly spaced frames. Times are from the start of the original video."""
        from PIL import Image as PILImage
        frames = []
        if self.is_video:
            import cv2
            cap = cv2.VideoCapture(str(self.path))
            dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30)
            s = max(0.0, self.start_s or 0.0)
            e = min(self.end_s if self.end_s is not None else dur, dur)
            if self.start_s is None and self.end_s is None:
                n = max(2, min(6, int(dur // 2) + 1))
                times = [round(s + 0.1 + (e - s - 0.2) * k / (n - 1), 2) for k in range(n)]
            else:
                times = sorted({round(s + 0.1, 2), round((s + e) / 2, 2), round(max(s, e - 0.1), 2)})
            for t in times:
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
                ok, frame = cap.read()
                if ok:
                    frames.append((t, PILImage.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))))
            cap.release()
            if not frames:
                raise RuntimeError(f"no frames could be read from {self.path.name} {s:g}-{e:g}s")
        else:
            frames.append((None, PILImage.open(self.path).convert("RGB")))
        out = []
        for t, im in frames:
            im.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=80)
            out.append((t, Image(buf.getvalue())))
        return out

    def api_parts(self) -> list:
        """Image parts for the model, each video frame preceded by its time label."""
        out: list = []
        for t, img in self.frames():
            if t is not None:
                out.append(f"Frame at {int(t // 60):02d}:{t % 60:04.1f}")
            out.append(img)
        return out


@dataclass
class Usage:
    calls: int = 0
    cache_hits: int = 0
    invalid_attempts: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    by_task: dict = field(default_factory=dict)
    by_model: dict = field(default_factory=dict)

    def add(self, task: str, meta: dict) -> None:
        model_key = f"{meta.get('provider', '?')}/{meta.get('model', '?')}"
        buckets = [self.__dict__, self.by_task.setdefault(task, {}), self.by_model.setdefault(model_key, {})]
        for b in buckets:
            for k in ("calls", "cache_hits", "invalid_attempts", "input_tokens", "output_tokens", "thinking_tokens"):
                b.setdefault(k, 0)
            b["cache_hits" if meta.get("cache_hit") else "calls"] += 1
            if meta.get("invalid_json"):  # a real API call whose reply failed the schema: tokens still spent
                b["invalid_attempts"] += 1
            if not meta.get("cache_hit"):
                b["input_tokens"] += meta.get("input_tokens", 0)
                b["output_tokens"] += meta.get("output_tokens", 0)
                b["thinking_tokens"] += meta.get("thinking_tokens", 0)


def payload_version(cfg: dict, task: str) -> str:
    return cfg.get("prompt_versions", {}).get(task, cfg["prompt_version"])


class LLMClient:
    def __init__(self, mode: str = "live", trace_path: Path | None = None, router: Router | None = None):
        if mode not in MODES:
            raise ValueError(f"unknown LLM mode {mode!r}; expected one of {MODES}")
        self.mode = mode
        self.cfg = load_json(CONFIG_PATH)
        self.trace_path = trace_path
        self.usage = Usage()
        self._lock = threading.Lock()
        self._router = router
        self._key_locks: dict[str, threading.Lock] = {}
        self._answered: dict[str, tuple[str, dict]] = {}   # key -> (response text, meta), this run only

    @property
    def router(self) -> Router:
        with self._lock:  # one router per client, fully resolved before any thread uses it
            if self._router is None:
                load_dotenv()
                router = Router(load_json(PROVIDERS_PATH), USAGE_DIR)
                router.resolve()
                self._router = router
        return self._router

    def cache_key(self, task: str, system: str, parts: list, schema: type[BaseModel]) -> str:
        payload = {"prompt_version": self.cfg.get("prompt_versions", {}).get(task, self.cfg["prompt_version"]), "task": task, "system": system,
                   "parts": [p if isinstance(p, str) else p.fingerprint() for p in parts],
                   "schema": schema.model_json_schema()}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]

    def generate(self, task: str, system: str, parts: list, schema: type[BaseModel],
                 case_id: str | None = None) -> BaseModel:
        """Return the model's validated answer. Raises instead of ever returning a substitute.

        Identical inputs within one run (e.g. two cases inspecting the same video window at the same time)
        get one model call: the others wait for it and reuse its answer, so every case of a run sees the
        same answer and the stored response is the one the run used."""
        key = self.cache_key(task, system, parts, schema)
        with self._lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            if key in self._answered:
                text, meta = self._answered[key]
                self._record(task, case_id, key, {**meta, "cache_hit": True, "reused_in_run": True})
                return schema.model_validate_json(text)
            return self._generate(task, system, parts, schema, case_id, key)

    def _generate(self, task, system, parts, schema, case_id, key):
        path = CACHE_DIR / task / f"{key}.json"
        if self.mode in ("resume", "replay") and path.exists():
            stored = json.loads(path.read_text(encoding="utf-8"))
            self._answered[key] = (stored["response_text"], stored["meta"])
            self._record(task, case_id, key, {**stored["meta"], "cache_hit": True})
            return schema.model_validate_json(stored["response_text"])
        if self.mode == "replay":
            raise StoredResponseMissing(f"--llm-mode replay: no stored response for task '{task}' of {case_id} "
                                        f"(key {key}); run with --llm-mode live to call the models")

        api_parts: list = []
        for p in parts:
            api_parts.extend(p.api_parts() if isinstance(p, MediaPart) else [p])
        est = sum(len(p) // 3 for p in api_parts if isinstance(p, str)) + 600 * sum(isinstance(p, Image) for p in api_parts) \
            + len(system) // 3 + len(json.dumps(schema.model_json_schema())) // 3
        last = None
        failed_models: list[str] = []
        for attempt in range(2):
            text, meta = self.router.call(task, system, api_parts, schema.model_json_schema(), est,
                                          seed=self.cfg.get("seed"), exclude=failed_models)
            try:
                obj = schema.model_validate_json(text)
            except ValidationError as exc:
                last = exc
                self._record(task, case_id, key, {**meta, "cache_hit": False, "invalid_json": True,
                                                  "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
                failed_models.append(meta["model_ref"])
                api_parts = api_parts + [f"Your previous reply was not valid for the schema ({exc.errors()[:2]}). "
                                         "Reply again with only the JSON object."]
                continue
            meta = {**meta, "cache_hit": False, "attempt": attempt + 1, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"task": task, "case_id": case_id, "key": key,
                                        "prompt_version": payload_version(self.cfg, task), "meta": meta,
                                        "response_text": text}, ensure_ascii=False, indent=1),
                            encoding="utf-8", newline="\n")
            self._answered[key] = (text, meta)
            self._record(task, case_id, key, meta)
            return obj
        raise RuntimeError(f"{task} for {case_id}: invalid JSON twice: {last}")

    def _record(self, task: str, case_id: str | None, key: str, meta: dict) -> None:
        with self._lock:
            self.usage.add(task, meta)
            if self.trace_path:
                self.trace_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.trace_path, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps({"case_id": case_id, "task": task, "key": key, **meta}) + "\n")


__all__ = ["LLMClient", "MediaPart", "AllQuotasExhausted", "StoredResponseMissing", "MODES", "load_dotenv"]
