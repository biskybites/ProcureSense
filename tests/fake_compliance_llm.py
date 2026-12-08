"""Scripted stand-in for a model: it reads the documents but never decides numeric/standard compliance (code does)."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compliance_scenario_a import DEFS, EXCEPTION
from procuresense.core.ingest.store import DocumentStore

DATA = ROOT / "data"
store = DocumentStore(DATA)
SPEC = "scenario_a_switchgear/spec_section.md"
SUB = "scenario_a_switchgear/submittals/submittal_brightline.md"


def loc(doc, quote):
    for b in store.get(doc).blocks:
        if quote in b.text:
            return b.id
    raise AssertionError(f"{quote!r} not in {doc}")


def spec_items():
    out = []
    for d in DEFS:
        out.append(dict(clause_ref=d["c"], requirement_text=d["spec"], quote=d["spec"], locator=loc(SPEC, d["spec"]), mandatory=d["m"],
                        req_type=d["t"], expected=dict(operator=d.get("op"), value_text=d.get("val"), standards=d.get("stds", [])),
                        cross_reference=bool(d.get("xref")), or_equal=bool(d.get("oreq")), negative=bool(d.get("neg"))))
    return dict(requirements=out)


def sub_items(hide):
    out = []
    for d in DEFS:
        if d["sub"] and d["c"] not in hide:
            name, val = d["sub"]
            q = f"| {name} | {val} |"
            kind = "standard" if d["t"] == "standard" else "deliverable" if d["t"] == "deliverable" else "attribute"
            out.append(dict(name=name, value_text=val, quote=q, locator=loc(SUB, q), kind=kind))
    out.append(dict(name="Exception", value_text=EXCEPTION, quote=EXCEPTION, locator=loc(SUB, EXCEPTION), kind="exception"))
    return dict(attributes=out)


def match(user, hide, bogus):
    by_spec = {d["spec"]: d for d in DEFS}
    items, cur, cands, excs, in_exc = [], None, {}, [], False
    for line in user.splitlines():
        m = re.match(r"Requirement (R-\d+) \((\w+)\): (.*)", line)
        if m:
            cur = m.group(1); cands[cur] = (by_spec[m.group(3)], [])
            continue
        c = re.match(r"\s+\[(\w+)\] (.*)", line)
        if line.startswith("Vendor exceptions"):
            in_exc = True
        elif c and in_exc:
            excs.append(c.group(1))
        elif c and cur:
            cands[cur][1].append((c.group(1), c.group(2)))
    for rid, (d, cl) in cands.items():
        ev, val = [], d.get("sv")
        if d["sub"] and d["c"] not in hide:
            name = d["sub"][0]
            ev = [cid for cid, t in cl if t.startswith(name + " |") or t.startswith(f"| {name} |")][:1]
        if bogus and d["c"] == bogus:
            ev = ["A999"]
        items.append(dict(req_id=rid, evidence=ev, submittal_value_text=val if ev else None,
                          verdict=d.get("verdict", "none") if ev else "none", reasoning=f"Submittal addresses {d['c']}.",
                          exception_cid=(excs[0] if (d.get("exc") and excs) else None)))
    return dict(items=items)


def make_fake(hide=(), tamper_spec=None, tamper_sub=None, bogus=None):
    def fn(purpose, user):
        if purpose == "extract_spec":
            out = spec_items()
            if tamper_spec: tamper_spec(out)
            return out
        if purpose.startswith("extract_submittal"):
            out = sub_items(set(hide))
            if tamper_sub: tamper_sub(out)
            return out
        return match(user, set(hide), bogus)
    return fn
