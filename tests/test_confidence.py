import pytest

from procuresense.core.confidence import DIRECTNESS, finding_confidence, tool_confidence
from procuresense.core.models import Finding


def f(sev, conf):
    return Finding(id="X", kind="k", statement="s", severity=sev, confidence=conf)


def test_perfect_finding():
    assert finding_confidence(True, True, DIRECTNESS["stated"], 1.0) == 1.0


def test_one_pass_only_scores_lower():
    assert finding_confidence(True, None, 1.0, 1.0) == pytest.approx(0.875)


def test_disagreeing_passes_score_lower_still():
    assert finding_confidence(True, False, 1.0, 1.0) == pytest.approx(0.75)


def test_unverified_quote_is_capped():
    assert finding_confidence(False, True, 1.0, 1.0) == 0.4


def test_directness_matters():
    hi = finding_confidence(True, True, DIRECTNESS["stated"])
    lo = finding_confidence(True, True, DIRECTNESS["weak"])
    assert hi > lo


def test_inputs_are_clamped():
    assert 0.0 <= finding_confidence(True, True, 5.0, 5.0) <= 1.0


def test_tool_confidence_is_severity_weighted():
    # weights: low 1, critical 4 -> (1*0.9 + 4*0.5) / 5 = 0.58
    assert tool_confidence([f("low", 0.9), f("critical", 0.5)]) == pytest.approx(0.58)


def test_coverage_scales_result():
    assert tool_confidence([f("high", 0.8)], coverage=0.5) == pytest.approx(0.4)


def test_no_findings_gives_zero():
    assert tool_confidence([]) == 0.0