from dataclasses import replace

import pytest
from pydantic import BaseModel

from procuresense.core.config import load_settings
from procuresense.core.errors import LLMError
from procuresense.core.llm import LLM, FakeBackend
from procuresense.core.runlog import RunLog


class Out(BaseModel):
    answer: int


def call(llm, tool="bid_leveling"):
    return llm.complete_json(system="s", user="u", schema=Out, tool=tool, purpose="t")


def test_valid_json():
    assert call(LLM.fake([{"answer": 3}])).answer == 3


def test_code_fences_are_stripped():
    assert call(LLM.fake(['```json\n{"answer": 4}\n```'])).answer == 4


def test_retry_then_success_sums_tokens():
    log = RunLog()
    llm = LLM.fake(["not json", {"answer": 5}], runlog=log)
    assert call(llm).answer == 5
    t = log.totals("bid_leveling")
    assert t["llm_calls"] == 1
    assert (t["input_tokens"], t["output_tokens"]) == (20, 10)


def test_wrong_schema_is_retried():
    assert call(LLM.fake([{"answer": "abc"}, {"answer": 6}])).answer == 6


def test_fails_after_retries():
    llm = LLM.fake(["bad", "bad", "bad", "bad"])
    with pytest.raises(LLMError):
        call(llm)


def test_cache_hit_skips_backend(tmp_path):
    s = replace(load_settings(), use_cache=True, cache_dir=tmp_path / "c", model="m")
    first = LLM(s, RunLog(), FakeBackend([{"answer": 7}]))
    assert call(first).answer == 7
    second_backend = FakeBackend([])           # would raise if it were called
    second = LLM(s, RunLog(), second_backend)
    assert call(second).answer == 7
    assert second_backend.calls == 0


def test_cost_estimate():
    s = replace(load_settings(), price_in_per_mtok=3.0, price_out_per_mtok=15.0)
    log = RunLog()
    llm = LLM.fake([{"answer": 1}], runlog=log, settings=s)
    call(llm)
    assert log.totals()["cost_usd_est"] == pytest.approx((10 * 3.0 + 5 * 15.0) / 1e6)