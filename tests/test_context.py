from dataclasses import replace

from procuresense.core.config import load_settings
from procuresense.core.context import make_context
from procuresense.core.ingest.store import DocumentStore
from procuresense.core.llm import LLM
from procuresense.core.runlog import RunLog


def test_default_context_shares_one_runlog(tmp_path):
    s = replace(load_settings(), data_dir=tmp_path)
    ctx = make_context(s, log_path=tmp_path / "log.jsonl")
    assert ctx.llm.runlog is ctx.runlog
    assert ctx.store.data_dir == tmp_path.resolve()


def test_context_creation_needs_no_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = replace(load_settings(), data_dir=tmp_path, llm_api_key="", anthropic_api_key="")
    make_context(s)                                  # must not raise


def test_fake_llm_runlog_is_adopted():
    log = RunLog()
    llm = LLM.fake([], runlog=log)
    ctx = make_context(load_settings(), llm=llm)
    assert ctx.runlog is log and ctx.llm is llm


def test_custom_store_is_used(tmp_path):
    store = DocumentStore(tmp_path)
    assert make_context(load_settings(), store=store).store is store