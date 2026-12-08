from helpers import make_settings, fake_llm
import csv, shutil
from pathlib import Path
from procuresense.core.context import make_context
from procuresense.core.models import Envelope
from procuresense.tools import lead_time as LT

DATA = Path(__file__).resolve().parents[1] / "data"
PROFILE = {"type": "lv_switchgear", "attributes": {"voltage_class": "480V", "rating": "4000 A", "configuration": "custom", "quantity": 2, "region": "US"}}


def ctx(data=DATA):
    return make_context(settings=make_settings(data))


def go(equipment=PROFILE, **kw):
    return LT.run(LT.Request(equipment=equipment, order_date="2027-01-25", **kw), ctx())


def test_range_has_sources_and_validates():
    env = go(vendor_quoted_weeks=36)
    Envelope.model_validate(env.model_dump())
    e = env.result["estimate"]
    assert e["p10_weeks"] <= e["p50_weeks"] <= e["p90_weeks"]
    assert env.result["reference_rows_used"] and all(s.verified for f in env.findings for s in f.sources)
    assert env.meta.llm_calls == 0


def test_unknown_equipment_abstains():
    env = go(equipment={"type": "ups", "attributes": {}}, vendor_quoted_weeks=20)
    assert env.result["estimate"] is None and env.status == "needs_human_review"
    assert env.findings[0].kind == "insufficient_evidence" and env.handoff["p50_weeks"] is None


def test_deterministic():
    a, b = go(), go()
    assert a.result["estimate"] == b.result["estimate"]


def test_conflicting_sources_widen_and_flag_weak():
    env = go()
    assert env.result["evidence_strength"] == "weak" and env.status == "needs_human_review"
    est = env.result["estimate"]
    assert est["p10_weeks"] <= 20 and est["open_ended_upper"] and est["p90_weeks"] >= 84
    assert any("disagree" in f.statement for f in env.findings)


def test_quote_below_p10(tmp_path):
    env = go(vendor_quoted_weeks=8)
    assert env.result["vendor_quote_check"]["position"] == "below_p10"
    assert any(f.kind == "quote_realism" for f in env.findings)


def test_every_reference_row_has_provenance():
    rows = list(csv.DictReader((DATA / "reference" / "lead_time_reference.csv").open()))
    assert len(rows) >= 10
    for r in rows:
        assert r["source_url"].startswith("http") and r["source_publisher"] and r["retrieved_on"] and r["snippet"], r["ref_id"]
        assert len(r["snippet"].split()) < 25, r["ref_id"]


def test_missing_reference_file_is_an_error_envelope(tmp_path):
    env = LT.run(LT.Request(equipment=PROFILE, order_date="2027-01-25"), ctx(tmp_path))
    assert env.status == "error"


def test_bad_order_date():
    env = LT.run(LT.Request(equipment=PROFILE, order_date="25/01/2027"), ctx())
    assert env.status == "error" and "order_date" in env.warnings[0]
