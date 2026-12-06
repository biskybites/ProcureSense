import pytest

from procuresense.core.citations import source_from_block, verify_findings, verify_source
from procuresense.core.ingest.document import Block, Document
from procuresense.core.ingest.store import DocumentStore
from procuresense.core.models import Finding, Source
from procuresense.core.text_norm import normalize, numbers_in

SPEC = ("2.1 C. Short-circuit current rating: not less than 65 kA at 480 V.",
        "7. Pricing is FOB factory.\nFreight and off-\nloading by others.",
        "Warranty: 24 months from start-up \u2013 parts and labor.")


@pytest.fixture
def store():
    s = DocumentStore(".")
    s.put(Document(doc_id="spec.pdf", kind="pdf", pages=2, blocks=[
        Block(id="p1:b1", page=1, kind="text", text=SPEC[0]),
        Block(id="p1:b2", page=1, kind="text", text=SPEC[1]),
        Block(id="p2:b1", page=2, kind="text", text=SPEC[2]),
    ]))
    return s


def src(quote, loc="p1:b1", doc="spec.pdf"):
    return Source(doc_id=doc, locator=loc, quote=quote)


def test_exact_quote_passes(store):
    assert verify_source(src("not less than 65 kA at 480 V"), store).verified is True


def test_whitespace_and_case_differences_pass(store):
    assert verify_source(src("NOT   LESS than\n65 kA   at 480 V"), store).verified is True


def test_hyphenation_across_line_break_passes(store):
    assert verify_source(src("Freight and offloading by others.", "p1:b2"), store).verified is True


def test_curly_quotes_and_dashes_pass(store):
    assert verify_source(src("24 months from start-up - parts and labor", "p2:b1"), store).verified is True


def test_number_swap_fails(store):
    # one digit changed: a plain fuzzy match would accept this, the number check must not
    q = "Short-circuit current rating: not less than 50 kA at 480 V."
    assert verify_source(src(q), store).verified is False


def test_number_swap_fails_even_with_loose_threshold(store):
    q = "Short-circuit current rating: not less than 50 kA at 480 V."
    assert verify_source(src(q), store, min_score=50).verified is False


def test_minor_typo_without_number_change_passes_fuzzy(store):
    assert verify_source(src("Short-circuit current ratting: not less than 65 kA at 480 V."), store).verified is True


def test_wrong_locator_falls_back_to_whole_document(store):
    assert verify_source(src("Warranty: 24 months", loc="p1:b1"), store).verified is True


def test_quote_not_in_document_fails(store):
    assert verify_source(src("Commissioning is included in the price."), store).verified is False


def test_unknown_document_fails(store):
    assert verify_source(src("65 kA", doc="missing.pdf"), store).verified is False


def test_empty_and_overlong_quotes_fail(store):
    assert verify_source(src(""), store).verified is False
    assert verify_source(src("65 kA " * 80), store).verified is False


def finding(fid, sev, sources, kind="deviation", conf=0.9):
    return Finding(id=fid, kind=kind, statement="s", severity=sev, confidence=conf, sources=sources)


def test_verified_finding_is_kept_with_verified_sources(store):
    kept, warns = verify_findings([finding("CP-F1", "high", [src("not less than 65 kA")])], store)
    assert len(kept) == 1 and kept[0].sources[0].verified is True and warns == []


def test_low_severity_unverified_is_dropped(store):
    kept, warns = verify_findings([finding("CP-F2", "medium", [src("totally invented text")])], store)
    assert kept == [] and "CP-F2" in warns[0]


def test_high_severity_unverified_is_kept_but_flagged(store):
    kept, warns = verify_findings([finding("CP-F3", "high", [src("totally invented text")], conf=0.95)], store)
    f = kept[0]
    assert f.needs_human_review and f.review_reason == "quote not verified"
    assert f.confidence == 0.4 and f.sources[0].verified is False
    assert "CP-F3" in warns[0]


def test_all_sources_must_verify(store):
    two = [src("not less than 65 kA"), src("invented second quote")]
    kept, _ = verify_findings([finding("CP-F4", "critical", two)], store)
    assert kept[0].needs_human_review is True


def test_finding_without_sources(store):
    kept, _ = verify_findings([finding("BL-F1", "low", [], kind="scope_gap")], store)
    assert len(kept) == 1                                            # absence findings are allowed
    kept, _ = verify_findings([finding("BL-F2", "low", [], kind="hidden_exclusion")], store)
    assert kept == []                                                # a claim needs evidence
    kept, _ = verify_findings([finding("BL-F3", "low", [], kind="custom_gap")], store, no_source_ok={"custom_gap"})
    assert len(kept) == 1


def test_source_from_block(store):
    doc = store.get("spec.pdf")
    s = source_from_block(doc, doc.blocks[0])
    assert s.verified and s.locator == "p1:b1" and s.quote == SPEC[0]
    assert len(source_from_block(doc, Block(id="x", kind="text", text="a" * 500)).quote) == 300


def test_normalize_and_numbers():
    assert normalize("  Foo\u2019s  \u201cBar\u201d \u2013 baz\n") == "foo's \"bar\" - baz"
    assert numbers_in("65,000 A and 4.5 kV, 2027-08-02") == ["65000", "4.5", "2027", "08", "02"]