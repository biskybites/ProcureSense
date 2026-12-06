"""When to hand the decision to a person."""
from __future__ import annotations

from typing import Iterable

from pydantic import BaseModel

from .config import load_settings
from .models import Finding

HIGH = {"high", "critical"}


class ReviewItem(BaseModel):
    finding_id: str | None
    reason: str
    what_to_check: str


def apply_review(findings: list[Finding], tool_confidence: float,
                 extra_flags: Iterable[dict] | None = None,
                 threshold: float | None = None
                 ) -> tuple[str, list[Finding], list[ReviewItem]]:
    """Returns (status, findings, review_queue).

    extra_flags: dicts {"reason": str, "what_to_check": str, "finding_id": optional}
    for tool-specific triggers (close prices, conflicting sources, missing input...).
    Any extra flag forces status 'needs_human_review'.

    status is 'needs_human_review' if tool confidence is below the threshold, any
    high or critical finding is flagged, or any extra flag exists; otherwise 'ok'.
    """
    threshold = load_settings().review_threshold if threshold is None else threshold
    out: list[Finding] = []
    queue: list[ReviewItem] = []
    high_flagged = False

    for f in findings:
        reasons: list[str] = []
        if f.needs_human_review and f.review_reason:
            reasons.append(f.review_reason)
        elif f.needs_human_review:
            reasons.append("flagged by the tool")
        if f.confidence < threshold:
            reasons.append(f"confidence {f.confidence:.2f} is below {threshold:.2f}")
        if reasons:
            f = f.model_copy(update={"needs_human_review": True, "review_reason": "; ".join(reasons)})
            queue.append(ReviewItem(finding_id=f.id, reason=f.review_reason,
                                    what_to_check="Check the cited source text and confirm or correct this finding."))
            if f.severity in HIGH:
                high_flagged = True
        out.append(f)

    extras = list(extra_flags or [])
    for x in extras:
        queue.append(ReviewItem(finding_id=x.get("finding_id"), reason=x["reason"],
                                what_to_check=x.get("what_to_check", "Review manually.")))

    needs = tool_confidence < threshold or high_flagged or bool(extras)
    return ("needs_human_review" if needs else "ok"), out, queue