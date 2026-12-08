from typing import Literal, Optional
from pydantic import BaseModel, Field

Status = Literal["included", "excluded", "partial", "by_others", "not_mentioned"]


# ---------- request (public contract) ----------
class BidInput(BaseModel):
    vendor_id: str
    doc_ids: list[str] = Field(min_length=1)


class Options(BaseModel):
    weights: dict[str, float] = {"price": 0.5, "scope": 0.3, "schedule": 0.2}
    tie_gap_pct: float = 3.0
    required_date: Optional[str] = None     # YYYY-MM-DD
    order_date: Optional[str] = None        # YYYY-MM-DD (needed to apply the required_date penalty)
    fx_rates: Optional[dict[str, float]] = None   # reserved: mixed currencies -> human review for now


class Request(BaseModel):
    package_id: str
    rfq_doc: str
    bids: list[BidInput]
    options: Options = Options()


# ---------- what the LLM returns (internal) ----------
class Cited(BaseModel):
    quote: str = ""          # copied EXACTLY from the document, max 300 chars
    locator: str = ""        # the [tag] shown before that text
    doc_id: str = ""         # filled by code; leave empty


class Fact(Cited):
    value_text: Optional[str] = None     # e.g. "28 weeks", "30 days", "24 months", copied as written


class PriceLine(Cited):
    scope_item_id: Optional[str] = None
    description: str = ""
    amount: float
    currency: str = "USD"


class ScopeStatement(Cited):
    scope_item_id: str
    status: Status
    note: str = ""


class Qualification(Cited):
    kind: Literal["escalation", "validity", "allowance", "tbd", "subject_to", "other"]
    summary: str


class NonConformity(Cited):
    description: str
    bid_value_text: str      # e.g. "3200 A"
    rfq_value_text: str      # e.g. "4000 A"


class BidExtraction(BaseModel):
    base_price: Optional[PriceLine] = None
    priced_items: list[PriceLine] = []
    statements: list[ScopeStatement] = []
    qualifications: list[Qualification] = []
    non_conformities: list[NonConformity] = []
    terms: dict[str, Optional[Fact]] = {}


class RfqItem(Cited):
    scope_item_id: str
    label: str


class RfqExtraction(BaseModel):
    required_items: list[RfqItem] = []
    validity: Optional[Fact] = None


class FlaggedBlock(Cited):
    classification: Literal["exclusion", "qualification", "harmless"]
    scope_item_id: Optional[str] = None
    summary: str = ""


class GuardResult(BaseModel):
    items: list[FlaggedBlock] = []
