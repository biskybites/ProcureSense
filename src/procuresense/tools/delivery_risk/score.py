"""All Tool 4 maths in plain code (guide 7.4 step 6)."""


def criticality(float_days):
    if float_days is None or float_days <= 0: return 1.0       # unknown float is treated as critical (conservative)
    if float_days <= 14: return 0.7
    if float_days <= 30: return 0.4
    return 0.2


def delay_component(d50, d90):
    return 60 * min(d50, 60) / 60 + 40 * min(d90, 90) / 90


def risk_score(float_days, d50, d90, sign_weights):
    """risk = criticality * delay + sign points. TUNING NOTE (our choice): sign points are scaled by
    (0.3 + 0.7*criticality) so a warning sign on an item with 60 days of buffer cannot outrank the same sign on the critical path."""
    c = criticality(float_days)
    signs = min(30, sum(sign_weights))
    return round(min(100.0, c * delay_component(d50, d90) + signs * (0.3 + 0.7 * c)), 1)


def level(score, impact_days):
    if score >= 75 and impact_days > 0: return "critical"
    if score >= 50: return "high"
    if score >= 25: return "medium"
    return "low"
