from typing import Literal, Optional
from pydantic import BaseModel


class Options(BaseModel):
    mandatory_only: bool = False
    or_equal_policy: str = "flag"        # "or equal" items always go to a person


class Request(BaseModel):
    spec_doc: str
    submittal_docs: list[str]
    vendor_id: Optional[str] = None
    options: Options = Options()


# ---------- what the LLM returns (internal) ----------
class Cited(BaseModel):
    quote: str = ""          # copied EXACTLY, max 300 chars
    locator: str = ""        # the [tag] shown before the text
    doc_id: str = ""         # filled by code; leave empty


class Expected(BaseModel):
    operator: Optional[Literal[">=", "<=", "=="]] = None
    value_text: Optional[str] = None           # e.g. "65 kA", copied as written
    standards: list[str] = []                  # e.g. ["UL 1558", "ANSI/IEEE C37.20.1-2015"]


class SpecReq(Cited):
    clause_ref: str = ""
    requirement_text: str
    mandatory: bool
    req_type: Literal["numeric", "standard", "enumerated", "feature", "deliverable", "text"]
    expected: Expected = Expected()
    cross_reference: bool = False
    or_equal: bool = False
    negative: bool = False


class SpecExtraction(BaseModel):
    requirements: list[SpecReq] = []


class Attr(Cited):
    name: str
    value_text: str
    kind: Literal["attribute", "standard", "certificate", "test_report", "deliverable", "exception"] = "attribute"
    clarification_only: bool = False           # exceptions only: true if the text says it is a clarification only


class SubExtraction(BaseModel):
    attributes: list[Attr] = []


class MatchItem(BaseModel):
    req_id: str
    evidence: list[str] = []                   # candidate ids (cids) that answer the requirement
    submittal_value_text: Optional[str] = None  # numeric reqs: value copied exactly from the evidence
    verdict: Literal["complies", "deviates", "unclear", "none"] = "none"   # used for non numeric/standard reqs
    reasoning: str = ""
    exception_cid: Optional[str] = None        # a vendor exception that touches this requirement


class MatchResult(BaseModel):
    items: list[MatchItem] = []
