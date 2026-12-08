from helpers import make_settings, fake_llm
import shutil
from pathlib import Path
import pytest
from procuresense.core.context import make_context
from procuresense.core.models import Envelope
from procuresense.tools import delivery_risk as DR
from evals.eval_delivery_risk import score

DATA = Path(__file__).resolve().parents[1] / "data"
A = "scenario_a_switchgear/"
UP = {"compliance": {"vendor_id": "V-BRIGHTLINE", "blocking_deviation_req_ids": ["R-003", "R-006"], "resubmittal_likely": True}}


def ctx(data=DATA):
    return make_context(settings=make_settings(data))


def req(**kw):
    d = dict(schedule_doc=A + "schedule.csv", po_doc=A + "purchase_orders.csv", notes_doc=A + "vendor_notes.md", as_of_date="2027-03-15")
    d.update(kw)
    return DR.Request(**d)


def test_scenario_a_matches_planted_truth():
    env = DR.run(req(upstream=UP), ctx())
    Envelope.model_validate(env.model_dump())
    m = score(env.model_dump(), DATA / A / "ground_truth_delivery_risk.json")
    assert m["top3_recall"] == 1.0 and m["decoys_in_top5"] == [] and m["false_alarm_rate"] == 0
    assert m["level_accuracy"] == 1.0 and m["unlinked_ok"] and m["inferred_ok"] and m["citation_validity"] == 1.0
    assert env.llm_calls == 0 if hasattr(env, "llm_calls") else env.meta.llm_calls == 0


def test_compliance_upstream_changes_the_result():
    without = {r["po_id"]: r["risk_level"] for r in DR.run(req(), ctx()).result["risks"]}
    with_up = {r["po_id"]: r["risk_level"] for r in DR.run(req(upstream=UP), ctx()).result["risks"]}
    assert without["PO-1002"] == "low" and with_up["PO-1002"] == "medium"


def test_float_absorbs_delay_and_decoy_stays_low():
    r = {x["po_id"]: x for x in DR.run(req(upstream=UP), ctx()).result["risks"]}
    assert r["PO-1009"]["delay_days_p50"] > 0 and r["PO-1009"]["schedule_impact_days"] == 0 and r["PO-1009"]["risk_level"] == "low"
    assert any(s["rule_id"] == "R1" for s in r["PO-1009"]["warning_signs"])         # R1 fires, but float absorbs it


def test_delivered_item_has_no_risk_even_with_hedging_note():
    r = {x["po_id"]: x for x in DR.run(req(), ctx()).result["risks"]}
    assert r["PO-1012"]["risk_level"] == "low" and r["PO-1012"]["warning_signs"] == []


def test_unlinked_and_inferred():
    res = DR.run(req(), ctx()).result
    assert [u["po_id"] for u in res["unlinked_pos"]] == ["PO-1019"]
    assert any(d["kind"] == "inferred_link" and "PO-1010" in d["detail"] for d in res["data_quality"])


def test_unlinked_po_with_hedging_note_goes_to_a_person():
    env = DR.run(req(), ctx())
    assert env.status == "needs_human_review" and any("PO-1019" in q["reason"] for q in env.result["review_queue"])


def test_missing_column_is_named(tmp_path):
    shutil.copytree(DATA, tmp_path / "d")
    p = tmp_path / "d" / A / "purchase_orders.csv"
    rows = p.read_text().splitlines()
    cols = rows[0].split(",")
    i = cols.index("promised_delivery")
    p.write_text("\n".join(",".join(c for j, c in enumerate(r.split(",")) if j != i) for r in rows) + "\n")
    env = DR.run(req(), ctx(tmp_path / "d"))
    assert env.status == "error" and "promised_delivery" in env.warnings[0]


def test_invalid_date_is_reported_not_guessed(tmp_path):
    shutil.copytree(DATA, tmp_path / "d")
    p = tmp_path / "d" / A / "purchase_orders.csv"
    p.write_text(p.read_text().replace("2027-08-20", "20/08/2027"))
    env = DR.run(req(), ctx(tmp_path / "d"))
    assert any(d["kind"] == "invalid_date" for d in env.result["data_quality"])
    assert "PO-1001" not in [r["po_id"] for r in env.result["risks"]]
    assert any("PO-1001" in q["reason"] for q in env.result["review_queue"])


def test_same_input_same_output():
    a = DR.run(req(upstream=UP), ctx()).result["risks"]
    b = DR.run(req(upstream=UP), ctx()).result["risks"]
    assert a == b


def test_lead_time_upstream_moves_expected_date():
    lt = {"equipment_type": "lv_switchgear", "p10_weeks": 40, "p50_weeks": 50, "p90_weeks": 60, "evidence_strength": "moderate"}
    r = {x["po_id"]: x for x in DR.run(req(upstream={"lead_time": lt}), ctx()).result["risks"]}
    assert r["PO-1001"]["expected_delivery_p50"] > "2027-08-20"
    assert any(s["rule_id"] == "R2" for s in r["PO-1001"]["warning_signs"])         # promised 30 weeks < P10 of 40
