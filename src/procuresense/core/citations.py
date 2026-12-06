"""Quote verification: the heart of 'no evidence, no finding'.

A Source is verified only if its quote really appears in the cited document.
Exact (normalised) substring match always passes. A fuzzy match is accepted only
if every number in the quote also appears in the matched text, so '50 kA' can
never pass for '65 kA'.
"""
from __future__ import annotations

import re
from typing import Iterable

from rapidfuzz import fuzz

from .config import load_settings
from .errors import ProcureSenseError
from .ingest.document import Block, Document
from .ingest.store import DocumentStore
from .models import Finding, Source
from .text_norm import normalize, numbers_in

MAX_QUOTE_CHARS = 300
LOW_SEVERITIES = {"info", "low", "medium"}
# findings about absence ("not mentioned", "missing") have nothing to quote
DEFAULT_NO_SOURCE_KINDS = {"scope_gap", "missing_item", "insufficient_evidence"}


def _fuzzy_ok(q: str, text: str, min_score: int) -> bool:
    if not q or not text:
        return False
    if q in text:
        return True
    if fuzz.partial_ratio(q, text) < min_score:
        return False
    al = fuzz.partial_ratio_alignment(q, text)
    window = text[max(0, al.dest_start - 4): al.dest_end + 4]
    have = numbers_in(window)
    for n in numbers_in(q):                      # every number in the quote must be in the window
        if n in have:
            have.remove(n)
        else:
            return False
    return True


def _candidates(src: Source, doc: Document, store: DocumentStore) -> Iterable[str]:
    """Texts to search, from most specific to least: the cited block, its page, the whole document."""
    b = doc.block(src.locator)
    if b is not None:
        yield normalize(b.text)
    m = re.match(r"p(\d+)", src.locator)
    if m:
        yield " ".join(normalize(x.text) for x in doc.blocks_on_page(int(m.group(1))))
    yield store.normalized_text(doc.doc_id)


def verify_source(src: Source, store: DocumentStore, min_score: int | None = None) -> Source:
    min_score = load_settings().quote_match_min if min_score is None else min_score
    q = normalize(src.quote)
    if not q or len(src.quote) > MAX_QUOTE_CHARS:
        return src.model_copy(update={"verified": False})
    try:
        doc = store.get(src.doc_id)
    except ProcureSenseError:
        return src.model_copy(update={"verified": False})
    ok = any(_fuzzy_ok(q, text, min_score) for text in _candidates(src, doc, store))
    return src.model_copy(update={"verified": ok})


def verify_findings(findings: list[Finding], store: DocumentStore, min_score: int | None = None,
                    no_source_ok: Iterable[str] = DEFAULT_NO_SOURCE_KINDS
                    ) -> tuple[list[Finding], list[str]]:
    """Returns (kept findings, warnings). A finding is verified only if it has
    sources and ALL of them verify.

    - low / medium / info and unverified: dropped, with a warning.
    - high / critical and unverified: kept, forced to human review, confidence capped at 0.4.
    - a finding with no sources is accepted only if its kind is in no_source_ok.
    """
    no_source_ok = set(no_source_ok)
    kept: list[Finding] = []
    warnings: list[str] = []
    for f in findings:
        if not f.sources:
            if f.kind in no_source_ok:
                kept.append(f)
                continue
            checked = []
            all_ok = False
        else:
            checked = [verify_source(s, store, min_score) for s in f.sources]
            all_ok = all(s.verified for s in checked)
        if all_ok:
            kept.append(f.model_copy(update={"sources": checked}))
        elif f.severity in LOW_SEVERITIES:
            warnings.append(f"dropped finding {f.id} ({f.kind}): quote not verified")
        else:
            kept.append(f.model_copy(update={
                "sources": checked or f.sources,
                "needs_human_review": True,
                "review_reason": "quote not verified",
                "confidence": min(f.confidence, 0.4),
            }))
            warnings.append(f"finding {f.id} ({f.kind}) kept for human review: quote not verified")
    return kept, warnings


def source_from_block(doc: Document, block: Block, quote: str | None = None) -> Source:
    """Build a Source straight from a parsed block (verified by construction)."""
    q = (quote if quote is not None else block.text)[:MAX_QUOTE_CHARS]
    return Source(doc_id=doc.doc_id, locator=block.id, quote=q, verified=True)