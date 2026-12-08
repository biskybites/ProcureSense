"""Candidate retrieval (keyword + fuzzy + synonyms) and batch matching (guide 7.2 steps 4 and 6)."""
import re
from dataclasses import dataclass
from rapidfuzz import fuzz
from . import prompts
from .schema import MatchResult

STOP = set("shall be the a an of to and or with for in on is are not less more than provide provided rated rating each all any "
            "type must should may by as at from per section this that its it".split())


@dataclass
class Cand:
    cid: str
    doc_id: str
    locator: str
    quote: str
    text: str                       # what the model sees
    kind: str = "attribute"
    clarification_only: bool = False


def _clean(t: str) -> str:
    return " ".join(w for w in re.findall(r"[a-z0-9\-\.]+", t.lower()) if w not in STOP)


def expand(text: str, groups: list[list[str]]) -> str:
    low = text.lower()
    extra = [t for g in groups if any(x.lower() in low for x in g) for t in g]
    return _clean(text + " " + " ".join(extra))


def shortlist(req_text: str, cands: list[Cand], groups, k=8, floor=50):
    q = expand(req_text, groups)
    scored = sorted(((fuzz.token_set_ratio(q, _clean(c.text)), c) for c in cands), key=lambda x: -x[0])
    return [(s, c) for s, c in scored[:k] if s >= floor]


def render_batch(items: list[tuple], exceptions: list[Cand]) -> str:
    """items: [(req_id, req_type, text, expected_str, [Cand])]"""
    out = []
    for rid, rtype, text, exp, cands in items:
        out.append(f"Requirement {rid} ({rtype}): {text}")
        if exp:
            out.append(f"  Expected: {exp}")
        out.append("  Candidates:" if cands else "  Candidates: (none)")
        out += [f"  [{c.cid}] {c.text}" for c in cands]
    if exceptions:
        out.append("Vendor exceptions:")
        out += [f"  [{c.cid}] {c.text}" for c in exceptions]
    return "\n".join(out)


def match_batch(ctx, items, exceptions, purpose) -> MatchResult:
    return ctx.llm.complete_json(max_tokens=8000, system=prompts.SYSTEM, user=prompts.MATCH_TASK.format(body=render_batch(items, exceptions)),
                                 schema=MatchResult, tool="compliance", purpose=purpose)
