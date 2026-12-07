"""RunContext: everything one tool call needs, bundled so tools stay easy to test.

Tools never build their own settings, document store or LLM client. They receive a
RunContext, so tests can pass a fake LLM and a temporary data folder.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Settings, load_settings
from .ingest.store import DocumentStore
from .llm import LLM
from .runlog import RunLog


@dataclass
class RunContext:
    settings: Settings
    store: DocumentStore
    llm: LLM
    runlog: RunLog


def make_context(settings: Settings | None = None, *, llm: LLM | None = None,
                 store: DocumentStore | None = None, runlog: RunLog | None = None,
                 log_path: Path | str | None = None) -> RunContext:
    """Build a context. Pass llm= (for example LLM.fake([...])) or store= in tests.

    The LLM client and the context always share one run log, so token and cost
    totals in the envelope's Meta are correct.
    """
    settings = settings or load_settings()
    if llm is not None:
        runlog = llm.runlog                      # keep one log: the LLM already writes to it
    else:
        runlog = runlog or RunLog(log_path)
        llm = LLM(settings, runlog)              # lazy: no API key needed until the first call
    store = store or DocumentStore(settings.data_dir)
    return RunContext(settings=settings, store=store, llm=llm, runlog=runlog)