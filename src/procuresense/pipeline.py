"""Runs tools 1 -> 2 -> 3 -> 4 on a scenario folder (guide 6.3). Demo harness: a fixed order, not a conductor."""
import json, time
from pathlib import Path
from .tools._compat import make_ctx, error_envelope
from .core.runlog import RunLog
from .tools import bid_leveling, compliance, lead_time, delivery_risk
from . import crosscheck, report


def run_scenario(scenario_dir: str | Path, data_dir: str | Path = "data", out_root: str | Path = "out", llm_factory=None, write=True) -> dict:
    """scenario_dir: path of the folder that holds scenario.json. doc ids in the manifest are relative to data_dir.
    llm_factory(settings) -> LLM lets tests pass a fake; default is the real model from .env."""
    sc = json.loads((Path(scenario_dir) / "scenario.json").read_text())
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = Path(out_root) / sc["scenario_id"] / stamp
    log = RunLog((out / "run_log.jsonl") if write else None, f"pipeline-{stamp}")
    def ctx():
        return make_ctx(data_dir=data_dir, llm_factory=llm_factory, runlog=log)   # one run log for the whole pipeline
    def done(name, e):
        m = e.meta.model_dump() if hasattr(e, "meta") else {}
        log.event(name, "final", status=e.status, confidence=e.confidence, warnings=e.warnings, **m)
        return e
    env, notes = {}, []
    # 1 bid leveling
    env["bid_leveling"] = done("bid_leveling", bid_leveling.run(bid_leveling.Request(package_id=sc["package_id"], rfq_doc=sc["rfq_doc"], bids=sc["bids"], options={}), ctx())).model_dump()
    bl = env["bid_leveling"]
    vendor = bl["handoff"].get("recommended_vendor_id") if bl["status"] != "error" else None
    quoted = next((r["quoted_lead_time_weeks"] for r in bl["handoff"].get("ranking", []) if r["vendor_id"] == vendor), None)
    # 2 compliance
    sub = sc.get("submittals", {}).get(vendor) if vendor else None
    if vendor and sub:
        env["compliance"] = done("compliance", compliance.run(compliance.Request(spec_doc=sc["spec_doc"], submittal_docs=[sub], vendor_id=vendor), ctx())).model_dump()
    else:
        env["compliance"] = None
        notes.append("Compliance was skipped: " + ("tool 1 named no vendor (human review)." if not vendor else f"no submittal is listed for {vendor}."))
    # 3 lead time
    prof = json.loads((Path(data_dir) / sc["equipment_profile"]).read_text())
    env["lead_time"] = done("lead_time", lead_time.run(lead_time.Request(equipment=prof["equipment"], order_date=sc.get("order_date") or prof["order_date"], vendor_quoted_weeks=quoted), ctx())).model_dump()
    # 4 delivery risk
    up = {}
    if env["lead_time"]["status"] != "error" and env["lead_time"]["handoff"].get("p50_weeks") is not None: up["lead_time"] = env["lead_time"]["handoff"]
    if env["compliance"] and env["compliance"]["status"] != "error": up["compliance"] = env["compliance"]["handoff"]
    env["delivery_risk"] = done("delivery_risk", delivery_risk.run(delivery_risk.Request(schedule_doc=sc["schedule_doc"], po_doc=sc["po_doc"], notes_doc=sc.get("notes_doc"), as_of_date=sc["as_of_date"], upstream=up or None), ctx())).model_dump()
    # cross-checks + report
    checks = crosscheck.run_checks(env)
    result = dict(scenario_id=sc["scenario_id"], status=crosscheck.suite_status({k: v for k, v in env.items() if v}, checks), notes=notes,
                  envelopes=env, crosschecks=checks, review_queue=crosscheck.review_queue(env, checks), out_dir=str(out))
    md = report.build(sc, env, checks, result["review_queue"], notes, result["status"])
    result["report_md"] = md
    if write:
        for k, v in env.items():
            if v: (out / f"{k}.json").write_text(json.dumps(v, indent=1))
        (out / "suite_report.md").write_text(md)
        (out / "crosschecks.json").write_text(json.dumps(checks, indent=1))
    return result
