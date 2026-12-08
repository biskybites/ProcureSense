"""Tool 2: Spec & Submittal Compliance Agent (MCP name check_compliance, finding prefix CP)."""
from collections import Counter
import yaml
from rapidfuzz import fuzz

from ...core.citations import verify_source, verify_findings
from .._compat import finding_confidence, tool_confidence
from ...core.context import RunContext
from .._compat import build_envelope, error_envelope
from ...core.errors import ProcureSenseError
from ...core.models import Finding, Source, Envelope
from .._compat import apply_review
from ...core import units
from . import extract as X
from .judge import judge_numeric, judge_standards, severity, J
from .match import Cand, shortlist, match_batch, _clean, expand
from .schema import Request, Options

__all__ = ["Request", "run"]
BATCH = 6
def _cid(x):
    """Pull a candidate id like A8 or B4 out of whatever the model wrote (bare id, '[A8]', or the whole line with the id inside)."""
    import re as _re
    s = str(x)
    m = _re.search(r"\[([AB]\d+)\]", s) or _re.fullmatch(r"\s*([AB]\d+)\s*", s, _re.I)
    return m.group(1).upper() if m else None
def _resolve(x, shown_ids, cmap):
    """Id from the model's answer; if it wrote only the candidate text, match it to an offered candidate."""
    c = _cid(x)
    if c:
        return c
    s = " ".join(str(x).lower().split())
    if len(s) < 12:
        return None
    for i in sorted(shown_ids):
        t = " ".join(cmap[i].text.lower().split())
        if t and (t in s or s in t):
            return i
    return None
def run(req: Request, ctx: RunContext) -> Envelope:
    try:
        return _run(req, ctx)
    except ProcureSenseError as e:
        return error_envelope("compliance", ctx, f"{type(e).__name__}: {e}")
    except Exception as e:  # nothing may crash the MCP server
        return error_envelope("compliance", ctx, f"unexpected error: {type(e).__name__}: {e}")


def _q(text):
    q = units.parse_quantity(text or "")
    return dict(value=q.value, unit=q.unit, original=q.original) if q else dict(value=None, unit=None, original=text)


def _run(req: Request, ctx: RunContext) -> Envelope:
    S, store = ctx.settings, ctx.store
    warnings: list[str] = []
    groups = yaml.safe_load((S.data_dir / "reference" / "synonyms.yaml").read_text())

    # 1-2. requirements (every quote verified; unverifiable ones are dropped, never guessed)
    kept, dropped = X.extract_spec(ctx, req.spec_doc, warnings)
    if not kept:
        raise ProcureSenseError("no verified requirements could be extracted from the spec")
    reqs = [(f"R-{i:03d}", q, s) for i, (q, s) in enumerate(kept, 1)]
    if req.options.mandatory_only:
        reqs = [r for r in reqs if r[1].mandatory]

    # 3. submittal attributes
    attrs = X.extract_submittal(ctx, req.submittal_docs, warnings)
    cmap: dict[str, Cand] = {}
    cands, excs = [], []
    for i, a in enumerate(attrs, 1):
        c = Cand(f"A{i}", a.doc_id, a.locator, a.quote, f"{a.name} | {a.value_text}", a.kind, a.clarification_only)
        cmap[c.cid] = c
        (excs if a.kind == "exception" else cands).append(c)
    blocks = []
    for d in req.submittal_docs:
        for b in store.get(d).blocks:
            blocks.append(Cand(f"B{len(blocks) + 1}", d, b.id, b.text[:300], b.text, "block"))
    for c in blocks:
        cmap[c.cid] = c

    # 4. retrieval + matching (pass 1: shortlist; pass 2: relaxed search over all blocks)
    results: dict[str, object] = {}
    shown: dict[str, set] = {}
    top1: dict[str, str | None] = {}

    def run_pass(todo, purpose):
        for i in range(0, len(todo), BATCH):
            batch = todo[i:i + BATCH]
            items = []
            for rid, q, cl in batch:
                exp = q.expected
                es = f"{exp.operator or ''} {exp.value_text or ''} {'; '.join(exp.standards)}".strip()
                items.append((rid, q.req_type, q.requirement_text, es, cl))
                shown[rid] = {c.cid for c in cl}
            res = match_batch(ctx, items, excs, purpose)
            for it in res.items:
                if it.req_id in shown:
                    norm = [_resolve(c, shown[it.req_id], cmap) for c in it.evidence]
                    exc_ids = [c for c in norm if c and c in cmap and cmap[c].kind == "exception"]
                    if exc_ids and not it.exception_cid:
                        it.exception_cid = exc_ids[0]
                    elif it.exception_cid:
                        it.exception_cid = _cid(it.exception_cid)
                    ev = list(dict.fromkeys(c for c in norm if c and c in shown[it.req_id] and cmap[c].kind != "exception"))
                    if len(ev) < len([c for c in norm if c not in exc_ids]):
                        warnings.append(f"{it.req_id}: model cited candidate ids that were not offered; ignored")
                    it.evidence = ev
                    if ev or it.req_id not in results:
                        results[it.req_id] = it

    todo1 = []
    for rid, q, s in reqs:
        if q.cross_reference:
            continue
        sl = shortlist(q.requirement_text + " " + (q.expected.value_text or ""), cands, groups)
        top1[rid] = sl[0][1].cid if sl else None
        todo1.append((rid, q, [c for _, c in sl]))
    run_pass(todo1, "match")
    todo2 = []
    for rid, q, _ in todo1:
        if not (results.get(rid) and results[rid].evidence):
            qt = expand(q.requirement_text, groups)
            sb = sorted(((fuzz.token_set_ratio(qt, _clean(c.text)), c) for c in blocks), key=lambda x: -x[0])
            sa = sorted(((fuzz.token_set_ratio(qt, _clean(c.text)), c) for c in cands), key=lambda x: -x[0])
            merged = {c.cid: c for s_, c in sb[:10] if s_ >= 35}
            merged.update({c.cid: c for s_, c in sa[:10] if s_ >= 25})
            todo2.append((rid, q, list(merged.values())))
    if todo2:
        run_pass(todo2, "match_relaxed")

    # 5. judge in code
    rows, findings, review_meta, links = [], [], {}, {}
    seq = 0
    for rid, q, spec_src in reqs:
        m = results.get(rid)
        ev = [cmap[c] for c in (m.evidence if m else [])]
        ev_srcs = [verify_source(Source(doc_id=c.doc_id, locator=c.locator, quote=c.quote[:300]), store, S.quote_match_min) for c in ev]
        ev_text = " ".join(c.text for c in ev)
        exc = cmap.get(m.exception_cid) if (m and m.exception_cid in cmap and cmap[m.exception_cid].kind == "exception") else None
        agree = 1.0 if (ev and top1.get(rid) in [c.cid for c in ev]) else 0.5
        kind_override = None
        if q.cross_reference:
            j = J("unclear", "This requirement refers to another section that is not part of the documents provided; a person must check it.", "unclear_item", 0.3)
        elif not ev:
            if q.negative or q.or_equal:
                j = J("unclear", "No explicit statement found; silence cannot confirm this requirement.", "unclear_item", 0.3)
            else:
                j = J("missing", "Nothing in the submittal addresses this requirement (searched twice).", "missing_item", 0.5)
            agree = 0.5
        elif exc is not None and not exc.clarification_only:
            j = J("deviates", f"Vendor-declared exception: {exc.text.split(' | ', 1)[-1][:160]}", "vendor_exception", 1.0)
            ev_srcs.append(verify_source(Source(doc_id=exc.doc_id, locator=exc.locator, quote=exc.quote[:300]), store, S.quote_match_min))
            links.setdefault(exc.cid, []).append(rid)
        elif q.or_equal:
            j = J("unclear", "Spec allows 'or equal'; an engineer must judge whether the offered item is equal.", "unclear_item", 0.5)
        elif q.req_type == "numeric":
            j = judge_numeric(q.expected.value_text, q.expected.operator, m.submittal_value_text, ev_text)
        elif q.req_type == "standard":
            j = judge_standards(q.expected.standards, ev_text) if q.expected.standards else J("unclear", "No standard could be read from the spec line.", "unclear_item", 0.3)
        else:
            v = m.verdict if m else "none"
            j = {"complies": J("complies", m.reasoning or "Submittal states this explicitly.", directness=1.0),
                 "deviates": J("deviates", m.reasoning or "Submittal states something contrary.", "deviation", 0.7)}.get(
                 v, J("unclear", m.reasoning or "Related evidence found but it is not explicit.", "unclear_item", 0.3))
        status = j.status
        verified = spec_src.verified and all(s.verified for s in ev_srcs)
        if status == "complies" and not verified:
            status, j = "unclear", J("unclear", "Evidence quote could not be verified, so compliance is not claimed.", "unclear_item", 0.3)
        conf = finding_confidence(verified, agree, j.directness, 1.0)
        review = status == "unclear" or (status == "deviates" and j.converted) or not verified or conf < S.review_threshold
        reason = ("unclear: needs an engineer" if status == "unclear" else "deviation derived after a unit conversion" if (status == "deviates" and j.converted)
                  else "quote not verified" if not verified else f"confidence {conf} below {S.review_threshold}" if review else None)
        row = dict(req_id=rid, clause_ref=q.clause_ref, requirement_text=q.requirement_text, mandatory=q.mandatory, req_type=q.req_type,
                   expected=dict(operator=q.expected.operator, **(_q(q.expected.value_text) if q.expected.value_text else dict(value=None, unit=None, original="; ".join(q.expected.standards) or None))),
                   status=status, submittal_value=_q(j.sub_value) if j.sub_value else None, reasoning=j.reasoning,
                   spec_source=spec_src.model_dump(), submittal_sources=[s.model_dump() for s in ev_srcs],
                   confidence=conf, needs_human_review=review, finding_id=None, _kind=j.kind, _reason=reason)
        rows.append(row)
        if status != "complies":
            seq += 1
            sev = severity(q.mandatory, q.req_type, status, j.kind)
            kind = {"missing": "missing_item"}.get(status, j.kind if status == "deviates" else "unclear_item")
            stmt = (f"{q.clause_ref}: {j.reasoning}" if status != "missing" else f"{q.clause_ref}: nothing in the submittal addresses '{q.requirement_text}'.")
            f = Finding(id=f"CP-F{seq:03d}", kind=kind, statement=stmt, severity=sev, confidence=conf,
                        sources=[spec_src] + ev_srcs, needs_human_review=review, review_reason=reason)
            findings.append(f); row["finding_id"] = f.id

    # 6. verify findings, confidence, review
    kept_f, vw = verify_findings(findings, store, S.quote_match_min)
    warnings += vw
    kept_ids = {f.id for f in kept_f}
    coverage = len(kept) / (len(kept) + dropped)
    tconf = tool_confidence(kept_f, coverage) if kept_f else round(sum(r["confidence"] for r in rows) / len(rows) * coverage, 3)
    status, final, queue = apply_review(kept_f, tconf, [], S.review_threshold)
    if queue:
        status = "needs_human_review"

    # 7. overall status + handoff
    cnt = Counter(r["status"] for r in rows)
    mand = [r for r in rows if r["mandatory"]]
    blocking = [r["req_id"] for r in mand if r["status"] == "deviates"]
    missing = [r["req_id"] for r in mand if r["status"] == "missing"]
    mand_unclear = [r["req_id"] for r in mand if r["status"] == "unclear"]
    if blocking: overall = "non_compliant"
    elif missing or mand_unclear: overall = "incomplete"
    elif any(r["status"] != "complies" for r in rows): overall = "compliant_with_deviations"
    else: overall = "compliant"
    resub = overall in ("non_compliant", "incomplete")
    for r in rows:
        r.pop("_kind"); r.pop("_reason")
        if r["finding_id"] not in kept_ids: r["finding_id"] = None
    vendor_exceptions = [dict(text=cmap[c].text, clarification_only=cmap[c].clarification_only, touches_req_ids=links.get(c, []),
                              source=dict(doc_id=cmap[c].doc_id, locator=cmap[c].locator, quote=cmap[c].quote)) for c in [e.cid for e in excs]]
    summary_counts = dict(total=len(rows), complies=cnt["complies"], deviates=cnt["deviates"], missing=cnt["missing"], unclear=cnt["unclear"],
                          mandatory_deviations=len(blocking), mandatory_missing=len(missing), overall_status=overall)
    summary = (f"{len(rows)} requirements checked: {cnt['complies']} comply, {cnt['deviates']} deviate, {cnt['missing']} missing, {cnt['unclear']} unclear. "
               f"Overall: {overall.replace('_', ' ')}"
               + (f"; blocking deviations {', '.join(blocking)}" if blocking else "")
               + (f"; missing mandatory items {', '.join(missing)}" if missing else "") + ". "
               + ("A resubmittal is likely." if resub else "") + (f" {len(queue)} item(s) need a person." if queue else ""))
    handoff = dict(vendor_id=req.vendor_id, overall_status=overall, blocking_deviation_req_ids=blocking,
                   missing_req_ids=missing, resubmittal_likely=resub)
    result = dict(requirements=rows, summary=summary_counts, vendor_exceptions=vendor_exceptions, review_queue=queue)
    return build_envelope("compliance", ctx, status, tconf, summary, result, final, warnings, handoff)
