"""Confidence from signals we can check, not from the model's self-report.
The weights are a starting point: tune them on the eval results."""
from __future__ import annotations

from .models import Finding

SEVERITY_WEIGHT = {"info": 1, "low": 1, "medium": 2, "high": 3, "critical": 4}
DIRECTNESS = {"stated": 1.0, "converted": 0.7, "inferred": 0.5, "weak": 0.3}
W_VERIFIED, W_AGREE, W_DIRECT, W_QUALITY = 0.40, 0.25, 0.25, 0.10
UNVERIFIED_CAP = 0.4


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def finding_confidence(quote_verified: bool, passes_agree: bool | None,
                       directness: float, doc_quality: float = 1.0) -> float:
    """passes_agree: True both extraction passes agree, False they disagree, None only one pass."""
    agree = 1.0 if passes_agree is True else 0.0 if passes_agree is False else 0.5
    c = (W_VERIFIED * (1.0 if quote_verified else 0.0) + W_AGREE * agree
         + W_DIRECT * _clamp(directness) + W_QUALITY * _clamp(doc_quality))
    if not quote_verified:
        c = min(c, UNVERIFIED_CAP)
    return round(_clamp(c), 4)


def tool_confidence(findings: list[Finding], coverage: float = 1.0) -> float:
    """Severity-weighted mean of finding confidences times coverage (share of expected
    items that were actually evidenced). No findings gives 0.0: tools should always
    emit at least one finding (even an 'info' one) when they produced a result."""
    if not findings:
        return 0.0
    total = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    mean = sum(SEVERITY_WEIGHT[f.severity] * f.confidence for f in findings) / total
    return round(_clamp(mean * _clamp(coverage)), 4)