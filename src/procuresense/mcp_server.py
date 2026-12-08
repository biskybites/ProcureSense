"""MCP server: exposes all four ProcureSense tools. Every call returns the standard envelope; nothing raises to the client."""
from mcp.server.fastmcp import FastMCP
from procuresense.tools import bid_leveling, compliance, lead_time, delivery_risk
from procuresense.core.context import make_context

mcp = FastMCP("procuresense")


@mcp.tool()
def level_bids(package_id: str, rfq_doc: str, bids: list[dict], options: dict | None = None) -> dict:
    """Compare competing vendor bids for one equipment package on a common scope.
    Use when several bids exist for the same package and you need hidden exclusions, a leveled price
    and an award recommendation. `bids` = [{"vendor_id": "V-APEX", "doc_ids": ["...pdf"]}, ...]; doc ids are
    paths relative to DATA_DIR. Returns the standard envelope (status, confidence, findings with verified
    quotes, handoff). Nothing is invented: unmentioned scope is reported as not_mentioned."""
    ctx = make_context()
    try:
        req = bid_leveling.Request(package_id=package_id, rfq_doc=rfq_doc, bids=bids, options=options or {})
    except Exception as e:
        from procuresense.tools._compat import error_envelope
        return error_envelope("bid_leveling", ctx, f"invalid request: {e}").model_dump()
    return bid_leveling.run(req, ctx).model_dump()

@mcp.tool()
def check_compliance(spec_doc: str, submittal_docs: list[str], vendor_id: str | None = None, options: dict | None = None) -> dict:
    """Check a supplier submittal against a specification, requirement by requirement.
    Use after an award, when datasheets/ratings/certificates must be checked against the spec before approving manufacture.
    `spec_doc` and `submittal_docs` are doc ids (paths relative to DATA_DIR). Each requirement is marked complies / deviates /
    missing / unclear with the spec quote and the submittal quote. Compliance is only claimed from an explicit, verified quote;
    silence is reported as missing. Returns the standard envelope (handoff: overall_status, blocking_deviation_req_ids,
    missing_req_ids, resubmittal_likely)."""
    ctx = make_context()
    try:
        req = compliance.Request(spec_doc=spec_doc, submittal_docs=submittal_docs, vendor_id=vendor_id, options=options or {})
    except Exception as e:
        from procuresense.tools._compat import error_envelope
        return error_envelope("compliance", ctx, f"invalid request: {e}").model_dump()
    return compliance.run(req, ctx).model_dump()


@mcp.tool()
def predict_lead_time(equipment: dict, order_date: str, vendor_quoted_weeks: float | None = None, context_notes: str | None = None, options: dict | None = None) -> dict:
    """Give an honest delivery range (P10 / P50 / P90 weeks and dates) for a piece of equipment, with sources.
    Use before committing dates, or to test whether a vendor's promised lead time is believable.
    `equipment` = {"type": "lv_switchgear", "attributes": {"voltage_class": "480V", "rating": "4000 A", "configuration": "custom", "region": "US"}};
    supported types are those in the sourced reference table (lv_switchgear, mv_switchgear, dry_type_transformer, pad_mount_transformer, power_transformer, generator).
    `order_date` is YYYY-MM-DD. Unknown types abstain (estimate null) instead of guessing. Weak or conflicting evidence widens the range and is flagged for a person.
    Returns the standard envelope (handoff: p10/p50/p90 weeks and dates, evidence_strength, quote_check)."""
    ctx = make_context()
    try:
        req = lead_time.Request(equipment=equipment, order_date=order_date, vendor_quoted_weeks=vendor_quoted_weeks, context_notes=context_notes, options=options or {})
    except Exception as e:
        from procuresense.tools._compat import error_envelope
        return error_envelope("lead_time", ctx, f"invalid request: {e}").model_dump()
    return lead_time.run(req, ctx).model_dump()


@mcp.tool()
def assess_delivery_risk(schedule_doc: str, po_doc: str, as_of_date: str, notes_doc: str | None = None, upstream: dict | None = None, options: dict | None = None) -> dict:
    """Rank the purchase orders that will really hold up the project and suggest actions.
    Use when you have a schedule (CSV/XLSX) and a purchase-order list (CSV/XLSX), optionally dated vendor notes (md/txt).
    Doc ids are paths relative to DATA_DIR. `as_of_date` is YYYY-MM-DD (the system clock is never used).
    `upstream` optionally carries the handoffs of the other tools: {"lead_time": <handoff of predict_lead_time>, "compliance": <handoff of check_compliance>}.
    Float absorbs delay, delivered items carry no risk, and items that cannot be joined are listed rather than dropped.
    Returns the standard envelope (handoff: top_risks, critical_count, needs_escalation)."""
    ctx = make_context()
    try:
        req = delivery_risk.Request(schedule_doc=schedule_doc, po_doc=po_doc, as_of_date=as_of_date, notes_doc=notes_doc, upstream=upstream, options=options or {})
    except Exception as e:
        from procuresense.tools._compat import error_envelope
        return error_envelope("delivery_risk", ctx, f"invalid request: {e}").model_dump()
    return delivery_risk.run(req, ctx).model_dump()


if __name__ == "__main__":
    mcp.run()
