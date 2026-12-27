"""One LLM client for the whole pipeline: KIE AI gateway, Anthropic Messages format.

What it adds on top of the Anthropic SDK:
  * KIE error check  - KIE can answer HTTP 200 with {"code": ..., "msg": ...}; we look at the body.
  * retries          - transient failures are retried with exponential backoff.
  * response cache   - identical requests are answered from disk, so reruns cost nothing.
  * cost accounting  - tokens and KIE credits per call, summed in `stats`.
  * JSONL log        - every call (prompt, response, usage) is appended to a log file.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from dotenv import load_dotenv

_LOG_LOCK = threading.Lock()     # several clients (one per worker thread) may share one log file


class LLMError(RuntimeError):
    """The gateway returned an error body or the call failed after all retries."""


@dataclass
class LLMResponse:
    text: str
    model: str
    stop_reason: str | None
    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    credits: float
    latency_s: float
    cached: bool
    cache_key: str


@dataclass
class UsageStats:
    calls: int = 0
    cached_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    credits: float = 0.0

    def add(self, r: LLMResponse) -> None:
        if r.cached:
            self.cached_calls += 1
            return

        self.calls += 1
        self.input_tokens += r.input_tokens
        self.output_tokens += r.output_tokens
        self.credits += r.credits


def cache_key(model: str, prompt_version: str, system: str, prompt: str, max_tokens: int, repeat: int,
              effort: str | None = None) -> str:
    """Hash of everything that changes the answer. `repeat` separates the experiment repeats.
    `effort` is only added when set, so keys made before it existed stay valid."""
    fields = [model, prompt_version, system, prompt, max_tokens, repeat] + ([effort] if effort else [])
    payload = json.dumps(fields, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_body(body: dict) -> dict:
    """Return the message dict, or raise LLMError for KIE-style error bodies."""
    if body.get("type") == "message":
        return body
    if "error" in body:
        raise LLMError(f"gateway error: {body['error']}")
    if "code" in body:
        raise LLMError(f"gateway error {body.get('code')}: {body.get('msg')}")
    raise LLMError(f"unexpected response: {str(body)[:200]}")


def response_text(message: dict) -> str:
    """Join the text blocks; thinking blocks are skipped."""
    return "".join(b.get("text", "") for b in message.get("content", []) if b.get("type") == "text")


@dataclass
class LLMClient:
    model: str
    base_url: str
    api_key_env: str = "KIE_API_KEY"
    max_tokens: int = 4096
    cache_dir: Path = Path(".cache/llm")
    log_path: Path | None = None
    max_retries: int = 3
    timeout_s: float = 300.0
    effort: str | None = None       # output_config.effort (low | medium | high ...); None = model default
    stats: UsageStats = field(default_factory=UsageStats)

    def __post_init__(self) -> None:
        self.cache_dir = Path(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._sdk = None

    @classmethod
    def from_config(cls, cfg: dict, log_path: Path | None = None) -> "LLMClient":
        llm = cfg["llm"]
        return cls(model=llm["model"], base_url=llm["base_url"], api_key_env=llm["api_key_env"], max_tokens=llm["max_output_tokens"], cache_dir=Path(llm["cache_dir"]), log_path=log_path,
                   effort=llm.get("effort"))

    # ------------------------------------------------------------------ public
    def fork(self) -> "LLMClient":
        """Same settings, own usage stats and SDK connection: for one worker thread."""
        return replace(self, stats=UsageStats())

    def complete(self, prompt: str, *, system: str = "", prompt_version: str = "adhoc", repeat: int = 0) -> LLMResponse:
        key = cache_key(self.model, prompt_version, system, prompt, self.max_tokens, repeat, self.effort)
        hit = self._cache_get(key)
        if hit is not None:
            resp = LLMResponse(**{**hit, "cached": True, "credits": 0.0, "latency_s": 0.0})
        else:
            resp = self._call_with_retries(prompt, system, key)
            self._cache_put(key, resp)
        self.stats.add(resp)
        self._log(resp, prompt, system, prompt_version, repeat)
        return resp

    # ----------------------------------------------------------------- internals
    def _client(self) -> anthropic.Anthropic:
        if self._sdk is None:
            load_dotenv()
            key = os.environ.get(self.api_key_env)
            if not key:
                raise LLMError(f"environment variable {self.api_key_env} is not set (put it in .env)")
            # KIE expects "Authorization: Bearer <key>", which the SDK sends for auth_token.
            self._sdk = anthropic.Anthropic(auth_token=key, api_key=None, base_url=self.base_url,
                                            max_retries=0, timeout=self.timeout_s)
        return self._sdk

    def _post(self, prompt: str, system: str) -> dict:
        """One HTTP request; returns the raw JSON body."""
        kwargs = dict(model=self.model, max_tokens=self.max_tokens, stream=False,
                      messages=[{"role": "user", "content": prompt}])
        if system:
            kwargs["system"] = system
        if self.effort:
            kwargs["extra_body"] = {"output_config": {"effort": self.effort}}
        raw = self._client().messages.with_raw_response.create(**kwargs)
        return raw.http_response.json()

    def _call_with_retries(self, prompt: str, system: str, key: str) -> LLMResponse:
        last = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                time.sleep(2 ** attempt)        # 2, 4, 8 seconds
            start = time.perf_counter()
            try:
                msg = parse_body(self._post(prompt, system))
            except anthropic.APIStatusError as e:
                if e.status_code != 429 and e.status_code < 500:
                    raise LLMError(f"request rejected ({e.status_code}): {e}") from e   # not worth retrying
                last = e
                continue
            except (LLMError, anthropic.APIConnectionError) as e:
                last = e
                continue
            usage = msg.get("usage") or {}
            return LLMResponse(
                text=response_text(msg),
                model=msg.get("model", self.model),
                stop_reason=msg.get("stop_reason"),
                input_tokens=usage.get("input_tokens", 0),
                output_tokens=usage.get("output_tokens", 0),
                thinking_tokens=(usage.get("output_tokens_details") or {}).get("thinking_tokens", 0),
                credits=float(msg.get("credits_consumed") or 0.0),
                latency_s=round(time.perf_counter() - start, 3),
                cached=False,
                cache_key=key,
            )
        raise LLMError(f"LLM call failed after {self.max_retries + 1} attempts: {last}")

    def _cache_get(self, key: str) -> dict | None:
        path = self.cache_dir / f"{key}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def _cache_put(self, key: str, resp: LLMResponse) -> None:
        (self.cache_dir / f"{key}.json").write_text(json.dumps(asdict(resp), ensure_ascii=False), encoding="utf-8")

    def _log(self, resp: LLMResponse, prompt: str, system: str, prompt_version: str, repeat: int) -> None:
        if self.log_path is None:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "prompt_version": prompt_version, "repeat": repeat,
                 "system": system, "prompt": prompt, **asdict(resp)}
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        with _LOG_LOCK, self.log_path.open("a", encoding="utf-8") as f:
            f.write(line)