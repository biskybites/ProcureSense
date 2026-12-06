from procuresense.core.models import Finding
from procuresense.core.review import apply_review


def f(fid, sev="low", conf=0.9, review=False, reason=None):
    return Finding(id=fid, kind="k", statement="s", severity=sev, confidence=conf,
                   needs_human_review=review, review_reason=reason)


def test_all_good_is_ok():
    status, out, queue = apply_review([f("A"), f("B", "high", 0.95)], 0.9, threshold=0.6)
    assert status == "ok" and queue == [] and not any(x.needs_human_review for x in out)


def test_low_confidence_finding_is_flagged_but_status_ok_if_not_high():
    status, out, queue = apply_review([f("A", "low", 0.5)], 0.8, threshold=0.6)
    assert out[0].needs_human_review and "below" in out[0].review_reason
    assert [q.finding_id for q in queue] == ["A"]
    assert status == "ok"


def test_high_severity_flagged_makes_status_review():
    status, _, queue = apply_review([f("A", "high", 0.5)], 0.9, threshold=0.6)
    assert status == "needs_human_review" and len(queue) == 1


def test_low_tool_confidence_makes_status_review():
    status, _, _ = apply_review([f("A")], 0.4, threshold=0.6)
    assert status == "needs_human_review"


def test_extra_flags_force_review_and_join_queue():
    flags = [{"reason": "top two prices within 3 percent", "what_to_check": "Compare the two bids."}]
    status, _, queue = apply_review([f("A")], 0.9, extra_flags=flags, threshold=0.6)
    assert status == "needs_human_review"
    assert queue[0].reason.startswith("top two") and queue[0].what_to_check == "Compare the two bids."


def test_existing_flag_is_kept_and_extended():
    status, out, _ = apply_review([f("A", "critical", 0.3, True, "quote not verified")], 0.9, threshold=0.6)
    assert "quote not verified" in out[0].review_reason and "below" in out[0].review_reason
    assert status == "needs_human_review"


def test_input_findings_are_not_mutated():
    original = f("A", "low", 0.1)
    apply_review([original], 0.9, threshold=0.6)
    assert original.needs_human_review is False