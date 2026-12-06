from procuresense.core.config import load_settings


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("PROCURESENSE_MODEL", "my-model")
    monkeypatch.setenv("REVIEW_THRESHOLD", "0.7")
    monkeypatch.setenv("LLM_USE_CACHE", "false")
    monkeypatch.setenv("PRICE_IN_PER_MTOK", "3.5")
    s = load_settings()
    assert s.model == "my-model"
    assert s.review_threshold == 0.7
    assert s.use_cache is False
    assert s.price_in_per_mtok == 3.5


def test_bad_number_raises(monkeypatch):
    monkeypatch.setenv("REVIEW_THRESHOLD", "abc")
    try:
        load_settings()
        assert False, "expected ValueError"
    except ValueError as e:
        assert "REVIEW_THRESHOLD" in str(e)