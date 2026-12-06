"""One real model call. Run: python scripts/smoke_llm.py"""
from pydantic import BaseModel

from procuresense.core.llm import LLM
from procuresense.core.runlog import RunLog


class Answer(BaseModel):
    capital: str


log = RunLog()
llm = LLM(runlog=log)
out = llm.complete_json(system="You answer geography questions.",
                        user="What is the capital of France?",
                        schema=Answer, tool="bid_leveling", purpose="smoke test")
print(out)
print(log.totals())