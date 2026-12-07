import json
import time

import pytest
from pydantic import BaseModel

from procuresense.core.config import load_settings
from procuresense.core.context import make_context
from procuresense.core.envelope import FindingIds, build_envelope, error_envelope, safe_run, save_envelope
from procuresense.core.errors import DocumentNotFound, InsufficientEvidence, LLMError
from procuresense.core.ingest.document import Block, Document
from procuresense.core.ingest.store import DocumentStore
from procuresense.core.llm import LLM
from procuresense.core.models import Envelope, Finding, Source


class Out(BaseModel):
    ok: bool


@pytest.fixture
def ctx():
    store = DocumentStore(".")
    store.put(Document(doc_id="bid.pdf", kind="pdf", pages=1, blocks=[
        Block(id="p1:b1", page=1, kind="text", text="Pricing is FOB factory. Freight by others.")]))
    llm = LLM.fake([{"ok": True}])
    llm.complete_json(system="s", user="u", schema=Out, tool="bid_leveling", purpose="t")
    return make_context(load_settings(), llm=llm, store=store)


def finding(fid, sev="high", conf=0.9, quote="Freight by others"):
    return Finding(id=fid, kind="hidden_exclusion", statement="Freight excluded", severity=sev,
                   confidence=conf, sources=[Source(doc_id="bid.pdf", locator="p1:b1", quote=quote)])


def build(ctx, findings, **kw):
    return build_envelope(tool="bid_leveling", ctx=ctx, started=time.perf_counter(), result={"x": 1},
                          findings=findings, summary="done", handoff={"h": 1}, **kw)


def test_happy_path_validates_and_verifies(ctx):
    env = build(ctx, [finding("BL-F001")])
    assert isinstance(env, Envelope) and env.status == "ok"
    assert env.findings[0].sources[0].verified is True
    assert env.run_id == ctx.runlog.run_id
    assert env.meta.llm_calls == 1 and env.meta.input_tokens == 10 and env.meta.output_tokens == 5
    assert env.result["review_queue"] == [] and env.result["x"] == 1
    Envelope.model_validate_json(env.model_dump_json())          # round-trips


def test_unverified_high_finding_forces_review(ctx):
    env = build(ctx, [finding("BL-F001", quote="Commissioning is included")])
    assert env.status == "needs_human_review"
    assert env.findings[0].needs_human_review
    assert env.result["review_queue"][0]["finding_id"] == "BL-F001"
    assert any("BL-F001" in w for w in env.warnings)


def test_unverified_low_finding_is_dropped_with_warning(ctx):
    env = build(ctx, [finding("BL-F001"), finding("BL-F002", sev="low", quote="invented")])
    assert [f.id for f in env.findings] == ["BL-F001"]
    assert any("BL-F002" in w for w in env.warnings)


def test_no_findings_needs_review(ctx):
    assert build(ctx, []).status == "needs_human_review"


def test_extra_flags_force_review(ctx):
    env = build(ctx, [finding("BL-F001")], extra_flags=[{"reason": "prices within 3 percent"}])
    assert env.status == "needs_human_review" and env.result["review_queue"][0]["reason"].startswith("prices")


def test_coverage_lowers_confidence(ctx):
    assert build(ctx, [finding("BL-F001")], coverage=0.5).confidence < build(ctx, [finding("BL-F001")]).confidence


def test_extra_warnings_are_kept(ctx):
    assert "scanned bid" in build(ctx, [finding("BL-F001")], warnings=["scanned bid"]).warnings


def test_error_envelope_is_valid(ctx):
    env = error_envelope("compliance", ctx, time.perf_counter(), "boom")
    assert env.status == "error" and env.result == {} and env.confidence == 0.0 and env.warnings == ["boom"]


def test_safe_run_maps_failures(ctx):
    def raiser(exc):
        def f():
            raise exc
        return f
    assert safe_run("bid_leveling", ctx, raiser(DocumentNotFound("x.pdf"))).status == "error"
    assert safe_run("bid_leveling", ctx, raiser(LLMError("bad"))).status == "error"
    assert safe_run("bid_leveling", ctx, raiser(InsufficientEvidence("no rows"))).status == "needs_human_review"
    boom = safe_run("bid_leveling", ctx, raiser(ZeroDivisionError("oops")))
    assert boom.status == "error" and "unexpected error" in boom.summary


def test_safe_run_passes_through_success(ctx):
    env = build(ctx, [finding("BL-F001")])
    assert safe_run("bid_leveling", ctx, lambda: env) is env


def test_finding_ids():
    ids = FindingIds("compliance")
    assert [ids.next(), ids.next()] == ["CP-F001", "CP-F002"]
    assert FindingIds("delivery_risk").next() == "DR-F001"


def test_save_envelope(ctx, tmp_path):
    path = save_envelope(build(ctx, [finding("BL-F001")]), tmp_path / "run1")
    assert path.name == "bid_leveling.json"
    assert json.loads(path.read_text(encoding="utf-8"))["tool"] == "bid_leveling"