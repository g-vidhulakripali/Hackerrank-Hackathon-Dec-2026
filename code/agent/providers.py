"""Provider adapters behind one interface: list_models() and generate().

- OpenAICompatAdapter: NVIDIA NIM, OpenRouter, Mistral, Cloudflare Workers AI (chat/completions, stdlib HTTP).
- GeminiAdapter: google-genai SDK.
All vision input arrives as JPEG images (video windows are turned into keyframes upstream), so any
image-capable model can serve a creative inspection.
"""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Image:
    jpeg: bytes


@dataclass
class Result:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    model_version: str | None = None
    headers: dict = field(default_factory=dict)


class ProviderError(Exception):
    """kind: rate_minute | quota_day | auth | gone | bad_request | server | network"""

    def __init__(self, kind: str, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.kind = kind
        self.retry_after = retry_after


DAILY_MARKERS = ("per day", "perday", "rpd", "tpd", "daily", "free-models-per-day", "tokens per day",
                 "requests per day", "quota exceeded", "neurons")


def classify(status: int, body: str, headers: dict) -> ProviderError:
    low = body.lower()
    retry = headers.get("retry-after")
    retry_after = float(retry) if retry and re.fullmatch(r"\d+(\.\d+)?", retry) else None
    if status == 429:
        kind = "quota_day" if any(m in low for m in DAILY_MARKERS) else "rate_minute"
        return ProviderError(kind, body[:300], retry_after)
    if status == 402:
        return ProviderError("quota_day", "payment required: " + body[:200])
    if status in (401, 403):
        return ProviderError("auth", body[:200])
    if status in (404, 410):
        return ProviderError("gone", body[:200])
    if status in (400, 413, 422):
        return ProviderError("bad_request", body[:300])
    return ProviderError("server", f"{status}: {body[:200]}", retry_after)


def extract_json(text: str) -> str:
    """Strip code fences or chatter around a JSON object."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    if t.startswith("{"):
        return t
    m = re.search(r"\{.*\}", t, re.S)
    return m.group(0) if m else t


class OpenAICompatAdapter:
    def __init__(self, name: str, base_url: str, api_key: str, timeout: float = 90, model_list: str = "openai"):
        self.name, self.base, self.key, self.timeout = name, base_url.rstrip("/"), api_key, timeout
        self.model_list = model_list
        self._no_json_mode: set[str] = set()
        self._no_seed: set[str] = set()

    def _request(self, method: str, path: str, payload: dict | None = None) -> tuple[dict, dict]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
            "Accept": "application/json", "User-Agent": "campaign-allocation-agent/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                headers = {k.lower(): v for k, v in resp.headers.items()}
                return json.loads(resp.read().decode("utf-8")), headers
        except urllib.error.HTTPError as exc:
            headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
            body = exc.read().decode("utf-8", "replace") if exc.fp else ""
            raise classify(exc.code, body, headers) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ProviderError("network", str(exc)) from None

    def list_models(self) -> list[dict]:
        if self.model_list == "cloudflare":
            # Workers AI has no OpenAI-style /models; its catalogue is under the account's ai/models/search.
            base, self.base = self.base, self.base.rsplit("/v1", 1)[0]
            try:
                data, _ = self._request("GET", "/models/search?task=Text%20Generation&per_page=200")
            finally:
                self.base = base
            return [{"id": m["name"], "context": None,
                     "inputs": ["text", "image"] if any("vision" in str(p.get("value", "")).lower() or
                                                         p.get("property_id") == "vision" for p in m.get("properties", []))
                     else ["text"], "free": True} for m in data.get("result") or []]
        data, _ = self._request("GET", "/models")
        out = []
        for m in data.get("data", []):
            arch = m.get("architecture") or {}
            pricing = m.get("pricing") or {}
            out.append({"id": m["id"], "context": m.get("context_length") or m.get("context_window"),
                        "inputs": arch.get("input_modalities") or [],
                        "free": all(str(pricing.get(k, "0")) in ("0", "0.0") for k in ("prompt", "completion"))})
        return out

    def generate(self, model: str, system: str, parts: list, schema: dict, max_tokens: int, seed: int | None) -> Result:
        content = []
        for p in parts:
            if isinstance(p, Image):
                content.append({"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + base64.b64encode(p.jpeg).decode("ascii")}})
            else:
                content.append({"type": "text", "text": p})
        if all(c["type"] == "text" for c in content):
            content = "\n\n".join(c["text"] for c in content)
        sys_prompt = (system + "\n\nReply with one JSON object only, no prose, matching this JSON Schema:\n"
                      + json.dumps(schema, separators=(",", ":")))
        payload = {"model": model, "messages": [{"role": "system", "content": sys_prompt},
                                                {"role": "user", "content": content}],
                   "max_tokens": max_tokens, "temperature": 0}
        if model not in self._no_json_mode:
            payload["response_format"] = {"type": "json_object"}
        if seed is not None and model not in self._no_seed:
            payload["seed"] = seed
        try:
            data, headers = self._request("POST", "/chat/completions", payload)
        except ProviderError as exc:
            # Some models reject json mode or seed: retry once without them.
            if exc.kind == "bad_request" and ("response_format" in payload or "seed" in payload) and \
                    re.search(r"response_format|json|seed", str(exc), re.I):
                self._no_json_mode.add(model)
                self._no_seed.add(model)
                payload.pop("response_format", None)
                payload.pop("seed", None)
                data, headers = self._request("POST", "/chat/completions", payload)
            else:
                raise
        choice = (data.get("choices") or [{}])[0]
        text = ((choice.get("message") or {}).get("content")) or ""
        if not text.strip():
            raise ProviderError("empty_output", f"no content (finish_reason={choice.get('finish_reason')}); "
                                                "reasoning likely used the whole output budget")
        usage = data.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        return Result(text=extract_json(text), input_tokens=usage.get("prompt_tokens", 0) or 0,
                      output_tokens=usage.get("completion_tokens", 0) or 0,
                      thinking_tokens=details.get("reasoning_tokens", 0) or 0,
                      model_version=data.get("model") or model, headers=headers)


class GeminiAdapter:
    name = "gemini"

    def __init__(self, api_key: str, thinking_level: str | None = "MINIMAL"):
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self.thinking_level = thinking_level
        self._no_thinking: set[str] = set()

    def list_models(self) -> list[dict]:
        out = []
        try:
            for m in self.client.models.list():
                name = (m.name or "").removeprefix("models/")
                out.append({"id": name, "context": getattr(m, "input_token_limit", None),
                            "inputs": ["text", "image"], "free": True})
        except Exception as exc:
            raise _gemini_error(exc) from None
        return out

    def generate(self, model: str, system: str, parts: list, schema: dict, max_tokens: int, seed: int | None) -> Result:
        from google.genai import types
        contents = [types.Part.from_bytes(data=p.jpeg, mime_type="image/jpeg") if isinstance(p, Image)
                    else types.Part.from_text(text=p) for p in parts]
        kwargs = dict(system_instruction=system, response_mime_type="application/json",
                      response_json_schema=schema, seed=seed, temperature=0, max_output_tokens=max_tokens)
        if self.thinking_level and model not in self._no_thinking:
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=self.thinking_level)
        try:
            resp = self.client.models.generate_content(model=model, contents=contents,
                                                       config=types.GenerateContentConfig(**kwargs))
        except Exception as exc:
            err = _gemini_error(exc)
            if err.kind == "bad_request" and "thinking" in str(exc).lower() and "thinking_config" in kwargs:
                self._no_thinking.add(model)
                return self.generate(model, system, parts, schema, max_tokens, seed)
            raise err from None
        um = resp.usage_metadata
        if not (resp.text or "").strip():
            raise ProviderError("empty_output", "Gemini returned no text")
        return Result(text=extract_json(resp.text or ""), input_tokens=(um.prompt_token_count or 0) if um else 0,
                      output_tokens=(um.candidates_token_count or 0) if um else 0,
                      thinking_tokens=(um.thoughts_token_count or 0) if um else 0,
                      model_version=getattr(resp, "model_version", None) or model)


def _gemini_error(exc: Exception) -> ProviderError:
    text = str(exc)
    code = getattr(exc, "code", None) or (int(m.group(1)) if (m := re.match(r"(\d{3})", text)) else 0)
    if code == 429 or "RESOURCE_EXHAUSTED" in text:
        return ProviderError("quota_day" if ("PerDay" in text or "per day" in text.lower()) else "rate_minute", text[:300])
    if code:
        return classify(int(code), text, {})
    return ProviderError("network", text[:300])


def cloudflare_account_id(token: str) -> str:
    """The single Cloudflare account the API token belongs to (Workers AI URLs need it)."""
    req = urllib.request.Request("https://api.cloudflare.com/client/v4/accounts",
                                 headers={"Authorization": f"Bearer {token}", "User-Agent": "campaign-allocation-agent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8")).get("result") or []
    except urllib.error.HTTPError as exc:
        raise classify(exc.code, exc.read().decode("utf-8", "replace") if exc.fp else "", {}) from None
    if len(result) != 1:
        raise ProviderError("auth", f"the Cloudflare token sees {len(result)} accounts; set CLOUDFLARE_ACCOUNT_ID")
    return result[0]["id"]
