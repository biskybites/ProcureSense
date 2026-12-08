"""LLM extraction + the keyword recall guard (guide 7.1 steps 1-4)."""
import re
from ...core.text_norm import normalize
from ...core.context import RunContext
from . import prompts
from .schema import (RfqExtraction, BidExtraction, GuardResult, FlaggedBlock, Cited)

TRIGGER = re.compile(
    r"(exclud\w*|not included|by others|by owner|\bn\.?i\.?c\.?\b|allowance|\btbd\b|subject to|\bfob\b|ex-?works|"
    r"escalat\w*|valid for|unless otherwise|available on request|not part of)", re.I)


def taxonomy_text(tax: list[dict]) -> str:
    return "\n".join(f"{t['id']}: {t['label']} (synonyms: {', '.join(t.get('synonyms', []))})" for t in tax)


def extract_rfq(ctx: RunContext, rfq_doc: str, tax: list[dict]) -> RfqExtraction:
    doc = ctx.store.get(rfq_doc)
    merged = RfqExtraction()
    seen = set()
    for chunk in ctx.store.render_for_llm(doc):
        r = ctx.llm.complete_json(max_tokens=8000, system=prompts.SYSTEM, user=prompts.RFQ_TASK.format(taxonomy=taxonomy_text(tax), text=chunk),
                                  schema=RfqExtraction, tool="bid_leveling", purpose="extract_rfq")
        for it in r.required_items:
            it.doc_id = rfq_doc; it.locator = it.locator.strip().strip('[]')
            if it.scope_item_id not in seen:
                seen.add(it.scope_item_id); merged.required_items.append(it)
        if r.validity and not merged.validity:
            r.validity.doc_id = rfq_doc; merged.validity = r.validity
    return merged


def all_cited(ext: BidExtraction) -> list[Cited]:
    items: list[Cited] = list(ext.priced_items) + list(ext.statements) + list(ext.qualifications) + list(ext.non_conformities)
    if ext.base_price: items.append(ext.base_price)
    items += [f for f in ext.terms.values() if f]
    return items


def extract_bid(ctx: RunContext, vendor_id: str, doc_ids: list[str], tax: list[dict], required_txt: str,
                warnings: list[str]):
    merged = BidExtraction()
    for doc_id in doc_ids:
        doc = ctx.store.get(doc_id)
        warnings.extend(doc.warnings)
        for chunk in ctx.store.render_for_llm(doc):
            e = ctx.llm.complete_json(max_tokens=8000, 
                system=prompts.SYSTEM, schema=BidExtraction, tool="bid_leveling", purpose=f"extract_bid:{vendor_id}",
                user=prompts.BID_TASK.format(vendor_id=vendor_id, doc_id=doc_id, required=required_txt,
                                             taxonomy=taxonomy_text(tax), text=chunk))
            for it in all_cited(e):
                it.doc_id = doc_id; it.locator = it.locator.strip().strip('[]')
            if e.base_price:
                if merged.base_price and merged.base_price.amount != e.base_price.amount:
                    warnings.append(f"{vendor_id}: two different base prices found ({merged.base_price.amount} vs {e.base_price.amount}); first kept")
                merged.base_price = merged.base_price or e.base_price
            merged.priced_items += e.priced_items
            merged.statements += e.statements
            merged.qualifications += e.qualifications
            merged.non_conformities += e.non_conformities
            for k, v in e.terms.items():
                if v and not merged.terms.get(k):
                    merged.terms[k] = v
    return merged


def keyword_guard(ctx: RunContext, vendor_id: str, doc_ids: list[str], ext: BidExtraction, tax: list[dict]):
    """Every trigger-word block that pass 1 did not capture is classified by the LLM."""
    cited = all_cited(ext)
    flagged: list[FlaggedBlock] = []
    for doc_id in doc_ids:
        doc = ctx.store.get(doc_id)
        todo = []
        for b in doc.blocks:
            # the core groups consecutive lines into one block, so test every line on its own
            for line in (ln.strip() for ln in b.text.splitlines()):
                if not line or not TRIGGER.search(line):
                    continue
                nl = normalize(line)
                covered = any(c.doc_id == doc_id and c.quote and (normalize(c.quote) in nl or nl in normalize(c.quote))
                              for c in cited)
                if not covered:
                    todo.append((b.id, line))
        if not todo:
            continue
        text = "\n".join(f"[{loc}] {line}" for loc, line in todo[:30])
        r = ctx.llm.complete_json(max_tokens=8000, system=prompts.SYSTEM, schema=GuardResult, tool="bid_leveling",
                                  purpose=f"guard:{vendor_id}", user=prompts.GUARD_TASK.format(taxonomy=taxonomy_text(tax), text=text))
        for it in r.items:
            it.doc_id = doc_id; it.locator = it.locator.strip().strip('[]')
            if it.classification != "harmless":
                flagged.append(it)
    return flagged
