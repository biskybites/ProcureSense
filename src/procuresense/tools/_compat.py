"""Thin adapters between the tools and the frozen core (so core/ is never edited).

- finding_confidence: tools pass passes_agree as 1.0 / 0.5 / 0.0; core wants True / None / False.
- tool_confidence: core returns 0.0 for 'no findings'; tools want a sensible base value.
- apply_review: core returns ReviewItem objects; tools put plain dicts into the result payload.
"""
import time
from dataclasses import replace
from pathlib import Path

from ..core import confidence as _c
from ..core import review as _r


def finding_confidence(quote_verified, passes_agree, directness, doc_quality=1.0):
    if isinstance(passes_agree, bool) or passes_agree is None:
        pa = passes_agree
    else:
        pa = True if passes_agree >= 1.0 else False if passes_agree <= 0.0 else None
    return _c.finding_confidence(quote_verified, pa, directness, doc_quality)


def tool_confidence(findings, coverage=1.0, empty_base=0.7):
    if not findings:
        return round(empty_base * max(0.0, min(1.0, coverage)), 4)
    return _c.tool_confidence(findings, coverage)


def apply_review(findings, tool_conf, extra_flags=None, threshold=None):
    status, out, queue = _r.apply_review(findings, tool_conf, extra_flags or [], threshold)
    return status, out, [q.model_dump() for q in queue]


def qcompare(op, actual, required, tol=0.0):
    """units.compare that tolerates unparsed (None) quantities: returns None = 'cannot compare, ask a person'."""
    from ..core import units
    if actual is None or required is None:
        return None
    return units.compare(op, actual, required, tol)


# ---- envelope + context helpers (built on core/context.py and core/envelope.py) ----
from ..core.config import load_settings
from ..core.context import RunContext, make_context
from ..core.envelope import error_envelope as _core_error_envelope
from ..core.models import Envelope


def build_envelope(tool, ctx: RunContext, status, confidence, summary, result, findings, warnings, handoff) -> Envelope:
    """Tools 1-4 verify quotes, score confidence and apply review themselves, so this only packs the result."""
    return Envelope(tool=tool, run_id=ctx.runlog.run_id, status=status, confidence=max(0.0, min(1.0, confidence)),
                    summary=summary, result=result, findings=findings, warnings=warnings, handoff=handoff,
                    meta=ctx.runlog.meta(tool, ctx.settings.model or "unset"))


def error_envelope(tool, ctx: RunContext, message: str) -> Envelope:
    return _core_error_envelope(tool, ctx, time.perf_counter(), message)


def make_ctx(data_dir=None, llm_factory=None, settings=None, runlog=None) -> RunContext:
    """make_context with a data_dir override and an optional llm_factory(settings) for tests."""
    s = settings or load_settings()
    if data_dir:
        s = replace(s, data_dir=Path(data_dir).resolve())
    llm = llm_factory(s) if llm_factory else None
    return make_context(s, llm=llm, runlog=runlog)
