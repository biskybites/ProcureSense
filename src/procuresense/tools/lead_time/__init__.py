"""Tool 3: Lead Time Prediction Agent (MCP name predict_lead_time, finding prefix LT).
Evidence-based, not a trained model: it mixes publicly sourced reference rows, widens the range when evidence is weak,
and abstains when the equipment type is not in the table. No LLM is used: every number is computed and every row is cited."""
from datetime import date, timedelta
from itertools import combinations

from ...core.citations import verify_findings
from .._compat import finding_confidence, tool_confidence
from ...core.context import RunContext
from .._compat import build_envelope, error_envelope
from ...core.errors import ProcureSenseError, SchemaError
from ...core.models import Finding, Source, Envelope
from .._compat import apply_review
from . import reference as R, simulate as SIM
from .schema import Request

__all__ = ["Request", "run", "estimate"]
DOC = "reference/lead_time_reference.csv"


def run(req: Request, ctx: RunContext) -> Envelope:
    try:
        return _run(req, ctx)
    except ProcureSenseError as e:
        return error_envelope("lead_time", ctx, f"{type(e).__name__}: {e}")
    except Exception as e:
        return error_envelope("lead_time", ctx, f"unexpected error: {type(e).__name__}: {e}")


def estimate(rows_all, etype, attrs, order: date, o):
    """Pure function (also used by the leave-one-out eval). Returns None when it must abstain."""
    rows = [r for r in rows_all if r.equipment_type == etype and r.lo is not None]
    if not rows: return None
    sims = [R.similarity(r, attrs) for r in rows]
    rec = [R.recency(r, order) for r in rows]
    w = [s * c for s, c in zip(sims, rec)]
    q = SIM.mixture(rows, w, o.n_samples, o.seed, o.quantiles)
    ranges = [(r.lo, r.hi if not r.open_ended else float("inf")) for r in rows]
    conflict = [(a.ref_id, b.ref_id) for (a, ra), (b, rb) in combinations(zip(rows, ranges), 2) if ra[1] < rb[0] or rb[1] < ra[0]]
    n_agree = len(rows) if not conflict else 1
    stale = [r.ref_id for r in rows if R.age_months(r.as_of, order) > 24]
    mean_sim = sum(sims) / len(sims)
    if len(rows) == 1 or conflict: strength = "weak"
    elif len(rows) >= 3 and not stale and mean_sim >= 0.75: strength = "strong"
    else: strength = "moderate"
    p10, p50, p90 = q[o.quantiles[0]], q[o.quantiles[1]], q[o.quantiles[2]]
    widened = strength == "weak"
    if widened:                                              # honesty rule: widen to the evidence min/max
        p10 = min(p10, min(r.lo for r in rows)); p90 = max(p90, max(r.hi for r in rows))
    oe_mass = sum(wi for wi, r in zip(w, rows) if r.open_ended) / sum(w)
    return dict(rows=rows, sims=sims, weights=w, p10=p10, p50=p50, p90=p90, strength=strength, conflict=conflict, stale=stale,
                widened=widened, open_ended_upper=oe_mass >= 0.10 or any(r.open_ended and r.lo >= p90 for r in rows), mean_sim=mean_sim)


def _src(r: R.Ref) -> Source:
    return Source(doc_id=DOC, locator=f"row {r.row}", quote=r.snippet[:300], url=r.url, retrieved_on=r.retrieved_on)


def _run(req: Request, ctx: RunContext) -> Envelope:
    try:
        order = date.fromisoformat(req.order_date)
    except ValueError:
        raise SchemaError(f"order_date must be YYYY-MM-DD, got {req.order_date!r}")
    path = ctx.settings.data_dir / req.options.reference_file
    if not path.is_file():
        raise SchemaError(f"reference table not found: {req.options.reference_file}")
    ctx.store.get(DOC)                                       # makes sure the table is parseable for quote verification
    rows_all = R.load(path)
    warnings, o, etype = [], req.options, req.equipment.type.strip().lower()
    if req.context_notes:
        warnings.append("context_notes were provided but are not used in this version (no driver was inferred from free text)")
    est = estimate(rows_all, etype, req.equipment.attributes, order, o)
    known = sorted({r.equipment_type for r in rows_all})
    if est is None:
        f = Finding(id="LT-F001", kind="insufficient_evidence", severity="medium", confidence=1.0, needs_human_review=True,
                    review_reason="equipment type not in the reference table",
                    statement=f"No lead-time evidence for equipment type '{etype}'. Covered types: {', '.join(known)}. No estimate was produced.")
        queue = [dict(finding_id=f.id, reason=f.review_reason, what_to_check=f"Provide a written vendor lead time or add sourced rows for '{etype}'.")]
        result = dict(estimate=None, drivers=[], reference_rows_used=[], vendor_quote_check=dict(quoted_weeks=req.vendor_quoted_weeks, position="no_quote" if req.vendor_quoted_weeks is None else "no_estimate",
                      note="No estimate to compare with."), evidence_strength="weak", evidence_reason="no matching reference rows", what_would_narrow_the_range=[queue[0]["what_to_check"]], review_queue=queue)
        handoff = dict(equipment_type=etype, p10_weeks=None, p50_weeks=None, p90_weeks=None, p50_date=None, p90_date=None, evidence_strength="weak", quote_check="no_quote")
        return build_envelope("lead_time", ctx, "needs_human_review", 0.0, f"No estimate: '{etype}' is not covered by the sourced reference table.", result, [f], warnings, handoff)

    rows, p10, p50, p90 = est["rows"], est["p10"], est["p50"], est["p90"]
    d = lambda wk: str(order + timedelta(days=round(wk * 7)))
    # vendor quote check
    qw = req.vendor_quoted_weeks
    if qw is None: pos, note = "no_quote", "No vendor quote was supplied."
    else:
        pos = "below_p10" if qw < p10 else ("above_p90" if qw > p90 else "within")
        note = {"below_p10": f"The quoted {qw:g} weeks is shorter than the evidence range ({p10:.0f}-{p90:.0f} weeks); ask the vendor for written proof of the slot.",
                "within": f"The quoted {qw:g} weeks sits inside the evidence range ({p10:.0f}-{p90:.0f} weeks).",
                "above_p90": f"The quoted {qw:g} weeks is longer than the evidence range ({p10:.0f}-{p90:.0f} weeks)."}[pos]
        if est["open_ended_upper"] and pos == "above_p90": pos, note = "within", note.replace("is longer than", "cannot be judged against (the upper end is only a lower bound in)")
    # findings (one per reference row used, plus conflict / stale / quote realism)
    findings, seq = [], 0
    def fid():
        nonlocal seq; seq += 1; return f"LT-F{seq:03d}"
    agree = 1.0 if not est["conflict"] and len(rows) > 1 else 0.5
    findings.append(Finding(id=fid(), kind="base_range", severity="info", confidence=finding_confidence(True, agree, 0.7, 1.0),
                            statement=(f"For {etype}: P10 {p10:.0f}, P50 {p50:.0f}, P90 {p90:.0f} weeks"
                                       + (" (P90 is a lower bound: a source only says 'past/over N weeks')" if est["open_ended_upper"] else "")
                                       + (", widened to the min/max of the evidence because it is weak" if est["widened"] else "") + f"; built from {len(rows)} sourced row(s)."),
                            sources=[_src(r) for r in rows]))
    if est["conflict"]:
        pairs = ", ".join(f"{a} vs {b}" for a, b in est["conflict"])
        cr = {r.ref_id: r for r in rows}
        ids = sorted({x for p in est["conflict"] for x in p})
        findings.append(Finding(id=fid(), kind="base_range", severity="medium", confidence=0.7, needs_human_review=True,
                                review_reason="sources conflict", statement=f"Sources disagree ({pairs}): their ranges do not overlap, so the range was widened.",
                                sources=[_src(cr[i]) for i in ids]))
    if est["stale"]:
        cr = {r.ref_id: r for r in rows}
        findings.append(Finding(id=fid(), kind="stale_evidence", severity="low", confidence=0.8, statement=f"Rows older than 24 months were down-weighted: {', '.join(est['stale'])}.",
                                sources=[_src(cr[i]) for i in est["stale"]]))
    if pos in ("below_p10", "above_p90"):
        findings.append(Finding(id=fid(), kind="quote_realism", severity="medium", confidence=0.7, statement=note, sources=[_src(r) for r in rows[:3]]))
    kept, vw = verify_findings(findings, ctx.store, ctx.settings.quote_match_min)
    warnings += vw
    cap = {"weak": 0.5, "moderate": 0.75, "strong": 1.0}[est["strength"]]
    tconf = round(min(cap, tool_confidence(kept, 1.0)), 3)
    extra = []
    if est["strength"] == "weak":
        extra.append(dict(finding_id=kept[0].id if kept else None, reason="evidence is weak", what_to_check="Get a written factory slot confirmation or a recent quote for this exact equipment."))
    status, final, queue = apply_review(kept, tconf, extra, ctx.settings.review_threshold)
    why = {"weak": "only one row, or the sources conflict", "moderate": "two or more rows that agree, but older, generic or loosely matched",
           "strong": "three or more recent, closely matched rows that agree"}[est["strength"]]
    used = [dict(ref_id=r.ref_id, similarity=s, weight=round(w, 3), source_title=r.title, source_publisher=r.publisher, url=r.url, retrieved_on=r.retrieved_on,
                 low_weeks=r.low, typical_weeks=r.typical, high_weeks=r.high, open_ended=r.open_ended, snippet=r.snippet) for r, s, w in zip(rows, est["sims"], est["weights"])]
    narrow = ["A written factory slot confirmation from the vendor", "A recent quote for the same rating and configuration from a second vendor"]
    result = dict(estimate=dict(p10_weeks=round(p10, 1), p50_weeks=round(p50, 1), p90_weeks=round(p90, 1), p10_date=d(p10), p50_date=d(p50), p90_date=d(p90),
                                open_ended_upper=est["open_ended_upper"]),
                  drivers=[], driver_note="Version 1 has no numeric driver multipliers (none are sourced). Configuration, voltage, rating band and region act through row similarity.",
                  assumptions=[], reference_rows_used=used, vendor_quote_check=dict(quoted_weeks=qw, position=pos, note=note),
                  evidence_strength=est["strength"], evidence_reason=why, what_would_narrow_the_range=narrow, review_queue=queue)
    summary = (f"{etype}: expect {p10:.0f} to {p90:.0f} weeks (median {p50:.0f}) from order, i.e. delivery between {d(p10)} and {d(p90)}"
               + (" (upper end is a lower bound)" if est["open_ended_upper"] else "") + f". Evidence is {est['strength']} ({len(rows)} sourced rows). " + note)
    handoff = dict(equipment_type=etype, p10_weeks=round(p10, 1), p50_weeks=round(p50, 1), p90_weeks=round(p90, 1), p50_date=d(p50), p90_date=d(p90),
                   evidence_strength=est["strength"], quote_check=pos)
    return build_envelope("lead_time", ctx, status, tconf, summary, result, final, warnings, handoff)
