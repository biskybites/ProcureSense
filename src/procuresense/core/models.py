
from typing import Literal, Any
from pydantic import BaseModel, Field


class Source(BaseModel):
    doc_id: str                    # path relative to DATA_DIR, or "reference/lead_time_reference.csv"
    locator: str                   # "p3", "p3:b12", "p3:t1r5", "row 14", "line 40-42"
    quote: str                     # VERBATIM text from the document, max 300 characters
    verified: bool = False         # only core/citations.py may set this to True
    url: str | None = None         # for public reference sources
    retrieved_on: str | None = None  # date the public source was read


class Finding(BaseModel):
    id: str                            # "BL-F012"
    kind: str                          # tool-specific, e.g. "hidden_exclusion", "deviation"
    statement: str                     # one plain sentence a procurement manager can read
    severity: Literal["info", "low", "medium", "high", "critical"] = "info"
    confidence: float = Field(ge=0, le=1)
    sources: list[Source] = []
    needs_human_review: bool = False
    review_reason: str | None = None


class Meta(BaseModel):
    model: str
    llm_calls: int
    input_tokens: int
    output_tokens: int
    latency_s: float
    cost_usd_est: float
    schema_version: str = "1.0"


class Envelope(BaseModel):
    tool: Literal["bid_leveling", "compliance", "lead_time", "delivery_risk"]
    run_id: str
    status: Literal["ok", "needs_human_review", "error"]
    confidence: float = Field(ge=0, le=1)  # whole-run confidence, see 5.8
    summary: str                           # 2-4 sentences, plain English
    result: dict[str, Any]                 # tool-specific payload (Section 7)
    findings: list[Finding]                # every claim with evidence
    warnings: list[str] = []               # missing inputs, skipped documents, assumptions
    handoff: dict[str, Any]                # compact machine-readable summary for downstream tools
    meta: Meta
