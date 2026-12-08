"""Reference-table loading, similarity and recency (guide 7.3 steps 2-3). Plain code; no LLM."""
import csv, re
from dataclasses import dataclass
from datetime import date

_UNIT = {"kva": 1e3, "mva": 1e6, "kw": 1e3, "mw": 1e6, "a": 1.0, "ka": 1e3}
_BAND = re.compile(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*([a-z]+)", re.I)
_QTY = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kva|mva|kw|mw|ka|a)\b", re.I)


@dataclass
class Ref:
    ref_id: str; equipment_type: str; subtype: str; voltage_class: str; rating_band: str; region: str; configuration: str
    low: float | None; typical: float | None; high: float | None; open_ended: bool; as_of: str
    title: str; publisher: str; url: str; retrieved_on: str; snippet: str; notes: str; row: int

    @property
    def lo(self): return self.low if self.low is not None else self.typical
    @property
    def hi(self): return self.high if self.high is not None else (self.typical if self.typical is not None else self.low)


def _f(s):
    s = (s or "").strip()
    return float(s) if s else None


def load(path) -> list[Ref]:
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for i, r in enumerate(csv.DictReader(fh), start=2):          # row 1 = header, same numbering as the DocumentStore
            out.append(Ref(r["ref_id"], r["equipment_type"], r["subtype"], r["voltage_class"], r["rating_band"], r["region"], r["configuration"],
                           _f(r["low_weeks"]), _f(r["typical_weeks"]), _f(r["high_weeks"]), r["open_ended"].strip().lower() == "true",
                           r["as_of_date"], r["source_title"], r["source_publisher"], r["source_url"], r["retrieved_on"], r["snippet"], r["notes"], i))
    return out


def age_months(as_of: str, order: date) -> float:
    """as_of may be YYYY, YYYY-MM or YYYY-MM-DD. A missing month is taken as July, a missing day as the 15th (documented, symmetric)."""
    p = [int(x) for x in as_of.split("-")] + [7, 15][len(as_of.split("-")) - 1:] if len(as_of.split("-")) < 3 else [int(x) for x in as_of.split("-")]
    d = date(p[0], p[1] if len(p) > 1 else 7, p[2] if len(p) > 2 else 15)
    return (order - d).days / 30.44


def _feat(a: str, b: str) -> float:
    a, b = (a or "").strip().lower(), (b or "").strip().lower()
    if not a or not b: return 0.5                               # unknown on either side: neutral
    return 1.0 if a == b else 0.0


def _band(band: str, rating: str) -> float:
    m, q = _BAND.search(band or ""), _QTY.search(rating or "")
    if not m or not q: return 0.5
    f = _UNIT.get(m.group(3).lower())
    if f is None: return 0.5
    lo, hi, v = float(m.group(1)) * f, float(m.group(2)) * f, float(q.group(1).replace(",", "")) * _UNIT[q.group(2).lower()]
    return 1.0 if lo <= v <= hi else 0.0


def similarity(ref: Ref, attrs: dict) -> float:
    feats = [_feat(ref.voltage_class, attrs.get("voltage_class")), _band(ref.rating_band, str(attrs.get("rating", ""))),
             _feat(ref.region, attrs.get("region")), _feat(ref.configuration, attrs.get("configuration"))]
    return round(0.4 + 0.6 * sum(feats) / len(feats), 3)


def recency(ref: Ref, order: date) -> float:
    return 0.5 if age_months(ref.as_of, order) > 24 else 1.0
