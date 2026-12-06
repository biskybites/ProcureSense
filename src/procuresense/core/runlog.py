"""Run log: one JSON line per event, plus running totals for Meta."""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .models import Meta


class RunLog:
    def __init__(self, path: Path | str | None = None, run_id: str | None = None):
        self.run_id = run_id or uuid.uuid4().hex
        self.path = Path(path) if path else None
        self.events: list[dict] = []
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def event(self, tool: str, event: str, **data) -> None:
        rec = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "tool": tool,
            "event": event,
            **data,
        }
        with self._lock:
            self.events.append(rec)
            if self.path:
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, default=str) + "\n")

    def llm_call(self, *, tool: str, purpose: str, model: str, input_tokens: int,
                 output_tokens: int, latency_s: float, cost_usd: float,
                 cached: bool, **extra) -> None:
        self.event(tool, "llm_call", purpose=purpose, model=model,
                   input_tokens=input_tokens, output_tokens=output_tokens,
                   latency_s=round(latency_s, 4), cost_usd=cost_usd,
                   cached=cached, **extra)

    def totals(self, tool: str | None = None) -> dict:
        with self._lock:
            calls = [e for e in self.events
                     if e["event"] == "llm_call" and (tool is None or e["tool"] == tool)]
        return {
            "llm_calls": len(calls),
            "input_tokens": sum(c["input_tokens"] for c in calls),
            "output_tokens": sum(c["output_tokens"] for c in calls),
            "latency_s": sum(c["latency_s"] for c in calls),
            "cost_usd_est": sum(c["cost_usd"] for c in calls),
        }

    def meta(self, tool: str, model: str, latency_s: float | None = None) -> Meta:
        """Build the envelope Meta. Pass wall-clock latency_s if you measured it;
        otherwise the summed LLM time is used."""
        t = self.totals(tool)
        return Meta(
            model=model,
            llm_calls=t["llm_calls"],
            input_tokens=t["input_tokens"],
            output_tokens=t["output_tokens"],
            latency_s=round(latency_s if latency_s is not None else t["latency_s"], 3),
            cost_usd_est=round(t["cost_usd_est"], 6),
        )