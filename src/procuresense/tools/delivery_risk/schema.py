from typing import Optional
from pydantic import BaseModel


class Options(BaseModel):
    top_n: int = 10
    rules_file: str = "reference/risk_rules.yaml"      # relative to DATA_DIR


class Request(BaseModel):
    schedule_doc: str
    po_doc: str
    as_of_date: str                                    # ISO date; never the system clock (reproducible)
    notes_doc: Optional[str] = None
    upstream: Optional[dict] = None                    # {"lead_time": <handoff 3>, "compliance": <handoff 2>}
    options: Options = Options()
