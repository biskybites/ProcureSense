from ...core.citations import verify_source
from ...core.context import RunContext
from ...core.models import Source
from . import prompts
from .schema import SpecExtraction, SubExtraction


def extract_spec(ctx: RunContext, spec_doc: str, warnings: list[str]):
    doc = ctx.store.get(spec_doc)
    warnings.extend(doc.warnings)
    kept, dropped = [], 0
    for chunk in ctx.store.render_for_llm(doc):
        r = ctx.llm.complete_json(max_tokens=8000, system=prompts.SYSTEM, user=prompts.SPEC_TASK.format(text=chunk),
                                  schema=SpecExtraction, tool="compliance", purpose="extract_spec")
        for q in r.requirements:
            q.doc_id = spec_doc; q.locator = q.locator.strip().strip('[]')
            s = verify_source(Source(doc_id=spec_doc, locator=q.locator, quote=q.quote[:300]), ctx.store, ctx.settings.quote_match_min)
            if not s.verified:
                dropped += 1
                warnings.append(f"spec requirement '{q.clause_ref}' dropped: quote not verified (no evidence, no finding)")
                continue
            kept.append((q, s))
    return kept, dropped


def extract_submittal(ctx: RunContext, doc_ids: list[str], warnings: list[str]):
    attrs = []
    for doc_id in doc_ids:
        doc = ctx.store.get(doc_id)
        warnings.extend(doc.warnings)
        for chunk in ctx.store.render_for_llm(doc):
            r = ctx.llm.complete_json(max_tokens=8000, system=prompts.SYSTEM, user=prompts.SUB_TASK.format(text=chunk),
                                      schema=SubExtraction, tool="compliance", purpose=f"extract_submittal:{doc_id}")
            for a in r.attributes:
                a.doc_id = doc_id; a.locator = a.locator.strip().strip('[]')
                s = verify_source(Source(doc_id=doc_id, locator=a.locator, quote=a.quote[:300]), ctx.store, ctx.settings.quote_match_min)
                if not s.verified:
                    warnings.append(f"submittal item '{a.name}' dropped: quote not verified")
                    continue
                attrs.append(a)
    return attrs
