"""Scoring and the award decision: code only (guide 7.1 steps 8-9)."""
from datetime import date


def score_vendors(vendors, price_table, scope_counts, weeks, weights, required_n, required_date=None, order_date=None):
    leveled = {r["vendor_id"]: r["leveled_price"] for r in price_table if r["leveled_price"]}
    lo = min(leveled.values()) if leveled else None
    wk = [w for w in weeks.values() if w]
    best_wk = min(wk) if wk else None
    out = []
    for v in vendors:
        ps = (lo / leveled[v]) if (lo and v in leveled) else 0.0
        inc, par = scope_counts.get(v, (0, 0))
        ss = ((inc + 0.5 * par) / required_n) if required_n else 1.0
        w = weeks.get(v)
        sch = (best_wk / w) if (best_wk and w) else 0.0
        if w and required_date and order_date:
            need_weeks = (date.fromisoformat(required_date) - date.fromisoformat(order_date)).days / 7
            if w > need_weeks:
                sch *= 0.5      # penalty: quoted lead time cannot meet the required date
        score = weights["price"] * ps + weights["scope"] * ss + weights["schedule"] * sch
        out.append(dict(vendor_id=v, score=round(score, 4),
                        score_breakdown=dict(price=round(ps, 4), scope=round(ss, 4), schedule=round(sch, 4))))
    out.sort(key=lambda r: -r["score"])
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def decide(ranking, price_table, tie_gap_pct, mixed_currency, top_unverified_high, conditions):
    top = ranking[0]["vendor_id"]
    row = {r["vendor_id"]: r for r in price_table}
    reasons = []
    prices = sorted(r["leveled_price"] for r in price_table if r["leveled_price"])
    if mixed_currency:
        reasons.append("bids use different currencies and no exchange rates were supplied")
    if not row[top]["price_comparable"]:
        reasons.append(f"{top} has unpriced scope gaps, so its leveled price is only a lower bound")
    if len(prices) >= 2 and (prices[1] - prices[0]) / prices[0] * 100 < tie_gap_pct:
        reasons.append(f"the two best leveled prices are within {tie_gap_pct}% of each other")
    if top_unverified_high:
        reasons.append(f"a high-severity finding for {top} has an unverified quote")
    if reasons:
        return dict(decision="human_review", vendor_id=None, review_reasons=reasons, conditions=[])
    return dict(decision="recommend_with_conditions" if conditions else "recommend",
                vendor_id=top, review_reasons=[], conditions=conditions)
