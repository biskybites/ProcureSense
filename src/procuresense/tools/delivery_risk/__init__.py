"""Tool 4: Schedule & Delivery Risk Agent (MCP name assess_delivery_risk, finding prefix DR).
Everything is decided in code. The only language-matching rule (R6, hedging in vendor notes) is a keyword match whose
quote is verified, so no LLM is needed and results are repeatable."""
import re
from datetime import date, timedelta
from pathlib import Path
import yaml
from rapidfuzz import fuzz, utils

from ...core.citations import verify_findings
from .._compat import finding_confidence, tool_confidence
from ...core.context import RunContext
from .._compat import build_envelope, error_envelope
from ...core.errors import ProcureSenseError, SchemaError
from ...core.ingest.document import Block
from ...core.models import Finding, Source, Envelope
from .._compat import apply_review
from . import score as S, mitigate as M
from .schema import Request, Options

__all__ = ["Request", "run"]
SCHED_COLS = ["activity_id", "activity_name", "area", "linked_po_id", "need_on_site_date", "install_start", "finish", "float_days"]
PO_COLS = ["po_id", "item_description", "equipment_type", "vendor_id", "order_date", "vendor_ack_date", "promised_delivery",
           "revised_delivery", "status", "submittal_status", "last_update_date", "ship_mode"]
SIGN_TEXT = {
    "R1": "delivery is promised after the need-on-site date", "R2": "the promise is earlier than the lead-time evidence supports",
    "R3": "the vendor has not acknowledged the PO", "R4": "the submittal is not approved", "R5": "the compliance check found blocking deviations",
    "R6": "a vendor note uses hedging language", "R7": "there has been no recent update", "R8": "a long-haul or customs shipment is involved",
    "R9": "the delivery date was revised later"}
DEFAULT_RULES = dict(weights=dict(R1=25, R2=15, R3=10, R4=15, R5=20, R6=10, R7=5, R8=5, R9=10), ack_grace_days=5, stale_days=14,
                     very_stale_days=30, slip_allowance_days=21, transit_allowance_days=7, fuzzy_threshold=85,
                     hedging_phrases=["subject to", "tbc", "tbd", "pending", "may slip", "tentative"], long_haul_ship_modes=["sea", "ocean", "customs"],
                     mitigation_menu=list(M._WHY))


def run(req: Request, ctx: RunContext) -> Envelope:
    try:
        return _run(req, ctx)
    except ProcureSenseError as e:
        return error_envelope("delivery_risk", ctx, f"{type(e).__name__}: {e}")
    except Exception as e:
        return error_envelope("delivery_risk", ctx, f"unexpected error: {type(e).__name__}: {e}")


def _rules(ctx, rules_file):
    cfg = dict(DEFAULT_RULES)
    p = ctx.settings.data_dir / rules_file
    if p.is_file():
        y = yaml.safe_load(p.read_text()) or {}
        cfg["weights"] = {r["id"]: r["weight"] for r in y.get("rules", [])} or cfg["weights"]
        for k in cfg:
            if k in y and k != "weights":
                cfg[k] = y[k]
    return cfg


def _d(s, field, rowid, dq):
    """Strict ISO date. Invalid text is reported, never guessed (e.g. no day/month swapping)."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        dq.append(dict(kind="invalid_date", where=rowid, field=field, value=s))
        return None


def _table(ctx, doc_id, required, label):
    """Data rows of a csv/xlsx with a flat {column: value} meta (the core keeps rows under meta['row'])."""
    doc = ctx.store.get(doc_id)
    hdr = next((b for b in doc.blocks if b.meta.get("header")), None)
    rows = [b.model_copy(update={"meta": b.meta["row"]}) for b in doc.blocks if "row" in b.meta]
    if hdr is None or not rows:
        raise SchemaError(f"{label} {doc_id} has no data rows")
    missing = [c for c in required if c not in hdr.meta["cells"]]
    if missing:
        raise SchemaError(f"{label} {doc_id} is missing required column(s): {', '.join(missing)}")
    return doc, rows


def _src(doc_id, block: Block) -> Source:
    return Source(doc_id=doc_id, locator=block.id, quote=block.text[:300])


def _notes(ctx, notes_doc, phrases, warnings):
    """po_id -> list of (phrase, Source) for hedging lines. Heading '## PO-xxxx' sets the current PO."""
    out = {}
    if not notes_doc:
        return out
    doc = ctx.store.get(notes_doc)
    cur = None
    pat = re.compile("|".join(re.escape(p) for p in phrases), re.I) if phrases else None
    for b in doc.blocks:
        m = re.match(r"#+\s*(PO-\w+)", b.text)
        if m:
            cur = m.group(1); continue
        text = re.sub(r"\b(?:no|not|without)\s+(?:\w+\s+)?(?:%s)" % "|".join(re.escape(p) for p in phrases), "", b.text, flags=re.I) if phrases else b.text
        if cur and pat and (h := pat.search(text)):
            out.setdefault(cur, []).append((h.group(0).lower(), _src(notes_doc, b)))
    return out


def _run(req: Request, ctx: RunContext) -> Envelope:
    cfg = _rules(ctx, req.options.rules_file)
    W = cfg["weights"]
    dq, warnings = [], []
    try:
        as_of = date.fromisoformat(req.as_of_date)
    except ValueError:
        raise SchemaError(f"as_of_date must be YYYY-MM-DD, got {req.as_of_date!r}")
    sdoc, sblocks = _table(ctx, req.schedule_doc, SCHED_COLS, "schedule")
    pdoc, pblocks = _table(ctx, req.po_doc, PO_COLS, "purchase order table")
    notes = _notes(ctx, req.notes_doc, cfg["hedging_phrases"], warnings)
    if not req.notes_doc:
        warnings.append("no vendor notes supplied: rule R6 (hedging language) was not evaluated")
    up = req.upstream or {}
    lt, cp = up.get("lead_time"), up.get("compliance")
    if not lt: warnings.append("no lead-time estimate from tool 3: P50 uses the promised date and P90 adds the slip allowance; rule R2 not evaluated")
    elif lt.get("evidence_strength") == "weak": warnings.append("tool 3 evidence is weak; expected dates that depend on it have lowered confidence")
    if not cp: warnings.append("no compliance result from tool 2: rule R5 not evaluated")

    # ---- 2. join POs to activities
    first_seen = {}
    for b in pblocks:
        k = b.meta["po_id"]
        if k in first_seen: dq.append(dict(kind="duplicate_po_id", where=b.id, detail=f"{k} appears twice (first at {first_seen[k]}); the later row is used"))
        first_seen.setdefault(k, b.id)
    po_rows = {b.meta["po_id"]: b for b in pblocks}
    acts = {b.meta["activity_id"]: b for b in sblocks}
    link, inferred = {}, {}                                    # po_id -> [activity_id]
    for aid, b in acts.items():
        pid = b.meta["linked_po_id"].strip()
        if pid and pid in po_rows: link.setdefault(pid, []).append(aid)
        elif pid: dq.append(dict(kind="unknown_po_link", where=b.id, detail=f"{aid} links to {pid}, which is not in the PO table"))
    free_acts = [a for a, b in acts.items() if not b.meta["linked_po_id"].strip()]
    for pid, pb in po_rows.items():
        if pid in link: continue
        best = max(((fuzz.token_set_ratio(pb.meta["item_description"], acts[a].meta["activity_name"], processor=utils.default_process), a) for a in free_acts), default=(0, None))
        if best[0] >= cfg["fuzzy_threshold"]:
            link[pid] = [best[1]]; inferred[pid] = best[0]; free_acts.remove(best[1])
            dq.append(dict(kind="inferred_link", where=pb.id, detail=f"{pid} joined to {best[1]} by fuzzy match (score {best[0]:.0f})"))
    unlinked_pos = [dict(po_id=p, item=b.meta["item_description"], source=_src(req.po_doc, b).model_dump()) for p, b in po_rows.items() if p not in link]
    used = {a for v in link.values() for a in v}
    unlinked_acts = [dict(activity_id=a, name=b.meta["activity_name"], source=_src(req.schedule_doc, b).model_dump()) for a, b in acts.items() if a not in used]

    # ---- 3-8. per PO
    risks, review_extra, delivered = [], [], 0
    for pid, pb in po_rows.items():
        m = pb.meta
        if pid not in link:
            continue
        a = min((acts[x] for x in link[pid]), key=lambda b: b.meta["need_on_site_date"])     # earliest need date wins
        am = a.meta
        need = _d(am["need_on_site_date"], "need_on_site_date", a.id, dq)
        flt = None
        try: flt = int(float(am["float_days"]))
        except ValueError: dq.append(dict(kind="invalid_number", where=a.id, field="float_days", value=am["float_days"]))
        prom, rev = _d(m["promised_delivery"], "promised_delivery", pb.id, dq), _d(m["revised_delivery"], "revised_delivery", pb.id, dq)
        order, ack, upd = (_d(m[k], k, pb.id, dq) for k in ("order_date", "vendor_ack_date", "last_update_date"))
        base = rev or prom
        if m["status"] == "delivered":
            delivered += 1
            note = " (submittal rejected: delivered item may not be accepted)" if m["submittal_status"] == "rejected" else ""
            risks.append(dict(po_id=pid, activity_id=am["activity_id"], item=m["item_description"], need_on_site=str(need), float_days=flt, risk_score=0.0,
                              risk_level="low", delivered=True, equipment_type=m["equipment_type"], warning_signs=[], mitigations=[], delay_days_p50=0, delay_days_p90=0, schedule_impact_days=0,
                              expected_delivery_p50=None, expected_delivery_p90=None, confidence=1.0, needs_human_review=False, note="delivered" + note,
                              _src=[_src(req.po_doc, pb), _src(req.schedule_doc, a)], _inferred=pid in inferred, _lvl50="low"))
            continue
        if base is None or need is None:
            dq.append(dict(kind="cannot_score", where=pb.id, detail=f"{pid}: missing or invalid promised_delivery or need-on-site date; not scored"))
            review_extra.append(dict(finding_id=None, reason=f"{pid} could not be scored (missing/invalid date)", what_to_check=f"Fix the dates for {pid} / {am['activity_id']} and re-run."))
            continue
        # expected delivery
        lt_used = bool(lt and lt.get("equipment_type") == m["equipment_type"] and order and lt.get("p50_weeks") is not None)
        if lt_used:
            # weak evidence must not move the median (our choice, documented): it only widens the P90 view
            p50 = base if lt.get("evidence_strength") == "weak" else max(base, order + timedelta(weeks=lt["p50_weeks"]))
            p90 = (base + timedelta(days=cfg["slip_allowance_days"]) if lt.get("evidence_strength") == "weak"
                   else max(base, order + timedelta(weeks=lt["p90_weeks"])))
        elif m["status"] == "shipped":
            p50, p90 = base, base + timedelta(days=cfg["transit_allowance_days"])
        else:
            p50, p90 = base, base + timedelta(days=cfg["slip_allowance_days"])
        if as_of > p50: p50 = as_of                                   # already past the expected date and still not delivered
        if as_of > p90: p90 = as_of
        d50, d90 = max(0, (p50 - need).days), max(0, (p90 - need).days)
        impact = max(0, d50 - (flt or 0))
        # warning signs
        signs = []
        def add(rid, srcs, extra=""):
            signs.append(dict(rule_id=rid, description=SIGN_TEXT[rid] + extra, weight=W[rid], sources=[s.model_dump() for s in srcs]))
        ps, ss = _src(req.po_doc, pb), _src(req.schedule_doc, a)
        if base > need: add("R1", [ps, ss], f" ({base} vs need {need})")
        if lt_used and lt.get("p10_weeks") is not None and prom and order and prom < order + timedelta(weeks=lt["p10_weeks"]):
            add("R2", [ps], f" (promised {prom}; P10 is {lt['p10_weeks']} weeks after order)")
        if order and ((ack is None and (as_of - order).days > cfg["ack_grace_days"]) or (ack and (ack - order).days > cfg["ack_grace_days"])):
            add("R3", [ps], " (no acknowledgement)" if ack is None else f" (acknowledged {(ack - order).days} days after order)")
        if m["submittal_status"] in ("not_submitted", "submitted", "rejected") and m["status"] != "shipped":
            add("R4", [ps], f" ({m['submittal_status']})")
        scope_type = (cp or {}).get("equipment_type") or (lt or {}).get("equipment_type")
        if cp and cp.get("vendor_id") == m["vendor_id"] and cp.get("blocking_deviation_req_ids") and (not scope_type or scope_type == m["equipment_type"]):
            add("R5", [ps], f" ({', '.join(cp['blocking_deviation_req_ids'])})")
        for phrase, ns in notes.get(pid, []):
            add("R6", [ns], f' ("{phrase}")'); break
        age = (as_of - upd).days if upd else None
        if age is not None and age > cfg["stale_days"]: add("R7", [ps], f" (last update {age} days before {as_of})")
        if m["ship_mode"].strip().lower() in cfg["long_haul_ship_modes"]: add("R8", [ps], f" ({m['ship_mode']})")
        if rev and prom and rev > prom: add("R9", [ps], f" ({prom} moved to {rev})")
        sc = S.risk_score(flt, d50, d90, [s["weight"] for s in signs])
        lvl = S.level(sc, impact)
        lvl50 = S.level(S.risk_score(flt, d50, d50, [s["weight"] for s in signs]), impact)
        rids = [s["rule_id"] for s in signs]
        direct = 0.5 if pid in inferred else (0.7 if (lt_used and lt.get("evidence_strength") == "weak") or (age and age > cfg["very_stale_days"]) else 1.0)
        conf = finding_confidence(True, 1.0, direct, 1.0)
        review, reason = False, None
        if lvl in ("critical", "high", "medium"):
            if pid in inferred: review, reason = True, "PO was joined to the schedule by fuzzy match, not by an explicit link"
            elif age and age > cfg["very_stale_days"]: review, reason = True, f"last update is {age} days old"
            elif lvl50 != lvl and lvl in ("critical", "high"): review, reason = True, f"level is {lvl50} on the P50 view but {lvl} on the P90 view"
            elif lt_used and lt.get("evidence_strength") == "weak": review, reason = True, "depends on weak lead-time evidence"
        risks.append(dict(po_id=pid, activity_id=am["activity_id"], item=m["item_description"], need_on_site=str(need), float_days=flt,
                          expected_delivery_p50=str(p50), expected_delivery_p90=str(p90), delay_days_p50=d50, delay_days_p90=d90, schedule_impact_days=impact,
                          risk_score=sc, risk_level=lvl, delivered=False, equipment_type=m["equipment_type"], warning_signs=signs, mitigations=M.pick(rids, cfg["mitigation_menu"]) if lvl != "low" else [],
                          confidence=conf, needs_human_review=review, review_reason=reason, vendor_id=m["vendor_id"],
                          expected_basis=("tool 3 lead-time estimate" if lt_used else f"promised date; P90 adds {cfg['slip_allowance_days']} day slip allowance"),
                          _src=[ps, ss], _inferred=pid in inferred, _lvl50=lvl50))
    risks.sort(key=lambda r: (-r["risk_score"], r["float_days"] if r["float_days"] is not None else 0))
    for i, r in enumerate(risks, 1): r["rank"] = i

    # ---- findings
    findings, seq = [], 0
    def fid():
        nonlocal seq; seq += 1; return f"DR-F{seq:03d}"
    kind_of = lambda ids: ("delivery_risk" if ("R1" in ids or "R9" in ids) else "unrealistic_promise" if "R2" in ids else
                           "approval_risk" if ("R5" in ids or "R4" in ids) else "stale_update" if "R7" in ids else "delivery_risk")
    for r in risks:
        if r["risk_level"] == "low": continue
        ids = [s["rule_id"] for s in r["warning_signs"]]
        srcs = list(r["_src"]) + [Source(**x) for s in r["warning_signs"] if s["rule_id"] == "R6" for x in s["sources"]]
        stmt = (f"{r['po_id']} ({r['item']}) is {r['risk_level']} risk: expected {r['expected_delivery_p50']} (P50) / {r['expected_delivery_p90']} (P90) "
                f"against need {r['need_on_site']} with {r['float_days']} days of float; " + "; ".join(SIGN_TEXT[i] for i in ids) + ".")
        r["finding_id"] = fid()
        findings.append(Finding(id=r["finding_id"], kind=kind_of(ids), statement=stmt, severity=r["risk_level"], confidence=r["confidence"],
                                sources=srcs, needs_human_review=r["needs_human_review"], review_reason=r["review_reason"]))
    for pid, score_ in inferred.items():
        a = acts[link[pid][0]]
        findings.append(Finding(id=fid(), kind="inferred_link", severity="low", confidence=0.5,
                                statement=f"{pid} has no linked activity; matched to {a.meta['activity_id']} ({a.meta['activity_name']}) by name similarity ({score_:.0f}).",
                                sources=[_src(req.po_doc, po_rows[pid]), _src(req.schedule_doc, a)], needs_human_review=False))
    kept, vw = verify_findings(findings, ctx.store, ctx.settings.quote_match_min)
    warnings += vw
    # unlinked POs that notes call problematic -> person
    for u in unlinked_pos:
        if u["po_id"] in notes:
            review_extra.append(dict(finding_id=None, reason=f"{u['po_id']} is not on the schedule and a vendor note uses hedging language",
                                     what_to_check=f"Find which activity needs {u['item']} and add the link."))
    coverage = len(link) / max(1, len(po_rows))
    tconf = tool_confidence([f for f in kept if f.kind != "inferred_link"], coverage, empty_base=0.9)
    status, final, queue = apply_review(kept, tconf, review_extra, ctx.settings.review_threshold)

    # ---- output
    cnt = {k: sum(1 for r in risks if r["risk_level"] == k) for k in ("critical", "high", "medium", "low")}
    top = [r for r in risks if r["risk_level"] != "low"]
    worst = max(risks, key=lambda r: r["schedule_impact_days"], default=None)
    headline = [f"{cnt['critical']} critical, {cnt['high']} high, {cnt['medium']} medium, {cnt['low']} low-risk purchase orders ({delivered} already delivered).",
                (f"Largest schedule impact: {worst['po_id']} ({worst['item']}), about {worst['schedule_impact_days']} days after float." if worst and worst["schedule_impact_days"] else "No item is expected to delay the project beyond its float."),
                f"{len(unlinked_pos)} PO(s) could not be joined to a schedule activity and {len(inferred)} were joined by name match; both are listed."]
    for r in risks:
        for k in [k for k in r if k.startswith("_")]: r.pop(k)
    summary = " ".join(headline)
    handoff = dict(top_risks=[dict(po_id=r["po_id"], risk_level=r["risk_level"], delay_days_p50=r["delay_days_p50"], delay_days_p90=r["delay_days_p90"]) for r in top[:req.options.top_n]],
                   critical_count=cnt["critical"], needs_escalation=bool(cnt["critical"] or any(r["risk_level"] == "high" and r["schedule_impact_days"] > 0 for r in risks)))
    result = dict(risks=risks, summary=dict(counts=cnt, delivered=delivered, headline=headline,
                                            largest_impact_days=worst["schedule_impact_days"] if worst else 0),
                  unlinked_pos=unlinked_pos, unlinked_activities=unlinked_acts, data_quality=dq, review_queue=queue,
                  scoring=dict(slip_allowance_days=cfg["slip_allowance_days"], transit_allowance_days=cfg["transit_allowance_days"], weights=W))
    return build_envelope("delivery_risk", ctx, status, tconf, summary, result, final, warnings, handoff)
