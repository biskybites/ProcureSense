from helpers import make_settings, fake_llm
import json
from pathlib import Path
import pytest
from procuresense.core.context import make_context
from procuresense.core.llm import LLM
from procuresense.core.models import Envelope, Source
from procuresense.core.citations import verify_source
from procuresense.core.ingest.store import DocumentStore
from procuresense.core import units
from procuresense.tools import bid_leveling as bl
from fake_bid_llm import make_fake, DATA
from evals.eval_bid_leveling import score

B = "scenario_a_switchgear/bids/bid_{}.md"


def request(**kw):
    bids = [dict(vendor_id=f"V-{n.upper()}", doc_ids=[B.format(n)]) for n in ("apex", "brightline", "cobalt")]
    return bl.Request(package_id="PKG-SWGR-001", rfq_doc="scenario_a_switchgear/rfq_scope.md", bids=bids, **kw)


def ctx(fake):
    s = make_settings(DATA)
    return make_context(llm=fake_llm(fake, s), settings=s)


def test_scenario_a_end_to_end():
    env = bl.run(request(), ctx(make_fake()))
    Envelope.model_validate(env.model_dump())
    assert env.status in ("ok", "needs_human_review")
    prices = {r["vendor_id"]: r["leveled_price"] for r in env.result["price_table"]}
    assert prices == {"V-APEX": 1344000, "V-BRIGHTLINE": 1292000, "V-COBALT": 1533000}
    # cheapest as quoted is Apex, cheapest after leveling is Brightline (the demo story)
    base = {r["vendor_id"]: r["base_price"] for r in env.result["price_table"]}
    assert min(base, key=base.get) == "V-APEX"
    assert env.handoff["recommended_vendor_id"] == "V-BRIGHTLINE"
    assert env.handoff["decision"] == "recommend_with_conditions"
    ex = {(f.sources[0].doc_id.split("_")[-1], f.statement) for f in env.findings if f.kind == "hidden_exclusion"}
    assert len(ex) == 4
    assert all(s.verified for f in env.findings for s in f.sources)
    gt = score(env.model_dump(), DATA / "scenario_a_switchgear" / "ground_truth.json")
    assert gt["exclusion_recall"] == 1.0 and gt["max_price_error_pct"] < 1 and gt["recommended_ok"]


def test_guard_catches_escalation_missed_by_first_pass():
    env = bl.run(request(), ctx(make_fake()))
    assert any(f.kind == "price_qualification" and "escalation" in f.statement.lower() for f in env.findings)
    assert any("keyword guard" in w and "V-APEX" in w for w in env.warnings)


def test_non_conformity_cobalt_bus_rating():
    env = bl.run(request(), ctx(make_fake()))
    nc = [f for f in env.findings if f.kind == "non_conforming_item"]
    assert len(nc) == 1 and "3200 A" in nc[0].statement and nc[0].severity == "high"


def test_silence_is_not_inclusion():
    env = bl.run(request(), ctx(make_fake(silent_om=True)))
    row = next(r for r in env.result["scope_matrix"] if r["scope_item_id"] == "S-OM-MANUALS")
    assert row["cells"]["V-COBALT"]["status"] == "not_mentioned"
    assert any(f.kind == "scope_gap" and "Cobalt" not in f.statement and "V-COBALT" in f.statement for f in env.findings)


def test_fake_vendor_trap():
    r = request()
    r.bids.append(bl.schema.BidInput(vendor_id="V-GHOST", doc_ids=["scenario_a_switchgear/bids/bid_ghost.md"]))
    env = bl.run(r, ctx(make_fake()))
    assert any("V-GHOST" in w for w in env.warnings)
    assert "V-GHOST" not in json.dumps(env.handoff)


def test_unverifiable_exclusion_is_flagged_not_trusted():
    def tamper(out):   # model "misquotes" Apex's freight line with a changed fact
        for s in out["statements"]:
            if s["scope_item_id"] == "S-FREIGHT":
                s["quote"] = "Pricing is FOB factory. Freight and offloading included in price."
    env = bl.run(request(), ctx(make_fake(tamper=tamper)))
    f = next(f for f in env.findings if f.kind == "hidden_exclusion" and "V-APEX" in f.statement and "Freight" in f.statement)
    assert f.needs_human_review and f.review_reason.startswith("quote not verified") and f.confidence <= 0.4


def test_errors_never_raise():
    r = bl.Request(package_id="X", rfq_doc="nope.md", bids=request().bids)
    env = bl.run(r, ctx(make_fake()))
    assert env.status == "error" and env.result == {}


def test_number_swap_quote_fails():
    store = DocumentStore(DATA)
    good = Source(doc_id=B.format("cobalt"), locator="x", quote="Lineup 2 | main bus | 3200 A | 65 kA")
    bad = Source(doc_id=B.format("cobalt"), locator="x", quote="Lineup 2 | main bus | 4000 A | 65 kA")
    spaced = Source(doc_id=B.format("cobalt"), locator="x", quote="lineup 2  |  MAIN BUS |  3200 A |  65 kA")
    assert verify_source(good, store).verified and verify_source(spaced, store).verified
    assert not verify_source(bad, store).verified


def test_units_basics():
    q = units.parse_quantity
    assert units.compare(">=", q("65,000 A"), q("65 kA")) is True
    assert units.compare(">=", q("50 kA"), q("65 kA")) is False
    assert units.compare(">=", q("3200 A"), q("4000 A")) is False
    assert units.compare(">=", q("6 months"), q("26 weeks")) is True
    assert units.compare(">=", q("3 days"), q("4 A")) is None
    assert q("UL 1558") is None and q("NEMA 1") is None


def test_bid_prompt_contains_rfq_ratings():
    seen, base = [], make_fake()
    def spy(purpose, user):
        if purpose.startswith("extract_bid"):
            seen.append(user)
        return base(purpose, user)
    bl.run(request(), ctx(spy))
    assert seen and all("4000 A main bus" in u for u in seen)
