from helpers import make_settings, fake_llm
import json
from procuresense.core.context import make_context
from procuresense.core.llm import LLM
from procuresense.core.models import Envelope
from procuresense.tools import compliance as cp
from procuresense.tools.compliance.judge import judge_numeric, judge_standards
from fake_compliance_llm import make_fake, DATA, SPEC, SUB
from evals.eval_compliance import score

GT = DATA / "scenario_a_switchgear" / "ground_truth.json"


def req(**kw):
    return cp.Request(spec_doc=SPEC, submittal_docs=[SUB], vendor_id="V-BRIGHTLINE", **kw)


def go(fake, **kw):
    s = make_settings(DATA)
    return cp.run(req(**kw), make_context(llm=fake_llm(fake, s), settings=s))


def rows(env):
    return {r["req_id"]: r for r in env.result["requirements"]}


def test_scenario_a_matches_ground_truth():
    env = go(make_fake())
    Envelope.model_validate(env.model_dump())
    sc = score(env.model_dump(), GT)
    assert sc["status_accuracy"] == 1.0, sc
    assert sc["false_compliance_rate"] == 0 and sc["deviation_recall"] == 1.0 and sc["citation_validity"] == 1.0
    h = env.handoff
    assert h["overall_status"] == "non_compliant" and h["resubmittal_likely"] is True
    assert h["blocking_deviation_req_ids"] == ["R-003", "R-006", "R-009", "R-018"]
    assert h["missing_req_ids"] == ["R-023", "R-024"]
    assert env.status == "needs_human_review"          # unclear items need an engineer


def test_planted_kinds_and_unit_trap():
    env = go(make_fake())
    kinds = {f.id: f.kind for f in env.findings}
    r = rows(env)
    assert kinds[r["R-009"]["finding_id"]] == "edition_mismatch"
    assert kinds[r["R-018"]["finding_id"]] == "vendor_exception"
    assert r["R-004"]["status"] == "complies" and "unit conversion" in r["R-004"]["reasoning"]   # 65,000 A vs 65 kA
    assert r["R-003"]["status"] == "deviates" and "50 kA" in r["R-003"]["reasoning"]
    f = next(f for f in env.findings if f.id == r["R-003"]["finding_id"])
    assert f.severity == "high" and len(f.sources) == 2 and all(s.verified for s in f.sources)
    assert next(f for f in env.findings if f.id == r["R-021"]["finding_id"]).severity == "low"   # non-mandatory
    assert r["R-017"]["status"] == "unclear" and r["R-020"]["status"] == "unclear"             # or-equal, cross-ref


def test_number_swapped_submittal_quote_never_becomes_compliance():
    def tamper(out):
        for a in out["attributes"]:
            if a["name"] == "Short-circuit current rating":
                a["quote"] = "| Short-circuit current rating | 65 kA |"    # model "improves" the number
    env = go(make_fake(tamper_sub=tamper))
    assert rows(env)["R-003"]["status"] != "complies"
    assert any("Short-circuit" in w and "not verified" in w for w in env.warnings)


def test_fabricated_spec_quote_is_dropped():
    def tamper(out):
        out["requirements"][2]["quote"] = "Short-circuit current rating shall be not less than 50 kA."
    env = go(make_fake(tamper_spec=tamper))
    texts = [r["requirement_text"] for r in env.result["requirements"]]
    assert len(texts) == 25 and not any("Short-circuit current rating" in t for t in texts)
    assert any("dropped" in w and "2.1.C" in w for w in env.warnings)


def test_silence_is_missing_not_compliant():
    env = go(make_fake(hide=["2.3.B"]))
    assert rows(env)["R-012"]["status"] == "missing"
    assert score(env.model_dump(), GT)["false_compliance_rate"] == 0.0


def test_bogus_evidence_id_is_ignored():
    env = go(make_fake(bogus="2.1.B"))
    assert rows(env)["R-002"]["status"] == "missing"
    assert any("not offered" in w for w in env.warnings)


def test_mandatory_only_and_error_paths():
    env = go(make_fake(), options=cp.Options(mandatory_only=True))
    assert len(env.result["requirements"]) == 25 and "R-021" not in rows(env)
    s = make_settings(DATA)
    bad = cp.run(cp.Request(spec_doc=SPEC, submittal_docs=["nope.md"]), make_context(llm=fake_llm(make_fake(), s), settings=s))
    assert bad.status == "error" and bad.result == {}


def test_judge_units_and_standards():
    assert judge_numeric("65 kA", ">=", "65,000 A", "x 65,000 A y").status == "complies"
    assert judge_numeric("65 kA", ">=", "50 kA", "50 kA").status == "deviates"
    assert judge_numeric("65 kA", ">=", "65 kA", "a different text").status == "unclear"      # value not in evidence
    assert judge_numeric("65 kA", ">=", "3 days", "3 days").status == "unclear"               # dimensions differ
    assert judge_standards(["NEMA 1"], "Enclosure | NEMA 12").status == "deviates"            # NEMA 1 must not match NEMA 12
    assert judge_standards(["UL 1558"], "Listing | UL 1558").status == "complies"
    e = judge_standards(["ANSI/IEEE C37.20.1-2015"], "IEEE C37.20.1-2002")
    assert e.status == "deviates" and e.kind == "edition_mismatch"
    assert judge_standards(["IEEE C37.20.1-2015"], "ANSI/IEEE C37.20.1-2015").status == "complies"
    assert judge_standards(["IEEE C37.20.1-2015"], "IEEE C37.20.1-2020").status == "complies"
    assert judge_standards(["IEEE C37.20.1-2015"], "IEEE C37.20.1").status == "unclear"
