"""Quota-aware router across free-tier providers.

For each task it walks the route's ordered model list, skipping models that lack a key, lack a
required capability, were disabled (auth/402/gone) or would exceed a per-minute or per-day limit
(with a safety margin). Usage is persisted per provider/model/day so a resumed run respects what
earlier runs already spent. On a rate-limit or server error it falls back to the next compatible
model; when only per-minute windows are full it waits for the earliest one to reopen.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .providers import GeminiAdapter, OpenAICompatAdapter, ProviderError, cloudflare_account_id

MAX_WAIT_S = 90          # longest single sleep while waiting for a per-minute window
MAX_CALL_S = 15 * 60     # give up on one call after this long (waits included)
MIN_ERRORS = 6           # and after max(MIN_ERRORS, 3 x candidate models) provider errors


class AllQuotasExhausted(RuntimeError):
    """No model with free quota left today for a task. The run stops starting new cases."""


class ProviderUnavailable(AllQuotasExhausted):
    """Every candidate model kept failing (server errors, bad requests, empty output) or the call timed out."""


class Router:
    def __init__(self, config: dict, state_dir: Path, adapters: dict | None = None, clock=time.time,
                 sleep=time.sleep):
        self.cfg = config
        self.state_dir = state_dir
        self.state_path = state_dir / "quota_state.json"
        self.clock = clock
        self.sleep = sleep
        self.lock = threading.Lock()
        self.margin = float(config.get("safety_margin", 0.9))
        self.resolve_notes: list[str] = []
        self.state = self._load_state()
        self.adapters = adapters if adapters is not None else self._make_adapters()
        self.minute: dict[str, deque] = {}
        self.cooldown: dict[str, float] = {}   # scope -> time until which it is paused after a 429
        self.models: dict[str, dict] = {}   # "provider:alias" -> {"id", "caps", "quality", "limits"}

    # ---- setup ----------------------------------------------------------------------------------
    def _forget_if_key_changed(self, provider: str, key: str) -> None:
        """Usage counts belong to a key: when a provider's key changes, its saved counts no longer apply."""
        import hashlib
        fp = hashlib.sha256(key.strip().encode()).hexdigest()[:12]   # a fingerprint, never the key itself
        prints = self.state.setdefault("key_fingerprints", {})
        if prints.get(provider) not in (None, fp):
            for bucket in ("usage", "exhausted", "disabled"):
                for scope in [k for k in self.state[bucket] if k == provider or k.startswith(provider + ":")]:
                    del self.state[bucket][scope]
            self.resolve_notes.append(f"{provider}: API key changed; its saved usage and exhaustion were reset")
        prints[provider] = fp

    def _make_adapters(self) -> dict:
        out = {}
        for name, p in self.cfg["providers"].items():
            key = os.environ.get(p.get("api_key_env", ""), "")
            if not p.get("enabled") or not key:
                continue
            self._forget_if_key_changed(name, key)
            if p["kind"] == "gemini":
                out[name] = GeminiAdapter(key)
                continue
            base = p["base_url"]
            if "{account_id}" in base:
                try:
                    account = os.environ.get(p.get("account_env", ""), "") or cloudflare_account_id(key)
                except ProviderError as exc:
                    self.resolve_notes.append(f"{name}: could not find the account ({exc.kind}); provider skipped")
                    continue
                base = base.replace("{account_id}", account)
            out[name] = OpenAICompatAdapter(name, base, key, model_list=p.get("model_list", "openai"))
        return out

    def _load_state(self) -> dict:
        if self.state_path.exists():
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        return {"usage": {}, "disabled": {}, "exhausted": {}}

    def _save(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1, sort_keys=True), encoding="utf-8")
        for attempt in range(10):  # Windows can briefly lock the target (indexer, antivirus)
            try:
                tmp.replace(self.state_path)
                return
            except PermissionError:
                time.sleep(0.2 * (attempt + 1))
        self.state_path.write_text(tmp.read_text(encoding="utf-8"), encoding="utf-8")

    def resolve(self) -> dict:
        """Map each configured alias to a real model ID from the provider's live model list."""
        cache = self.state_dir / "model_lists.json"
        lists = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
        for name, adapter in self.adapters.items():
            if name in self.state["disabled"]:
                continue
            try:
                lists[name] = {"fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "models": adapter.list_models()}
            except ProviderError as exc:
                if exc.kind == "auth":
                    self.state["disabled"][name] = f"auth failed listing models: {exc}"[:200]
                self.resolve_notes.append(f"{name}: could not list models ({exc.kind}); using cached list if any")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(lists, indent=1), encoding="utf-8")
        for pname, p in self.cfg["providers"].items():
            if pname not in self.adapters or pname in self.state["disabled"] or pname not in lists:
                continue
            available = lists[pname]["models"]
            for alias, m in p["models"].items():
                rx = re.compile(m["match"])
                hits = [x for x in available if rx.search(x["id"])]
                if pname == "openrouter":
                    hits = [x for x in hits if x.get("free")]
                    if m.get("pick") == "image_input":
                        hits = [x for x in hits if "image" in (x.get("inputs") or [])]
                    hits.sort(key=lambda x: -(x.get("context") or 0))
                else:
                    hits.sort(key=lambda x: (len(x["id"]), x["id"]))
                if hits:
                    self.models[f"{pname}:{alias}"] = {"id": hits[0]["id"], "caps": set(m["caps"]),
                                                       "quality": m["quality"], "limits": m.get("limits", {})}
                else:
                    self.resolve_notes.append(f"{pname}:{alias}: no model matches {m['match']}")
        return {k: v["id"] for k, v in self.models.items()}

    # ---- accounting -----------------------------------------------------------------------------
    def _day(self, provider: str) -> str:
        tz = ZoneInfo(self.cfg["providers"][provider].get("reset_timezone", "UTC"))
        return datetime.fromtimestamp(self.clock(), tz).strftime("%Y-%m-%d")

    def _usage(self, scope: str, provider: str) -> dict:
        day = self._day(provider)
        u = self.state["usage"].setdefault(scope, {})
        if u.get("day") != day:
            u.clear()
            u.update({"day": day, "requests": 0, "tokens": 0})
        return u

    def _window(self, scope: str) -> deque:
        w = self.minute.setdefault(scope, deque())
        now = self.clock()
        while w and now - w[0][0] >= 60:
            w.popleft()
        return w

    def _fits(self, scope: str, provider: str, limits: dict, est: int) -> tuple[bool, float]:
        """(fits now, seconds until the minute window frees). Day limits make it never fit today."""
        u, w = self._usage(scope, provider), self._window(scope)
        m = self.margin
        if limits.get("rpd") and u["requests"] + 1 > limits["rpd"] * m:
            return False, float("inf")
        if limits.get("tpd") and u["tokens"] + est > limits["tpd"] * m:
            return False, float("inf")
        wait = 0.0
        if limits.get("rpm") and len(w) + 1 > limits["rpm"] * m:
            wait = max(wait, 60 - (self.clock() - w[0][0]))
        if limits.get("tpm") and sum(t for _, t in w) + est > limits["tpm"] * m:
            if est > limits["tpm"] * m:
                return False, float("inf")
            wait = max(wait, 60 - (self.clock() - w[0][0]) if w else 0)
        return wait <= 0, wait

    def _record(self, provider: str, ref: str, tokens: int) -> None:
        now = self.clock()
        for scope in (provider, ref):
            u = self._usage(scope, provider)
            u["requests"] += 1
            u["tokens"] += tokens
        # The provider window already holds the slot reserved at selection time; fill in its tokens.
        w = self._window(provider)
        for i in range(len(w) - 1, -1, -1):
            if w[i][1] == 0:
                w[i] = (w[i][0], tokens)
                break
        else:
            w.append((now, tokens))
        self._window(ref).append((now, tokens))
        self._save()

    # ---- selection and calls --------------------------------------------------------------------
    def candidates(self, task: str) -> list[str]:
        route = self.cfg["routes"][task]
        needs, min_q = set(route["needs"]), route.get("min_quality", 1)
        return [ref for ref in route["order"]
                if ref in self.models and needs <= self.models[ref]["caps"] and self.models[ref]["quality"] >= min_q
                and ref.split(":")[0] not in self.state["disabled"]]

    def _available(self, ref: str, est: int) -> tuple[bool, float]:
        provider = ref.split(":")[0]
        pause = max(self.cooldown.get(ref, 0), self.cooldown.get(provider, 0)) - self.clock()
        if pause > 0:
            return False, pause
        until = self.state["exhausted"].get(ref) or self.state["exhausted"].get(provider)
        if until and until == self._day(provider):
            return False, float("inf")
        ok_p, wait_p = self._fits(provider, provider, self.cfg["providers"][provider].get("limits", {}), est)
        ok_m, wait_m = self._fits(ref, provider, self.models[ref]["limits"], est)
        return ok_p and ok_m, max(wait_p, wait_m)

    def call(self, task: str, system: str, parts: list, schema: dict, est_tokens: int,
             seed: int | None = None, exclude: list[str] | None = None) -> tuple[str, dict]:
        route = self.cfg["routes"][task]
        max_out = route.get("max_output_tokens", 1500)
        est = est_tokens + max_out
        tried: list[str] = list(exclude or [])
        if not self.candidates(task):
            keys = [p["api_key_env"] for p in self.cfg["providers"].values() if p.get("enabled") and p.get("api_key_env")]
            raise RuntimeError(f"no configured model can serve task '{task}': no usable API key or model "
                               f"(set one of {keys} in .env, then check with --probe; resolved models: "
                               f"{sorted(self.models)}; disabled: {sorted(self.state['disabled'])})")
        if not [c for c in self.candidates(task) if c not in tried]:
            raise AllQuotasExhausted(f"every model for task '{task}' failed or is excluded: {tried}")
        errors: list[str] = []
        max_errors = max(MIN_ERRORS, 3 * len(self.candidates(task)))
        deadline = self.clock() + MAX_CALL_S
        while True:
            chosen, soonest = None, float("inf")
            with self.lock:
                for ref in self.candidates(task):
                    if ref in tried:
                        continue
                    ok, wait = self._available(ref, est)
                    if ok:
                        chosen = ref
                        self._window(ref.split(":")[0]).append((self.clock(), 0))  # reserve a slot
                        break
                    soonest = min(soonest, wait)
            if chosen is None:
                # Models already tried in this request may only be paused (429 cooldown or minute window):
                # wait for them rather than declaring the day's quota gone.
                with self.lock:
                    for ref in self.candidates(task):
                        if ref in tried and ref not in (exclude or []):
                            ok, wait = self._available(ref, est)
                            soonest = min(soonest, 0.0 if ok else wait)
                if soonest == float("inf"):
                    raise AllQuotasExhausted(f"no free-tier model left today for task '{task}' (tried {tried}; "
                                             f"errors {errors[-6:]})")
                if self.clock() + min(soonest + 1, MAX_WAIT_S) > deadline:
                    raise ProviderUnavailable(f"task '{task}': no answer within {MAX_CALL_S // 60} min "
                                              f"(errors {errors[-6:]})")
                self.sleep(min(soonest + 1, MAX_WAIT_S))
                tried = list(exclude or [])
                continue
            provider = chosen.split(":")[0]
            model_id = self.models[chosen]["id"]
            started = self.clock()
            try:
                res = self.adapters[provider].generate(model_id, system, parts, schema, max_out, seed)
            except ProviderError as exc:
                with self.lock:
                    self._handle_error(chosen, exc)
                tried.append(chosen)
                errors.append(f"{chosen}: {exc.kind}")
                if len(errors) >= max_errors:
                    raise ProviderUnavailable(f"task '{task}': {len(errors)} provider errors in one call, "
                                              f"last {errors[-6:]}: {str(exc)[:200]}") from None
                continue
            with self.lock:
                self._record(provider, chosen, res.input_tokens + res.output_tokens)
                self._observe_headers(chosen, res.headers)
            return res.text, {"provider": provider, "model": model_id, "model_ref": chosen,
                              "model_version": res.model_version, "input_tokens": res.input_tokens,
                              "output_tokens": res.output_tokens, "thinking_tokens": res.thinking_tokens,
                              "latency_s": round(self.clock() - started, 2), "fallbacks": tried}

    def _handle_error(self, ref: str, exc: ProviderError) -> None:
        provider = ref.split(":")[0]
        if exc.kind == "quota_day":
            self.state["exhausted"][ref] = self._day(provider)
            if "payment required" in str(exc) or provider == "openrouter":
                self.state["exhausted"][provider] = self._day(provider)
        elif exc.kind == "auth":
            self.state["disabled"][provider] = f"auth error: {exc}"[:200]
        elif exc.kind == "gone":
            self.models.pop(ref, None)
        elif exc.kind == "rate_minute":
            # Pause the model (and its provider, whose limits are usually account-wide) instead of retrying it.
            pause = exc.retry_after or 20.0
            self.cooldown[ref] = self.clock() + pause
            self.cooldown[provider] = self.clock() + pause / 2
        self.state.setdefault("errors", []).append(
            {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ref": ref, "kind": exc.kind, "msg": str(exc)[:160]})
        self.state["errors"] = self.state["errors"][-200:]
        self._save()

    def _observe_headers(self, ref: str, headers: dict) -> None:
        rem = headers.get("x-ratelimit-remaining-requests")
        if rem is not None and re.fullmatch(r"\d+", str(rem)) and int(rem) == 0:
            self.state["exhausted"][ref] = self._day(ref.split(":")[0])
            self._save()

    def status(self) -> dict:
        return {"models": {k: v["id"] for k, v in self.models.items()}, "usage": self.state["usage"],
                "disabled": self.state["disabled"], "exhausted": self.state["exhausted"],
                "notes": self.resolve_notes}
