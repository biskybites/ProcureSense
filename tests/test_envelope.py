import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from procuresense.core.models import Envelope, Finding, Meta, Source

ROOT = Path(__file__).resolve().parents[1]


def make_meta(**overrides) -> dict:
    base = dict(
        model="test-model",
        llm_calls=1,
        input_tokens=100,
        output_tokens=20,
        latency_s=1.5,
        cost_usd_est=0.0,
    )
    base.update(overrides)
    return base


def make_envelope(**overrides) -> dict:
    base = dict(
        tool="bid_leveling",
        run_id="9f2c1e0a7b4d4c0f9a1e5d3b8c6a2f10",
        status="ok",
        confidence=0.82,
        summary="Three bids compared.",
        result={"scope_matrix": []},
        findings=[
            dict(
                id="BL-F003",
                kind="hidden_exclusion",
                statement="Apex excludes freight to site (FOB factory).",
                severity="high",
                confidence=0.93,
                sources=[
                    dict(
                        doc_id="scenario_a_switchgear/bids/bid_apex.pdf",
                        locator="p2:b7",
                        quote="Pricing is FOB factory. Freight and offloading by others.",
                        verified=True,
                    )
                ],
            )
        ],
        handoff={"package_id": "PKG-SWGR-001"},
        meta=make_meta(),
    )
    base.update(overrides)
    return base


# ---------- valid cases ----------

def test_valid_envelope_validates():
    env = Envelope(**make_envelope())
    assert env.tool == "bid_leveling"
    assert env.findings[0].sources[0].verified is True


def test_defaults():
    env = Envelope(**make_envelope())
    assert env.warnings == []
    f = env.findings[0]
    assert f.needs_human_review is False
    assert f.review_reason is None
    assert env.meta.schema_version == "1.0"


def test_source_verified_defaults_false():
    s = Source(doc_id="a.pdf", locator="p1", quote="text")
    assert s.verified is False
    assert s.url is None and s.retrieved_on is None


def test_finding_severity_defaults_to_info():
    f = Finding(id="BL-F001", kind="scope_gap", statement="x", confidence=0.5)
    assert f.severity == "info"
    assert f.sources == []


def test_json_round_trip():
    env = Envelope(**make_envelope())
    again = Envelope.model_validate_json(env.model_dump_json())
    assert again == env


def test_mutable_defaults_not_shared():
    a = Envelope(**make_envelope())
    b = Envelope(**make_envelope())
    a.warnings.append("only on a")
    assert b.warnings == []


def test_error_envelope_with_empty_result():
    env = Envelope(**make_envelope(status="error", result={}, findings=[], confidence=0.0,
                                   warnings=["document not found"]))
    assert env.status == "error"


# ---------- invalid cases ----------

@pytest.mark.parametrize("bad", [-0.1, 1.5])
def test_envelope_confidence_out_of_range(bad):
    with pytest.raises(ValidationError):
        Envelope(**make_envelope(confidence=bad))


@pytest.mark.parametrize("bad", [-0.1, 1.5])
def test_finding_confidence_out_of_range(bad):
    with pytest.raises(ValidationError):
        Finding(id="X", kind="k", statement="s", confidence=bad)


def test_unknown_tool_rejected():
    with pytest.raises(ValidationError):
        Envelope(**make_envelope(tool="product_discovery"))


def test_unknown_status_rejected():
    with pytest.raises(ValidationError):
        Envelope(**make_envelope(status="maybe"))


def test_unknown_severity_rejected():
    with pytest.raises(ValidationError):
        Finding(id="X", kind="k", statement="s", confidence=0.5, severity="urgent")


def test_missing_required_field_rejected():
    data = make_envelope()
    del data["handoff"]
    with pytest.raises(ValidationError):
        Envelope(**data)


def test_meta_requires_all_fields():
    data = make_meta()
    del data["latency_s"]
    with pytest.raises(ValidationError):
        Meta(**data)


# ---------- contract freeze ----------

def test_field_names_are_frozen():
    """If this fails you changed a contract. Tell everyone, then update this test."""
    assert set(Envelope.model_fields) == {
        "tool", "run_id", "status", "confidence", "summary",
        "result", "findings", "warnings", "handoff", "meta",
    }
    assert set(Finding.model_fields) == {
        "id", "kind", "statement", "severity", "confidence",
        "sources", "needs_human_review", "review_reason",
    }
    assert set(Source.model_fields) == {
        "doc_id", "locator", "quote", "verified", "url", "retrieved_on",
    }
    assert set(Meta.model_fields) == {
        "model", "llm_calls", "input_tokens", "output_tokens",
        "latency_s", "cost_usd_est", "schema_version",
    }


def test_committed_schema_matches_models():
    path = ROOT / "schemas" / "envelope.schema.json"
    assert path.exists(), "run: python scripts/export_schemas.py"
    committed = json.loads(path.read_text(encoding="utf-8"))
    assert committed == Envelope.model_json_schema(), (
        "schemas/envelope.schema.json is out of date. "
        "Run: python scripts/export_schemas.py and commit it."
    )