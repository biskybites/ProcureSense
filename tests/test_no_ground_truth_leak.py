from pathlib import Path


def test_src_never_mentions_ground_truth():
    """Guide 8.6: only evals/ may read answer keys ('no built-in answers')."""
    bad = [str(p) for p in (Path(__file__).resolve().parents[1] / "src").rglob("*.py") if "ground_truth" in p.read_text()]
    assert not bad, bad
