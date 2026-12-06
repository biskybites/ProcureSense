import json

from procuresense.core.runlog import RunLog


def test_totals_and_meta(tmp_path):
    log = RunLog(tmp_path / "run_log.jsonl")
    log.llm_call(tool="bid_leveling", purpose="a", model="m", input_tokens=100,
                 output_tokens=10, latency_s=1.0, cost_usd=0.01, cached=False)
    log.llm_call(tool="bid_leveling", purpose="b", model="m", input_tokens=50,
                 output_tokens=5, latency_s=0.5, cost_usd=0.005, cached=False)
    log.llm_call(tool="compliance", purpose="c", model="m", input_tokens=7,
                 output_tokens=1, latency_s=0.1, cost_usd=0.0, cached=False)
    m = log.meta("bid_leveling", "m")
    assert (m.llm_calls, m.input_tokens, m.output_tokens) == (2, 150, 15)
    assert m.cost_usd_est == 0.015
    assert log.totals()["llm_calls"] == 3


def test_writes_valid_jsonl(tmp_path):
    p = tmp_path / "sub" / "run_log.jsonl"
    log = RunLog(p)
    log.event("lead_time", "decision", detail="x")
    lines = p.read_text(encoding="utf-8").strip().splitlines()
    rec = json.loads(lines[0])
    assert rec["event"] == "decision" and rec["tool"] == "lead_time"
    assert rec["run_id"] == log.run_id