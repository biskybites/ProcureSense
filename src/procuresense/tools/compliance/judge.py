"""Compliance comparison logic: code decides, the LLM only finds evidence (guide 7.2 step 5)."""
import re
from dataclasses import dataclass
from ...core.text_norm import normalize
from ...core import units

OPW = {">=": "not less than", "<=": "not more than", "==": "exactly"}
ORG = {"ansi", "ieee", "std", "edition", "and"}
YEAR = re.compile(r"(?<![\d.])((?:19|20)\d{2})(?!\d)")


@dataclass
class J:
    status: str                  # complies / deviates / unclear
    reasoning: str
    kind: str = "deviation"      # finding kind if not complies
    directness: float = 1.0
    converted: bool = False
    sub_value: str | None = None


def judge_numeric(exp_text, op, value_text, evidence_text) -> J:
    if not value_text or normalize(value_text) not in normalize(evidence_text):
        return J("unclear", "The value reported for this requirement could not be found in the cited submittal text.", "unclear_item", 0.3)
    exp, act = units.parse_quantity(exp_text or ""), units.parse_quantity(value_text)
    if exp is None or act is None or op not in OPW:
        return J("unclear", f"Could not read '{value_text}' against '{exp_text}' as comparable quantities.", "unclear_item", 0.3, sub_value=value_text)
    res = units.compare(op, act, exp)
    if res is None:
        return J("unclear", f"Units are not comparable: submittal '{act.original}' versus spec '{exp.original}'.", "unclear_item", 0.3, sub_value=value_text)
    conv = act.unit.lower() != exp.unit.lower()
    d = 0.7 if conv else 1.0
    note = " (compared after unit conversion)" if conv else ""
    if res:
        return J("complies", f"Submittal states {act.original}; spec requires {OPW[op]} {exp.original}{note}.", directness=d, converted=conv, sub_value=value_text)
    return J("deviates", f"Submittal states {act.original}; spec requires {OPW[op]} {exp.original}{note}.", "deviation", d, conv, value_text)


def _std_parse(s: str):
    s = s.lower()
    m = YEAR.search(s)
    year = int(m.group(1)) if m else None
    if m:
        s = s[:m.start()] + " " + s[m.end():]
    toks = [t for t in re.split(r"[\s/,;]+", s) if t and t not in ORG]
    return "".join(re.sub(r"[^a-z0-9]", "", t) for t in toks), year


def _evidence_norm(text: str) -> str:
    toks = [t for t in re.split(r"[\s/,;]+", text.lower()) if t and t not in ORG]
    return "".join(re.sub(r"[^a-z0-9]", "", t) for t in toks)


def judge_standards(stds: list[str], evidence_text: str) -> J:
    ev = _evidence_norm(evidence_text)
    worst, notes, kind = "complies", [], "deviation"
    for std in stds:
        key, ryear = _std_parse(std)
        m = re.search(re.escape(key) + r"((?:19|20)\d{2})?(?!\d)", ev) if key else None
        if not m:
            worst = "deviates" if worst != "unclear" else worst
            notes.append(f"submittal does not list {std}")
            continue
        syear = int(m.group(1)) if m.group(1) else None
        if ryear and syear and syear < ryear:
            worst, kind = "deviates", "edition_mismatch"
            notes.append(f"submittal lists the {syear} edition; spec requires {ryear}")
        elif ryear and not syear:
            worst = "unclear" if worst == "complies" else worst
            notes.append(f"edition of {std} is not stated in the submittal")
        else:
            notes.append(f"{std} listed")
    if worst == "unclear":
        return J("unclear", "; ".join(notes) + ".", "unclear_item", 0.5)
    return J(worst, "; ".join(notes).capitalize() + ".", kind if worst == "deviates" else "deviation", 1.0)


def severity(mandatory: bool, req_type: str, status: str, kind: str) -> str:
    if status == "unclear":
        return "medium"
    if not mandatory:
        return "low"
    if status in ("deviates", "missing"):
        return "medium" if (req_type == "deliverable") else "high"
    return "info"
