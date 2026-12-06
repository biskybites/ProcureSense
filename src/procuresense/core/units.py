"""Deterministic parsing and comparison of engineering quantities.

The LLM never does unit maths; this module does. compare() returns None when two
quantities cannot be compared (different dimensions), and the caller must then
flag the item for human review.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

# unit symbol -> (dimension, factor to the base unit of that dimension)
_UNITS: dict[str, tuple[str, float]] = {}
_BASE = {"current": "A", "voltage": "V", "apparent_power": "VA", "real_power": "W",
         "length": "m", "time": "s", "frequency": "Hz", "percent": "%",
         "mass": "kg", "sound": "dB"}


def _add(dim: str, factor: float, *names: str) -> None:
    for n in names:
        _UNITS[n] = (dim, factor)


_add("current", 1, "A", "amp", "amps", "ampere", "amperes")
_add("current", 1e3, "kA", "KA")
_add("current", 1e-3, "mA")
_add("voltage", 1, "V", "volt", "volts")
_add("voltage", 1e3, "kV", "KV")
_add("voltage", 1e-3, "mV")
_add("apparent_power", 1, "VA")
_add("apparent_power", 1e3, "kVA", "KVA")
_add("apparent_power", 1e6, "MVA")
_add("real_power", 1, "W", "watt", "watts")
_add("real_power", 1e3, "kW", "KW")
_add("real_power", 1e6, "MW")
_add("length", 1, "m", "meter", "meters", "metre", "metres")
_add("length", 1e-3, "mm")
_add("length", 1e-2, "cm")
_add("length", 0.0254, "in", "inch", "inches")
_add("length", 0.3048, "ft", "foot", "feet")
_add("time", 1, "s", "sec", "second", "seconds")
_add("time", 60, "min", "minute", "minutes")
_add("time", 3600, "h", "hr", "hrs", "hour", "hours")
_add("time", 86400, "d", "day", "days")
_add("time", 604800, "wk", "wks", "week", "weeks")
_add("time", 604800 * 52 / 12, "mo", "month", "months")   # 52/12 weeks per month
_add("time", 604800 * 52, "yr", "yrs", "year", "years")
_add("frequency", 1, "Hz", "hz")
_add("frequency", 1e3, "kHz")
_add("percent", 1, "%", "percent")
_add("mass", 1, "kg")
_add("mass", 1e-3, "g")
_add("mass", 0.45359237, "lb", "lbs")
_add("sound", 1, "dB", "dBA", "dba")

_LOWER = {k.lower(): v for k, v in _UNITS.items() if len(k) > 2}

_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_QTY_RE = re.compile(rf"(?P<num>{_NUM})\s*(?P<unit>[A-Za-z%]+)(?![A-Za-z])")
_RANGE_RE = re.compile(
    rf"(?P<a>{_NUM})\s*(?:-|\u2013|to)\s*(?P<b>{_NUM})\s*(?P<unit>[A-Za-z%]+)(?![A-Za-z])")
_THREE_PHASE = re.compile(r"(?P<a>\d+(?:\.\d+)?)\s*Y?\s*/\s*(?P<b>\d+(?:\.\d+)?)\s*V\b")


@dataclass(frozen=True)
class Quantity:
    value: float
    unit: str
    dim: str
    original: str


def _lookup(unit: str) -> tuple[str, float] | None:
    return _UNITS.get(unit) or _LOWER.get(unit.lower())


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _make(num: str, unit: str, original: str) -> Quantity | None:
    hit = _lookup(unit)
    if hit is None:
        return None
    return Quantity(_num(num), unit, hit[0], original)


def parse_all(text: str) -> list[Quantity]:
    """Every recognised quantity in the text. '480Y/277V' gives 480 V and 277 V."""
    m = _THREE_PHASE.search(text)
    if m:
        return [Quantity(float(m["a"]), "V", "voltage", text.strip()),
                Quantity(float(m["b"]), "V", "voltage", text.strip())]
    out: list[Quantity] = []
    for m in _QTY_RE.finditer(text):
        q = _make(m["num"], m["unit"], m.group(0))
        if q:
            out.append(q)
    return out


def parse_quantity(text: str) -> Quantity | None:
    found = parse_all(text)
    return found[0] if found else None


def parse_range(text: str) -> tuple[Quantity, Quantity] | None:
    """'24-28 weeks' -> (24 weeks, 28 weeks)."""
    m = _RANGE_RE.search(text)
    if not m:
        return None
    a, b = _make(m["a"], m["unit"], m.group(0)), _make(m["b"], m["unit"], m.group(0))
    return (a, b) if a and b else None


def to_base(q: Quantity) -> Quantity:
    _, factor = _lookup(q.unit)
    return Quantity(q.value * factor, _BASE[q.dim], q.dim, q.original)


def to_weeks(q: Quantity) -> float | None:
    return to_base(q).value / 604800 if q.dim == "time" else None


def compare(op: str, actual: Quantity, required: Quantity, tol: float = 0.0) -> bool | None:
    """Is `actual <op> required`? tol is a relative tolerance (0.01 = 1 percent).
    Returns None if the dimensions differ."""
    if actual.dim != required.dim:
        return None
    a, r = to_base(actual).value, to_base(required).value
    slack = tol * abs(r) + 1e-9 * max(1.0, abs(r))
    if op in (">=", "=>"):
        return a + slack >= r
    if op in ("<=", "=<"):
        return a - slack <= r
    if op == ">":
        return a - slack > r
    if op == "<":
        return a + slack < r
    if op in ("=", "=="):
        return math.isclose(a, r, rel_tol=tol, abs_tol=slack)
    raise ValueError(f"unknown operator: {op!r}")