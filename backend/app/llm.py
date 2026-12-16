"""Single entry point for all LLM calls. Provider is chosen by LLM_PROVIDER."""
import hashlib
import json
import time
from pathlib import Path

import requests

from app import config

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "llm_cache"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_last_call = float("-inf")
last_usage: dict = {}

class LLMError(RuntimeError):
    """Raised when the LLM call fails or returns unusable output."""


def _throttle(rpm: int, max_wait: float | None = None) -> None:
    """Sleep so calls stay under the per-minute limit, or raise if the wait is too long."""
    global _last_call
    wait = _last_call + 60.0 / rpm - time.monotonic()
    if wait > 0:
        if max_wait is not None and wait > max_wait:
            raise LLMError(f"throttled: next call allowed in {wait:.0f}s")
        time.sleep(wait)
    _last_call = time.monotonic()
# 
# def _gemini(system: str, user: str, temperature: float) -> str:
#     """One Gemini call in JSON mode. Retries once on a 429."""
#     from google import genai
#     from google.genai import errors, types

#     if not config.GEMINI_API_KEY:
#         raise LLMError("GEMINI_API_KEY is not set")
#     client = genai.Client(api_key=config.GEMINI_API_KEY)
#     cfg = types.GenerateContentConfig(
#         system_instruction=system,
#         temperature=temperature,
#         response_mime_type="application/json",
#     )
#     for attempt in range(2):
#         _throttle(config.GEMINI_RPM)
#         try:
#             resp = client.models.generate_content(
#                 model=config.GEMINI_MODEL, contents=user, config=cfg
#             )
#             return resp.text or ""
#         except errors.APIError as exc:
#             if exc.code == 429 and attempt == 0:
#                 time.sleep(20)
#                 continue
#             raise LLMError(f"Gemini error {exc.code}: {str(exc)[:300]}") from exc
#     raise LLMError("Gemini call failed")


def _groq(system: str, user: str, temperature: float) -> str:
    """One Groq call in JSON mode. Retries once on a 429."""
    if not config.GROQ_API_KEY:
        raise LLMError("GROQ_API_KEY is not set")
    payload = {
        "model": config.GROQ_MODEL,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    headers = {"Authorization": f"Bearer {config.GROQ_API_KEY}"}
    for attempt in range(2):
        _throttle(config.GROQ_RPM, config.MAX_THROTTLE_WAIT)
        resp = requests.post(GROQ_URL, json=payload, headers=headers, timeout=60)
        if resp.status_code == 429 and attempt == 0:
            time.sleep(10)
            continue
        if resp.status_code != 200:
            raise LLMError(f"Groq HTTP {resp.status_code}: {resp.text[:300]}")
        body = resp.json()
        last_usage.update(body.get("usage", {}))
        return body["choices"][0]["message"]["content"]
        
    raise LLMError("Groq call failed")


def _parse(text: str) -> dict:
    """Parse JSON, tolerating a markdown code fence around it."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1].rsplit("```", 1)[0]
    return json.loads(t)


def _model_name() -> str:
    return config.GEMINI_MODEL if config.LLM_PROVIDER == "gemini" else config.GROQ_MODEL


def complete_json(system: str, user: str, temperature: float = 0.0,
                  use_cache: bool = True) -> dict:
    """Return a parsed JSON object. Identical prompts are served from disk."""
    provider = config.LLM_PROVIDER
    if provider not in ("gemini", "groq"):
        raise LLMError(f"Unknown LLM_PROVIDER: {provider}")
    raw = "\x1f".join([provider, _model_name(), str(temperature), system, user])
    path = CACHE_DIR / f"{hashlib.sha256(raw.encode('utf-8')).hexdigest()}.json"
    if use_cache and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    call = _gemini if provider == "gemini" else _groq
    last = ""
    for _ in range(2):  # one retry if the output is not valid JSON
        text = call(system, user, temperature)
        try:
            data = _parse(text)
        except ValueError as exc:
            last = f"invalid JSON: {exc}"
            continue
        if use_cache:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        return data
    raise LLMError(f"LLM output unusable after retry: {last}")