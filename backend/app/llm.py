"""Single entry point for all LLM calls. Provider is chosen by LLM_PROVIDER."""
import hashlib
import json
import time
import uuid
from pathlib import Path
from typing import Callable

import requests

from app import config

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "llm_cache"
LOG_PATH = ROOT / "data" / "llm_log.jsonl"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_last_call = float("-inf")
last_usage: dict = {}  # usage of the latest real attempt; kept for older scripts


class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns unusable output."""


class Throttled(LLMError):
    """The local rate limiter would have to wait longer than allowed."""


class RateLimited(LLMError):
    """The provider returned 429. retry_after is in seconds when it said so."""

    def __init__(self, retry_after: float | None = None) -> None:
        note = f" (retry after {retry_after:.0f}s)" if retry_after else ""
        super().__init__("rate limited" + note)
        self.retry_after = retry_after

def _throttle(rpm: int, max_wait: float | None = None) -> None:
    """Sleep so calls stay under the per-minute limit, or raise if the wait is too long."""
    global _last_call
    wait = _last_call + 60.0 / rpm - time.monotonic()
    if wait > 0:
        if max_wait is not None and wait > max_wait:
            raise Throttled(f"throttled: next call allowed in {wait:.0f}s")
        time.sleep(wait)
    _last_call = time.monotonic()


def _usage_fields(usage: dict) -> dict:
    """Pick the token counts we log from a provider usage object."""
    completion = usage.get("completion_tokens_details") or {}
    prompt = usage.get("prompt_tokens_details") or {}
    return {
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "reasoning_tokens": completion.get("reasoning_tokens", 0),
        "cached_prompt_tokens": prompt.get("cached_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
    }


def _effort() -> str:
    if config.LLM_PROVIDER != "groq":
        return "n/a"
    return config.GROQ_REASONING_EFFORT or "default"


def _log_attempt(rid: str, label: str, attempt: int, status: str, usage: dict,
                 started: float, cached: bool = False) -> None:
    """Append one JSON line per attempt (or cache hit). Never raises."""
    if usage and not cached:
        last_usage.clear()
        last_usage.update(usage)
    record = {
        "ts": round(time.time(), 1), "rid": rid, "label": label,
        "provider": config.LLM_PROVIDER, "model": _model_name(), "effort": _effort(),
        "attempt": attempt, "status": status, "cached": cached,
        "latency_ms": int((time.monotonic() - started) * 1000),
        **_usage_fields(usage),
    }
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except OSError:
        pass


def _gemini(system: str, user: str, temperature: float,
            max_wait: float) -> tuple[str, dict]:
    """One Gemini call in JSON mode. Unused unless LLM_PROVIDER=gemini."""
    from google import genai
    from google.genai import errors, types

    if not config.GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    cfg = types.GenerateContentConfig(
        system_instruction=system, temperature=temperature,
        response_mime_type="application/json",
    )
    _throttle(config.GEMINI_RPM, max_wait)
    try:
        resp = client.models.generate_content(
            model=config.GEMINI_MODEL, contents=user, config=cfg)
    except errors.APIError as exc:
        if exc.code == 429:
            raise RateLimited(None) from exc
        raise LLMError(f"Gemini error {exc.code}: {str(exc)[:300]}") from exc
    meta = getattr(resp, "usage_metadata", None)
    usage = {}
    if meta:
        usage = {
            "prompt_tokens": getattr(meta, "prompt_token_count", 0) or 0,
            "completion_tokens": getattr(meta, "candidates_token_count", 0) or 0,
            "total_tokens": getattr(meta, "total_token_count", 0) or 0,
        }
    return resp.text or "", usage


def _groq(system: str, user: str, temperature: float,
          max_wait: float) -> tuple[str, dict]:
    """One Groq call in JSON mode. Returns (text, usage)."""
    
    if not config.GROQ_API_KEY:
        raise LLMError("GROQ_API_KEY is not set")
    _throttle(config.GROQ_RPM, max_wait)
    payload: dict = {
        "model": config.GROQ_MODEL,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if config.GROQ_REASONING_EFFORT:
        payload["reasoning_effort"] = config.GROQ_REASONING_EFFORT
    headers = {"Authorization": f"Bearer {config.GROQ_API_KEY}"}
        
    try:
        t0 = time.monotonic()
        resp, last_exc = None, None
        for pause in (0, 5, 15):
            if pause:
                time.sleep(pause)
            try:
                resp = requests.post(GROQ_URL, json=payload, headers=headers, timeout=60)
                break
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_exc = exc
            except requests.RequestException as exc:
                raise LLMError(f"Groq request failed: {exc}") from exc
        if resp is None:
            raise LLMError(f"Groq request failed after 3 tries: {last_exc}") from last_exc
        
    except requests.RequestException as exc:
        raise LLMError(f"Groq request failed: {exc}") from exc
    
    if resp.status_code == 429:
        raw = resp.headers.get("retry-after", "")
        try:
            retry_after = float(raw)
        except ValueError:
            retry_after = None
        raise RateLimited(retry_after)

    if resp.status_code == 400:
        try:
            err = resp.json().get("error", {})
        except ValueError:
            err = {}
        if err.get("code") == "json_validate_failed" or "Failed to generate JSON" in str(err.get("message", "")):
            return str(err.get("failed_generation") or ""), {}  # retried as invalid output
        
    if resp.status_code != 200:
        raise LLMError(f"Groq HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        body = resp.json()
        
        return body["choices"][0]["message"]["content"], body.get("usage", {})
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"Groq returned an unexpected body: {exc}") from exc


def _parse(text: str) -> dict:
    """Parse JSON, tolerating a markdown code fence around it."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1].rsplit("```", 1)[0]
    return json.loads(t)


def _model_name() -> str:
    return config.GEMINI_MODEL if config.LLM_PROVIDER == "gemini" else config.GROQ_MODEL


def _cache_path(system: str, user: str, temperature: float) -> Path:
    raw = "\x1f".join([
        config.LLM_PROVIDER, _model_name(),
        config.GROQ_REASONING_EFFORT if config.LLM_PROVIDER == "groq" else "",
        str(temperature), system, user,
    ])
    return CACHE_DIR / f"{hashlib.sha256(raw.encode('utf-8')).hexdigest()}.json"


def complete_json(system: str, user: str, temperature: float = 0.0,
                  use_cache: bool = True,
                  validate: Callable[[dict], object] | None = None,
                  label: str = "") -> dict:
    """Return a parsed JSON object, trying at most twice.

    Output is cached only after it parses and passes `validate` (a function
    that raises ValueError, such as a Pydantic model_validate, when it is bad).
    The retry waits out the rate window (up to RETRY_MAX_WAIT) instead of raising.
    Every attempt and cache hit is appended to data/llm_log.jsonl under `label`.
    """
    providers = {"gemini": _gemini, "groq": _groq}
    if config.LLM_PROVIDER not in providers:
        raise LLMError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER}")
    call = providers[config.LLM_PROVIDER]
    rid = uuid.uuid4().hex[:8]
    path = _cache_path(system, user, temperature)

    if use_cache and path.exists():
        started = time.monotonic()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            _log_attempt(rid, label, 0, "cache_hit", {}, started, cached=True)
            return data
        except ValueError:
            pass  # unreadable cache file: make a real call

    feedback = ""
    for attempt in (1, 2):
        cap = config.MAX_THROTTLE_WAIT if attempt == 1 else config.RETRY_MAX_WAIT
        prompt = user if not feedback else (
            f"{user}\n\nYour previous output was invalid ({feedback}). "
            "Return valid JSON in the required shape."
        )
        started = time.monotonic()
        try:
            text, usage = call(system, prompt, temperature, cap)
        except RateLimited as exc:
            _log_attempt(rid, label, attempt, "rate_limited", {}, started)
            long_wait = exc.retry_after is not None and exc.retry_after > config.RETRY_MAX_WAIT
            if attempt == 1 and not long_wait:
                time.sleep(min(exc.retry_after or 20.0, config.RETRY_MAX_WAIT))
                continue
            raise
        except Throttled:
            _log_attempt(rid, label, attempt, "throttled", {}, started)
            raise
        except LLMError:
            _log_attempt(rid, label, attempt, "error", {}, started)
            raise
        try:
            data = _parse(text)
            if validate is not None:
                validate(data)
        except ValueError as exc:  # bad JSON and Pydantic errors are both ValueErrors
            _log_attempt(rid, label, attempt, "invalid_output", usage, started)
            feedback = " ".join(str(exc).split())[:200]
            continue
        _log_attempt(rid, label, attempt, "ok", usage, started)
        if use_cache:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        return data
    raise LLMError(f"LLM output unusable after retry: {feedback}")