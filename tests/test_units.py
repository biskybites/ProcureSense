import pytest

from procuresense.core.units import compare, parse_all, parse_quantity, parse_range, to_base, to_weeks


@pytest.mark.parametrize("text,value,unit,dim", [
    ("65 kA", 65, "kA", "current"),
    ("65,000 A", 65000, "A", "current"),
    ("4000A", 4000, "A", "current"),
    ("4000 amps", 4000, "amps", "current"),
    ("480 V", 480, "V", "voltage"),
    ("13.8 kV", 13.8, "kV", "voltage"),
    ("2500 kVA", 2500, "kVA", "apparent_power"),
    ("2.5 MVA", 2.5, "MVA", "apparent_power"),
    ("2500 KVA", 2500, "KVA", "apparent_power"),
    ("48 in", 48, "in", "length"),
    ("1219 mm", 1219, "mm", "length"),
    ("26 weeks", 26, "weeks", "time"),
    ("26 Weeks", 26, "Weeks", "time"),
    ("6 months", 6, "months", "time"),
    ("90 days", 90, "days", "time"),
    ("60 Hz", 60, "Hz", "frequency"),
    ("2 %", 2, "%", "percent"),
    ("68 dBA", 68, "dBA", "sound"),
])
def test_parse_quantity(text, value, unit, dim):
    q = parse_quantity(text)
    assert q is not None
    assert (q.value, q.unit, q.dim) == (value, unit, dim)


@pytest.mark.parametrize("text", ["NEMA 1", "UL 1558", "ANSI C37.20.1", "no numbers here", "", "Type 3R"])
def test_not_quantities(text):
    assert parse_quantity(text) is None


def test_three_phase_voltage_pair():
    qs = parse_all("480Y/277V")
    assert [(q.value, q.unit) for q in qs] == [(480, "V"), (277, "V")]
    assert [q.value for q in parse_all("System: 480Y/277 V, 3-phase")] == [480, 277]


def test_parse_all_finds_several():
    qs = parse_all("4000 A main bus, 65 kA rating, 60 Hz")
    assert [q.unit for q in qs] == ["A", "kA", "Hz"]


def test_range():
    a, b = parse_range("24-28 weeks")
    assert (a.value, b.value, a.unit) == (24, 28, "weeks")
    a, b = parse_range("24 to 28 weeks")
    assert (a.value, b.value) == (24, 28)
    assert parse_range("26 weeks") is None


def test_to_base_values():
    assert to_base(parse_quantity("65 kA")).value == 65000
    assert to_base(parse_quantity("2.5 MVA")).value == 2_500_000
    assert to_base(parse_quantity("48 in")).value == pytest.approx(1.2192)
    assert to_base(parse_quantity("1 ft")).value == pytest.approx(0.3048)


def test_to_weeks():
    assert to_weeks(parse_quantity("26 weeks")) == pytest.approx(26)
    assert to_weeks(parse_quantity("91 days")) == pytest.approx(13)
    assert to_weeks(parse_quantity("6 months")) == pytest.approx(26)      # 52/12 weeks per month
    assert to_weeks(parse_quantity("1 year")) == pytest.approx(52)
    assert to_weeks(parse_quantity("65 kA")) is None


@pytest.mark.parametrize("op,a,r,expected", [
    (">=", "65 kA", "65 kA", True),
    (">=", "65,000 A", "65 kA", True),          # the unit trap: compliant after conversion
    (">=", "50 kA", "65 kA", False),            # the deviation
    (">=", "4000 A", "3200 A", True),
    ("<=", "1219 mm", "48 in", True),
    ("<=", "1300 mm", "48 in", False),
    ("=", "480 V", "0.48 kV", True),
    ("=", "480 V", "277 V", False),
    (">", "30 weeks", "26 weeks", True),
    ("<", "26 weeks", "26 weeks", False),
    (">=", "2.5 MVA", "2500 kVA", True),
    ("<=", "6 months", "30 weeks", True),
])
def test_compare(op, a, r, expected):
    assert compare(op, parse_quantity(a), parse_quantity(r)) is expected


def test_compare_different_dimensions_returns_none():
    assert compare(">=", parse_quantity("65 kA"), parse_quantity("65 kV")) is None
    assert compare(">=", parse_quantity("2500 kVA"), parse_quantity("2500 kW")) is None


def test_compare_tolerance():
    assert compare("=", parse_quantity("64.9 kA"), parse_quantity("65 kA")) is False
    assert compare("=", parse_quantity("64.9 kA"), parse_quantity("65 kA"), tol=0.01) is True


def test_unknown_operator():
    with pytest.raises(ValueError):
        compare("~", parse_quantity("1 A"), parse_quantity("1 A"))