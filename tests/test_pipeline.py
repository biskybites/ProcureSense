from helpers import make_settings, fake_llm
import json
from pathlib import Path
from procuresense.core.llm import LLM
from procuresense import pipeline, crosscheck
import fake_bid_llm, fake_compliance_llm

DATA = Path(__file__).resolve().parents[1] / "data"


def factory():
    seq = iter([fake_bid_llm.make_fake(), fake_compliance_llm.make_fake()])
    return lambda s: fake_llm(next(seq, lambda p, u: {}), make_settings(DATA))


def test_full_pipeline_on_scenario_a(tmp_path):
    res = pipeline.run_scenario(DATA / "scenario_a_switchgear", data_dir=DATA, out_root=tmp_path, llm_factory=factory())
    env = res["envelopes"]
    assert all(env[k]["status"] != "error" for k in env), {k: env[k]["warnings"] for k in env}
    assert env["bid_leveling"]["handoff"]["recommended_vendor_id"] == "V-BRIGHTLINE"
    assert env["compliance"]["handoff"]["overall_status"] == "non_compliant"
    rules = {c["rule"] for c in res["crosschecks"]}
    assert "X1" in rules and "X3" in rules and "X5" in rules          # recommended vendor does not comply
    assert res["status"] == "needs_human_review"
    md = res["report_md"]
    for h in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 8."):
        assert h in md
    assert (Path(res["out_dir"]) / "suite_report.md").exists() and (Path(res["out_dir"]) / "run_log.jsonl").exists()
    # compliance handoff reached tool 4: PO-1002 is medium because of tool 2
    risks = {r["po_id"]: r for r in env["delivery_risk"]["result"]["risks"]}
    assert any(s["rule_id"] == "R5" for s in risks["PO-1002"]["warning_signs"])


def test_crosscheck_x2_and_x4():
    bl = dict(status="ok", handoff=dict(recommended_vendor_id="V-X", ranking=[dict(vendor_id="V-X", quoted_lead_time_weeks=10)]))
    lt = dict(status="ok", handoff=dict(equipment_type="lv_switchgear", p10_weeks=30, p90_weeks=60, p90_date="2027-09-01", quote_check="below_p10", evidence_strength="moderate"))
    dr = dict(status="ok", result=dict(risks=[dict(po_id="PO-1", item="x", equipment_type="lv_switchgear", delivered=False, need_on_site="2027-08-02", risk_level="low", risk_score=3)]))
    rules = {c["rule"] for c in crosscheck.run_checks(dict(bid_leveling=bl, lead_time=lt, delivery_risk=dr))}
    assert {"X2", "X4"} <= rules
