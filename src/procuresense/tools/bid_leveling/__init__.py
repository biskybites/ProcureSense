"""Tool 1: Bid Leveling Agent (MCP name level_bids, finding prefix BL)."""
from collections import defaultdict
from dataclasses import dataclass
import yaml

from ...core.citations import verify_source, verify_findings
from .._compat import finding_confidence, tool_confidence
from ...core.context import RunContext
from .._compat import build_envelope, error_envelope
from ...core.errors import ProcureSenseError, DocumentNotFound
from ...core.models import Finding, Source, Envelope
from .._compat import apply_review, qcompare
from ...core import units
from . import extract as X
from .price import level_prices
from .rank import score_vendors, decide
from .schema import Request, Options, BidInput, ScopeStatement

__all__ = ["Request", "run"]
RESTRICT = ["excluded", "by_others", "partial", "included"]       # most restrictive first


@dataclass
class Entry:
    vendor_id: str
    item: str | None
    finding: Finding
    directness: float
    agree: float


def run(req: Request, ctx: RunContext) -> Envelope:
    try:
        return _run(req, ctx)
    except ProcureSenseError as e:
        return error_envelope("bid_leveling", ctx, f"{type(e).__name__}: {e}")
    except Exception as e:  # nothing may crash the MCP server
        return error_envelope("bid_leveling", ctx, f"unexpected error: {type(e).__name__}: {e}")


def _run(req: Request, ctx: RunContext) -> Envelope:
    S, store = ctx.settings, ctx.store
    opts = req.options
    warnings: list[str] = []
    extra_flags: list[dict] = []
    seq = [0]

    def fid():
        seq[0] += 1
        return f"BL-F{seq[0]:03d}"

    def sv(doc_id, locator, quote) -> Source:
        return verify_source(Source(doc_id=doc_id, locator=locator, quote=quote[:300]), store, S.quote_match_min)

    # 0. taxonomy + usable vendors
    tax = yaml.safe_load((S.data_dir / "reference" / "scope_taxonomy.yaml").read_text())
    labels = {t["id"]: t["label"] for t in tax}
    vendors: list[BidInput] = []
    for b in req.bids:
        try:
            for d in b.doc_ids:
                store.get(d)
            vendors.append(b)
        except DocumentNotFound as e:
            warnings.append(f"{b.vendor_id}: document not found ({e}); vendor skipped, nothing was invented for it")
    if len(vendors) < 2:
        raise ProcureSenseError("fewer than two bids with readable documents; cannot level")
    vids = [b.vendor_id for b in vendors]

    # 1. RFQ checklist
    rfq = X.extract_rfq(ctx, req.rfq_doc, tax)
    required, rfq_src = [], {}
    for it in rfq.required_items:
        s = sv(it.doc_id, it.locator, it.quote)
        if not s.verified:
            warnings.append(f"RFQ item {it.scope_item_id} dropped: quote not verified")
            continue
        if it.scope_item_id not in labels and not it.scope_item_id.startswith("S-CUSTOM-"):
            warnings.append(f"RFQ item id {it.scope_item_id} is not in the taxonomy; dropped")
            continue
        labels.setdefault(it.scope_item_id, it.label)
        required.append(it.scope_item_id); rfq_src[it.scope_item_id] = s
    if not required:
        raise ProcureSenseError("no verified required scope items found in the RFQ")
    allowed = set(labels)
    tax_all = tax + [{"id": i, "label": labels[i], "synonyms": []} for i in required if i not in {t["id"] for t in tax}]
    req_txt = "\n".join(f"{i}: {labels[i]}" for i in required)
    req_txt += "\n\nFull RFQ text (use it to spot ratings or quantities a bid does not meet):\n" + "\n".join(b.text for b in store.get(req.rfq_doc).blocks)[:4000]
    universe = required + [t["id"] for t in tax if t["id"] not in required]

    entries: list[Entry] = []
    cell: dict[tuple, dict] = {}
    base, priced, terms_out = {}, defaultdict(dict), {}
    weeks, demoted = {}, 0
    lower_priced, unmapped = defaultdict(list), defaultdict(list)

    for b in vendors:
        v = b.vendor_id
        ext = X.extract_bid(ctx, v, b.doc_ids, tax_all, req_txt, warnings)
        guard = X.keyword_guard(ctx, v, b.doc_ids, ext, tax_all)

        # ---- base price
        bp = ext.base_price
        bsrc = sv(bp.doc_id, bp.locator, bp.quote) if bp else None
        if bp and bsrc.verified:
            base[v] = (bp.amount, bp.currency, bsrc)
        else:
            base[v] = (None, bp.currency if bp else "USD", None)
            warnings.append(f"{v}: no verified base price; price comparison for this vendor is unavailable")
            extra_flags.append(dict(finding_id=None, reason=f"{v} base price missing or unverified", what_to_check=f"Read {v}'s price schedule"))
        # ---- priced items
        for pl in ext.priced_items:
            s = sv(pl.doc_id, pl.locator, pl.quote)
            if not s.verified:
                warnings.append(f"{v}: priced line '{pl.description}' ignored (quote not verified)"); continue
            if pl.scope_item_id in allowed:
                prev = priced[v].get(pl.scope_item_id)
                priced[v][pl.scope_item_id] = ((prev[0] if prev else 0) + pl.amount, prev[1] if prev else s)
            else:
                unmapped[v].append(dict(description=pl.description, amount=pl.amount, currency=pl.currency, sources=[s.model_dump()]))
        # ---- scope statements (+ guard)
        cands = defaultdict(list)
        for st in ext.statements:
            if st.scope_item_id not in allowed:
                warnings.append(f"{v}: statement for unknown scope item '{st.scope_item_id}' dropped"); continue
            if st.status == "not_mentioned":
                continue
            s = sv(st.doc_id, st.locator, st.quote)
            if not s.verified and st.status in ("included", "partial"):
                demoted += 1
                warnings.append(f"{v}: '{st.scope_item_id}' {st.status} claim has an unverified quote; treated as not_mentioned")
                continue
            cands[st.scope_item_id].append((st.status, s, st.note, False))
        for g in guard:
            if g.classification == "exclusion" and g.scope_item_id in allowed:
                s = sv(g.doc_id, g.locator, g.quote)
                if s.verified:
                    cands[g.scope_item_id].append(("excluded", s, g.summary, True))
                    warnings.append(f"{v}: exclusion of {g.scope_item_id} found only by the keyword guard")
            elif g.classification in ("qualification", "exclusion"):
                s = sv(g.doc_id, g.locator, g.quote)
                if s.verified:
                    warnings.append(f"{v}: price condition found only by the keyword guard: {g.summary or g.quote[:60]}")
                    entries.append(Entry(v, None, Finding(id=fid(), kind="price_qualification", severity="medium", confidence=0,
                                  statement=f"{v} has a price condition: {g.summary or g.quote[:80]}", sources=[s]), 1.0, 0.5))
        for item in universe:
            c = cands.get(item)
            if not c:
                cell[(v, item)] = dict(status="not_mentioned", note="", sources=[], finding_id=None, guard=False); continue
            if len({x[0] for x in c}) > 1:
                extra_flags.append(dict(finding_id=None, reason=f"{v}: sources disagree on {item}",
                                        what_to_check=f"Statuses found: {sorted({x[0] for x in c})}"))
            pick = sorted(c, key=lambda x: RESTRICT.index(x[0]))[0]
            cell[(v, item)] = dict(status=pick[0], note=pick[2], sources=[pick[1]], finding_id=None, guard=pick[3])
        # ---- findings per required item
        for item in required:
            cl = cell[(v, item)]
            if cl["status"] in ("excluded", "by_others"):
                agree = 1.0 if (X.TRIGGER.search(cl["sources"][0].quote) and not cl["guard"]) else 0.5
                f = Finding(id=fid(), kind="hidden_exclusion", severity="high", confidence=0,
                            statement=f"{v} does not include {labels[item]} ({cl['status'].replace('_', ' ')}).", sources=cl["sources"])
                entries.append(Entry(v, item, f, 1.0, agree))
            elif cl["status"] == "partial":
                f = Finding(id=fid(), kind="scope_gap", severity="medium", confidence=0,
                            statement=f"{v} only partly covers {labels[item]}.", sources=cl["sources"])
                entries.append(Entry(v, item, f, 0.7, 0.5))
            elif cl["status"] == "not_mentioned":
                f = Finding(id=fid(), kind="scope_gap", severity="medium", confidence=0,
                            statement=f"{v} does not mention {labels[item]}, which the RFQ requires.", sources=[rfq_src[item]])
                entries.append(Entry(v, item, f, 0.5, 0.5))
        # ---- qualifications, non-conformities
        for q in ext.qualifications:
            s = sv(q.doc_id, q.locator, q.quote)
            if s.verified:
                entries.append(Entry(v, None, Finding(id=fid(), kind="price_qualification", severity="medium", confidence=0,
                                statement=f"{v} price condition ({q.kind}): {q.summary}", sources=[s]), 1.0,
                                1.0 if X.TRIGGER.search(q.quote) else 0.5))
        for nc in ext.non_conformities:
            s = sv(nc.doc_id, nc.locator, nc.quote)
            res = qcompare(">=", units.parse_quantity(nc.bid_value_text), units.parse_quantity(nc.rfq_value_text))
            if res is True:
                continue
            f = Finding(id=fid(), kind="non_conforming_item", severity="high" if res is False else "medium", confidence=0,
                        statement=f"{v} offers {nc.bid_value_text} for {nc.description}; the RFQ requires {nc.rfq_value_text}." if res is False
                        else f"{v}: cannot compare '{nc.bid_value_text}' with RFQ '{nc.rfq_value_text}' for {nc.description}.",
                        sources=[s], needs_human_review=(res is None), review_reason=None if res is not None else "values not comparable")
            entries.append(Entry(v, None, f, 1.0 if res is False else 0.5, 0.5))
        # ---- terms
        t = {}
        for k, fact in ext.terms.items():
            if not fact: continue
            s = sv(fact.doc_id, fact.locator, fact.quote)
            if not s.verified:
                warnings.append(f"{v}: term '{k}' dropped (quote not verified)"); continue
            q = units.parse_quantity(fact.value_text or "")
            val = fact.value_text
            if k == "lead_time" and q and units.to_weeks(q) is not None: val = round(units.to_weeks(q), 2)
            if k == "price_validity" and q and units.to_weeks(q) is not None: val = round(units.to_weeks(q) * 7)
            if k == "warranty" and q and units.to_weeks(q) is not None: val = round(units.to_weeks(q) * 12 / 52)
            t[{"lead_time": "quoted_lead_time_weeks", "price_validity": "price_validity_days", "warranty": "warranty_months"}.get(k, k)] = \
                dict(value=val, original_text=fact.value_text, sources=[s.model_dump()])
            if k == "lead_time": weeks[v] = val if isinstance(val, float) else None
            if k == "price_validity" and rfq.validity and q:
                rq = units.parse_quantity(rfq.validity.value_text or "")
                if qcompare(">=", q, rq) is False:
                    entries.append(Entry(v, None, Finding(id=fid(), kind="price_qualification", severity="medium", confidence=0,
                                    statement=f"{v} price validity ({fact.value_text}) is shorter than the RFQ asks ({rfq.validity.value_text}).",
                                    sources=[s]), 1.0, 1.0))
        t["escalation_clause"] = dict(value=any(q.kind == "escalation" for q in ext.qualifications) or None, original_text=None, sources=[])
        terms_out[v] = t

    # 2. verify findings (drop / flag per guide 5.4), then compute confidence from checkable signals
    kept, vw = verify_findings([e.finding for e in entries], store, S.quote_match_min)
    warnings.extend(vw)
    by_id = {e.finding.id: e for e in entries}
    final = []
    for f in kept:
        e = by_id[f.id]
        ok = all(s.verified for s in f.sources) if f.sources else False
        c = finding_confidence(ok, e.agree, e.directness, 1.0)
        if f.needs_human_review: c = min(c, 0.4)
        f = f.model_copy(update={"confidence": c}); e.finding = f; final.append(f)
        if e.item and f.kind in ("hidden_exclusion", "scope_gap"):
            cell[(e.vendor_id, e.item)]["finding_id"] = f.id
    # required item missing everywhere = probably an RFQ problem
    for item in required:
        if all(cell[(v, item)]["status"] == "not_mentioned" for v in vids):
            extra_flags.append(dict(finding_id=None, reason=f"No vendor mentions {labels[item]}", what_to_check="Check whether the RFQ item is clear, or ask all vendors"))

    # 3. level + rank + decide (code only)
    status_map = {k: c["status"] for k, c in cell.items()}
    ptable, pflags = level_prices(vids, base, priced, status_map, required)
    extra_flags += [dict(finding_id=None, reason=f["reason"], what_to_check=f["what_to_check"]) for f in pflags]
    scope_counts = {v: (sum(status_map[(v, i)] == "included" for i in required), sum(status_map[(v, i)] == "partial" for i in required)) for v in vids}
    ranking = score_vendors(vids, ptable, scope_counts, weeks, opts.weights, len(required), opts.required_date, opts.order_date)
    top = ranking[0]["vendor_id"]
    cur = {r["currency"] for r in ptable if r["base_price"] is not None}
    mixed = len(cur) > 1
    top_entries = [e.finding for e in by_id.values() if e.vendor_id == top and e.finding in final]
    conditions = [f"Clarify before award: {f.statement}" for f in top_entries if f.severity in ("medium", "high", "critical")]
    top_unver = any(f.review_reason == "quote not verified" for f in top_entries)
    rec = decide(ranking, ptable, opts.tie_gap_pct, mixed, top_unver, conditions)
    for r in rec["review_reasons"]:
        extra_flags.append(dict(finding_id=None, reason=f"Decision needs a person: {r}", what_to_check="Review the ranking and price table"))
    rec["rationale"] = []
    if rec["vendor_id"]:
        tr = next(r for r in ranking if r["vendor_id"] == top)
        rec["rationale"].append(f"{top} has the best overall score ({tr['score']}); breakdown {tr['score_breakdown']}.")
        lp = next(r for r in ptable if r["vendor_id"] == top)["leveled_price"]
        rec["rationale"].append(f"Leveled price {lp:,.0f} versus lowest-as-quoted vendor "
                                f"{min((r for r in ptable if r['base_price']), key=lambda r: r['base_price'])['vendor_id']}.")
    for r in ranking:
        vf = [f.id for f in final if by_id[f.id].vendor_id == r["vendor_id"] and f.severity in ("high", "critical", "medium")]
        r["reasons"] = [f"Open issues: {', '.join(vf)}" if vf else "No open issues"]

    # 4. confidence, review, envelope
    total_cells = len(vids) * len(required)
    coverage = max(0.0, 1 - demoted / total_cells) if total_cells else 0.0
    tconf = tool_confidence(final, coverage)
    status, final, queue = apply_review(final, tconf, extra_flags, S.review_threshold)
    quoted = {v: weeks.get(v) for v in vids}
    pt = {r["vendor_id"]: r for r in ptable}
    handoff = dict(package_id=req.package_id, recommended_vendor_id=rec["vendor_id"], decision=rec["decision"],
                   ranking=[dict(vendor_id=r["vendor_id"], leveled_price=pt[r["vendor_id"]]["leveled_price"],
                                 currency=pt[r["vendor_id"]]["currency"], quoted_lead_time_weeks=quoted[r["vendor_id"]],
                                 price_comparable=pt[r["vendor_id"]]["price_comparable"]) for r in ranking],
                   open_issues=rec["conditions"])
    for r in ptable:  # make JSON-safe
        r["base_price_source"] = r["base_price_source"].model_dump() if r["base_price_source"] else None
        for a in r["adders"]: a["sources"] = [s.model_dump() for s in a["sources"]]
    matrix = [dict(scope_item_id=i, label=labels[i], required=i in required,
                   cells={v: dict(status=cell[(v, i)]["status"], note=cell[(v, i)]["note"],
                                  sources=[s.model_dump() for s in cell[(v, i)]["sources"]], finding_id=cell[(v, i)]["finding_id"])
                          for v in vids}) for i in universe]
    recommendation = {k: rec[k] for k in ("decision", "vendor_id", "rationale", "conditions")}
    if rec["review_reasons"]: recommendation["review_reasons"] = rec["review_reasons"]
    nex = sum(f.kind == "hidden_exclusion" for f in final)
    lowq = min((r for r in ptable if r["base_price"]), key=lambda r: r["base_price"])["vendor_id"] if any(r["base_price"] for r in ptable) else None
    lowl = min((r for r in ptable if r["leveled_price"]), key=lambda r: r["leveled_price"])["vendor_id"] if any(r["leveled_price"] for r in ptable) else None
    summary = (f"{len(vids)} bids compared on {len(required)} required scope items; {nex} hidden exclusion(s) found. "
               f"Lowest as quoted: {lowq}; lowest after leveling: {lowl}. "
               + (f"Recommendation: {rec['decision'].replace('_', ' ')} for {rec['vendor_id']}." if rec["vendor_id"]
                  else "No vendor is recommended: a person must decide (" + "; ".join(rec["review_reasons"]) + ")."))
    result = dict(scope_matrix=matrix, price_table=ptable, terms=terms_out, ranking=ranking, recommendation=recommendation,
                  unmapped_priced_lines=dict(unmapped), review_queue=queue)
    return build_envelope("bid_leveling", ctx, status, tconf, summary, result, final, warnings, handoff)
