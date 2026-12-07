"""Shared helpers every tool uses to produce its output, so all four tools
assemble the envelope in exactly the same way.

Typical use inside a tool:

    def run(request, ctx):
        return safe_run("bid_leveling", ctx, lambda: _run(request, ctx))

    def _run(request, ctx):
        started = time.perf_counter()
        ids = FindingIds("bid_leveling")
        ...
        return build_envelope(tool="bid_leveling", ctx=ctx, started=started,
                              result=result, findings=findings, summary=summary,
                              handoff=handoff, coverage=coverage)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Iterable

from .citations import DEFAULT_NO_SOURCE_KINDS, verify_findings
from .confidence import tool_confidence
from .context import RunContext
from .errors import (DocumentNotFound, InsufficientEvidence, LLMError, ParseError,
                     ProcureSenseError, SchemaError)
from .models import Envelope, Finding
from .review import apply_review

TOOL_CODES = {"bid_leveling": "BL", "compliance": "CP", "lead_time": "LT", "delivery_risk": "DR"}


class FindingIds:
    """BL-F001, BL-F002, ... one counter per tool run."""

    def __init__(self, tool: str):
        self.code = TOOL_CODES[tool]
        self.n = 0

    def next(self) -> str:
        self.n += 1
        return f"{self.code}-F{self.n:03d}"


def build_envelope(*, tool: str, ctx: RunContext, started: float, result: dict[str, Any],
                   findings: list[Finding], summary: str, handoff: dict[str, Any],
                   warnings: Iterable[str] = (), coverage: float = 1.0,
                   extra_flags: Iterable[dict] | None = None,
                   no_source_ok: Iterable[str] = DEFAULT_NO_SOURCE_KINDS) -> Envelope:
    """Verify quotes, score confidence, apply human-review rules, attach meta.

    Always give at least one finding (an 'info' one is fine) when the tool produced a
    result: with no findings the confidence is 0 and the status becomes needs_human_review.
    The review queue is stored in result["review_queue"].
    """
    kept, verify_warnings = verify_findings(findings, ctx.store,
                                            ctx.settings.quote_match_min, no_source_ok)
    for w in verify_warnings:
        ctx.runlog.event(tool, "verify", detail=w)
    conf = tool_confidence(kept, coverage)
    status, kept, queue = apply_review(kept, conf, extra_flags, ctx.settings.review_threshold)
    result = {**result, "review_queue": [q.model_dump() for q in queue]}
    env = Envelope(
        tool=tool, run_id=ctx.runlog.run_id, status=status, confidence=conf, summary=summary,
        result=result, findings=kept, warnings=[*warnings, *verify_warnings], handoff=handoff,
        meta=ctx.runlog.meta(tool, ctx.settings.model, time.perf_counter() - started),
    )
    ctx.runlog.event(tool, "final", status=status, confidence=conf, findings=len(kept))
    return env


def error_envelope(tool: str, ctx: RunContext, started: float, message: str,
                   status: str = "error") -> Envelope:
    """An envelope for a run that could not complete. Never raises."""
    ctx.runlog.event(tool, "error", message=message)
    return Envelope(
        tool=tool, run_id=ctx.runlog.run_id, status=status, confidence=0.0,
        summary=message, result={}, findings=[], warnings=[message], handoff={},
        meta=ctx.runlog.meta(tool, ctx.settings.model, time.perf_counter() - started),
    )


def safe_run(tool: str, ctx: RunContext, fn: Callable[[], Envelope]) -> Envelope:
    """Call fn(); turn any failure into an envelope so the MCP server never crashes."""
    started = time.perf_counter()
    try:
        return fn()
    except InsufficientEvidence as e:
        return error_envelope(tool, ctx, started, f"insufficient evidence: {e}", "needs_human_review")
    except (DocumentNotFound, ParseError, SchemaError, LLMError) as e:
        return error_envelope(tool, ctx, started, f"{type(e).__name__}: {e}")
    except ProcureSenseError as e:
        return error_envelope(tool, ctx, started, f"{type(e).__name__}: {e}")
    except Exception as e:  # noqa: BLE001 - last line of defence
        return error_envelope(tool, ctx, started, f"unexpected error ({type(e).__name__}): {e}")


def save_envelope(env: Envelope, out_dir: Path | str) -> Path:
    """Write <out_dir>/<tool>.json and return the path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{env.tool}.json"
    path.write_text(env.model_dump_json(indent=2), encoding="utf-8")
    return path