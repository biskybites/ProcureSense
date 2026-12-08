"""Mitigations come ONLY from the fixed menu in risk_rules.yaml; no costs or durations are invented (guide 7.4 step 8)."""
_BY_RULE = {
    "R1": ["request_expedite", "resequence_install"],
    "R2": ["confirm_slot_in_writing"],
    "R3": ["escalate_to_vendor_executive", "confirm_slot_in_writing"],
    "R4": ["expedite_submittal_review"],
    "R5": ["expedite_submittal_review", "early_release_long_lead_parts"],
    "R6": ["confirm_slot_in_writing"],
    "R7": ["confirm_slot_in_writing"],
    "R8": ["early_release_long_lead_parts"],
    "R9": ["escalate_to_vendor_executive", "source_alternate"],
}
_WHY = {
    "confirm_slot_in_writing": "Ask the vendor to confirm the factory slot and ship date in writing.",
    "request_expedite": "Ask the vendor what it would take to pull delivery in before the need-on-site date.",
    "escalate_to_vendor_executive": "Escalate above the account contact; the vendor has missed or moved commitments.",
    "expedite_submittal_review": "Prioritise the submittal review so manufacture release is not waiting on approval.",
    "early_release_long_lead_parts": "Discuss early release of long-lead parts while open items are resolved.",
    "split_shipment": "Consider splitting the shipment so the critical portion arrives first.",
    "resequence_install": "Check whether installation can be resequenced around the late delivery.",
    "source_alternate": "Consider an alternate source (a future Product Discovery hand-off).",
    "temporary_solution": "Consider a temporary solution while the permanent item is late.",
}


def pick(rule_ids, menu, max_items=3):
    out, seen = [], set()
    for rid in rule_ids:
        for act in _BY_RULE.get(rid, []):
            if act in menu and act not in seen:
                seen.add(act)
                out.append(dict(action=act, rationale=_WHY[act], type="suggestion",
                                addresses=[r for r in rule_ids if act in _BY_RULE.get(r, [])]))
    return out[:max_items]
