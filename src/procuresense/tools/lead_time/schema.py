from typing import Optional
from pydantic import BaseModel


class Equipment(BaseModel):
    type: str
    attributes: dict = {}


class Options(BaseModel):
    quantiles: list[float] = [0.1, 0.5, 0.9]
    n_samples: int = 10000
    seed: int = 42
    reference_file: str = "reference/lead_time_reference.csv"      # relative to DATA_DIR


class Request(BaseModel):
    equipment: Equipment
    order_date: str                                  # ISO date
    vendor_quoted_weeks: Optional[float] = None
    context_notes: Optional[str] = None              # accepted but NOT used in this version (reported in warnings)
    options: Options = Options()
