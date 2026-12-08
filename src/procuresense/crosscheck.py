"""Deterministic cross-checks between tools (guide 6.4). Reads only envelope dicts / handoffs."""


def run_checks(env: dict) -> list[dict]:
    """env = {"bid_leveling": envelope|None, "compliance": ..., "lead_time": ..., "delivery_risk": ...}. Returns warnings."""
    out = []
    bl, cp, lt, dr = (env.get(k) for k in ("bid_leveling", "compliance", "lead_time", "delivery_risk"))
    if bl and cp and bl["status"] != "error" and cp["status"] != "error":
        v = bl["handoff"].get("recommended_vendor_id")
        ch = cp["handoff"]
        if v and ch.get("vendor_id") == v and (ch.get("blocking_deviation_req_ids") or ch.get("missing_req_ids")):
            nxt = next((r["vendor_id"] for r in bl["handoff"].get("ranking", []) if r["vendor_id"] != v), None)
            out.append(dict(rule="X1", severity="high", needs_review=True,
                            message=f"The recommended vendor {v} does not comply: blocking deviations {', '.join(ch.get('blocking_deviation_req_ids') or ['none'])}; "
                                    f"missing mandatory items {', '.join(ch.get('missing_req_ids') or ['none'])}."
                                    + (f" The next-ranked vendor in the leveling is {nxt}; its submittal has not been checked." if nxt else "")))
    if bl and lt and lt["status"] != "error" and lt["handoff"].get("p10_weeks") is not None:
        v = bl["handoff"].get("recommended_vendor_id")
        q = next((r["quoted_lead_time_weeks"] for r in bl["handoff"].get("ranking", []) if r["vendor_id"] == v), None)
        h = lt["handoff"]
        if q is not None and h.get("quote_check") in ("below_p10", "above_p90"):
            out.append(dict(rule="X2", severity="medium", needs_review=False,
                            message=f"{v} quoted {q:g} weeks; the sourced evidence range is {h['p10_weeks']:g} to {h['p90_weeks']:g} weeks, so the quote is "
                                    f"{'unusually short' if h['quote_check'] == 'below_p10' else 'unusually long'}."))
    if cp and cp["status"] != "error" and cp["handoff"].get("resubmittal_likely"):
        out.append(dict(rule="X3", severity="medium", needs_review=False,
                        message="A resubmittal is likely, which adds time before manufacture can be released. The added time is not quantified here because no sourced figure exists; "
                                "ask the vendor for its resubmittal turnaround."))
    if lt and dr and lt["status"] != "error" and dr["status"] != "error" and lt["handoff"].get("p90_date"):
        et, p90d = lt["handoff"]["equipment_type"], lt["handoff"]["p90_date"]
        for r in dr["result"]["risks"]:
            if r.get("equipment_type") == et and not r.get("delivered") and r.get("need_on_site") and p90d > r["need_on_site"]:
                out.append(dict(rule="X4", severity="high", needs_review=False,
                                message=f"{r['po_id']} ({r['item']}): the lead-time P90 date {p90d} is later than the need-on-site date {r['need_on_site']}; "
                                        f"delivery-risk rated it {r['risk_level']} (score {r['risk_score']}). Lead-time evidence is {lt['handoff']['evidence_strength']}."))
    for name, e in env.items():
        if e and e["status"] in ("needs_human_review", "error"):
            out.append(dict(rule="X5", severity="medium", needs_review=True, message=f"{name} returned {e['status']}."))
    return out


def suite_status(env: dict, checks: list[dict]) -> str:
    if any(e and e["status"] in ("needs_human_review", "error") for e in env.values()) or any(c["needs_review"] for c in checks):
        return "needs_human_review"
    return "ok"


def review_queue(env: dict, checks: list[dict]) -> list[dict]:
    q = []
    for name, e in env.items():
        if not e: continue
        if e["status"] == "error":
            q.append(dict(tool=name, reason="tool error", what_to_check="; ".join(e["warnings"])))
        for item in e["result"].get("review_queue", []):
            q.append(dict(tool=name, **item))
    q += [dict(tool="crosscheck", reason=c["rule"], what_to_check=c["message"]) for c in checks if c["needs_review"] and c["rule"] != "X5"]
    return q
