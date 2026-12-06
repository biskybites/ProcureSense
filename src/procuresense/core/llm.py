"""The only module that talks to a model.

complete_json(...) asks for JSON matching a pydantic schema, validates it,
retries with the error fed back, caches successful results, and logs tokens,
time and estimated cost.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from .config import Settings, load_settings
from .errors import LLMError
from .runlog import RunLog

T = TypeVar("T", bound=BaseModel)


@dataclass
class RawResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


# ---------------- backends ----------------

class AnthropicBackend:
    def __init__(self, settings: Settings):
        if not settings.anthropic_api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set (check your .env file)")
        import anthropic
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.model = settings.model
        self.send_temperature = settings.send_temperature

    def generate(self, *, system: str, user: str, temperature: float,
                 max_tokens: int) -> RawResponse:
        kwargs = dict(model=self.model, max_tokens=max_tokens, system=system,
                      messages=[{"role": "user", "content": user}])
        if self.send_temperature:
            kwargs["temperature"] = temperature
        resp = self.client.messages.create(**kwargs)
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return RawResponse(text, resp.usage.input_tokens, resp.usage.output_tokens)


class OpenAICompatBackend:
    def __init__(self, settings: Settings):
        from openai import OpenAI  # pip install -e ".[openai]"
        self.client = OpenAI(base_url=settings.llm_base_url or None,
                             api_key=settings.llm_api_key or "none")
        self.model = settings.model
        self.send_temperature = settings.send_temperature

    def generate(self, *, system: str, user: str, temperature: float,
                 max_tokens: int) -> RawResponse:
        kwargs = dict(model=self.model, max_tokens=max_tokens,
                      messages=[{"role": "system", "content": system},
                                {"role": "user", "content": user}])
        if self.send_temperature:
            kwargs["temperature"] = temperature
        resp = self.client.chat.completions.create(**kwargs)
        usage = resp.usage
        return RawResponse(resp.choices[0].message.content or "",
                           getattr(usage, "prompt_tokens", 0),
                           getattr(usage, "completion_tokens", 0))


class FakeBackend:
    """For tests: returns canned responses in order (dict -> JSON, str -> as is)."""

    def __init__(self, responses: list):
        self.responses = list(responses)
        self.calls = 0

    def generate(self, *, system: str, user: str, temperature: float,
                 max_tokens: int) -> RawResponse:
        self.calls += 1
        if not self.responses:
            raise LLMError("FakeBackend ran out of responses")
        r = self.responses.pop(0)
        text = r if isinstance(r, str) else json.dumps(r)
        return RawResponse(text, 10, 5)


def build_backend(settings: Settings):
    if not settings.model:
        raise LLMError("PROCURESTACK_MODEL is not set (check your .env file)")
    if settings.llm_provider == "anthropic":
        return AnthropicBackend(settings)
    if settings.llm_provider == "openai_compatible":
        return OpenAICompatBackend(settings)
    raise LLMError(f"unknown LLM_PROVIDER: {settings.llm_provider!r}")


# ---------------- helpers ----------------

def _extract_json(text: str) -> dict:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end < start:
        raise ValueError("no JSON object found in the reply")
    return json.loads(t[start:end + 1])


# ---------------- client ----------------

class LLM:
    def __init__(self, settings: Settings | None = None, runlog: RunLog | None = None,
                 backend=None):
        self.settings = settings or load_settings()
        self.runlog = runlog or RunLog()
        self._backend = backend          # built lazily so imports never need a key

    @classmethod
    def fake(cls, responses: list, runlog: RunLog | None = None,
             settings: Settings | None = None) -> "LLM":
        from dataclasses import replace
        s = replace(settings or load_settings(), use_cache=False, model="fake-model")
        return cls(s, runlog, FakeBackend(responses))

    @property
    def backend(self):
        if self._backend is None:
            self._backend = build_backend(self.settings)
        return self._backend

    # ----- cache -----
    def _key(self, system: str, user: str, schema: type[BaseModel],
             temperature: float, max_tokens: int) -> str:
        blob = json.dumps([self.settings.model, system, user,
                           schema.model_json_schema(), temperature, max_tokens],
                          sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def _cache_path(self, key: str) -> Path:
        return self.settings.cache_dir / f"{key}.json"

    def _cache_read(self, key: str) -> dict | None:
        p = self._cache_path(key)
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _cache_write(self, key: str, data: dict) -> None:
        try:
            self.settings.cache_dir.mkdir(parents=True, exist_ok=True)
            self._cache_path(key).write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass  # caching is best-effort

    def _cost(self, in_tok: int, out_tok: int) -> float:
        s = self.settings
        return (in_tok * s.price_in_per_mtok + out_tok * s.price_out_per_mtok) / 1_000_000

    # ----- main call -----
    def _generate_with_backoff(self, system, user, temperature, max_tokens, tries=4):
        delay = 5.0
        for i in range(tries):
            try:
                return self.backend.generate(system=system, user=user,
                                             temperature=temperature, max_tokens=max_tokens)
            except LLMError:
                raise
            except Exception as e:
                limited = (getattr(e, "status_code", None) == 429
                           or "429" in str(e) or "rate limit" in str(e).lower())
                if limited and i < tries - 1:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise LLMError(f"model call failed: {e}") from e
            
    def complete_json(self, *, system: str, user: str, schema: type[T], tool: str,
                      purpose: str, temperature: float = 0.0,
                      max_tokens: int = 4000) -> T:
        full_system = (
            system
            + "\n\nReturn ONLY one JSON object that matches this JSON Schema. "
              "No commentary and no code fences.\n"
            + json.dumps(schema.model_json_schema())
        )
        key = self._key(full_system, user, schema, temperature, max_tokens)

        if self.settings.use_cache:
            hit = self._cache_read(key)
            if hit:
                try:
                    obj = schema.model_validate(_extract_json(hit["text"]))
                except ValueError:
                    obj = None
                if obj is not None:
                    self.runlog.llm_call(
                        tool=tool, purpose=purpose, model=self.settings.model,
                        input_tokens=hit["input_tokens"], output_tokens=hit["output_tokens"],
                        latency_s=0.0,
                        cost_usd=self._cost(hit["input_tokens"], hit["output_tokens"]),
                        cached=True, attempts=0)
                    return obj

        in_tok = out_tok = 0
        prompt = user
        last_err: Exception | None = None
        started = time.perf_counter()
        attempts = self.settings.max_retries + 1
        for attempt in range(1, attempts + 1):
            raw = self._generate_with_backoff(full_system, prompt, temperature, max_tokens)
            in_tok += raw.input_tokens
            out_tok += raw.output_tokens
            try:
                obj = schema.model_validate(_extract_json(raw.text))
            except ValueError as e:  # includes JSON and pydantic validation errors
                last_err = e
                prompt = (user + "\n\nYour previous reply was invalid:\n" + str(e)[:800]
                          + "\nReply again with ONLY valid JSON matching the schema.")
                continue
            elapsed = time.perf_counter() - started
            self.runlog.llm_call(
                tool=tool, purpose=purpose, model=self.settings.model,
                input_tokens=in_tok, output_tokens=out_tok, latency_s=elapsed,
                cost_usd=self._cost(in_tok, out_tok), cached=False, attempts=attempt)
            if self.settings.use_cache:
                self._cache_write(key, {"text": raw.text, "input_tokens": in_tok,
                                        "output_tokens": out_tok})
            return obj

        self.runlog.event(tool, "llm_failed", purpose=purpose, error=str(last_err)[:500])
        raise LLMError(f"invalid output after {attempts} attempts: {last_err}")