"""Leave-one-out evaluation of Tool 3 using only the reference table itself (guide 7.3 / 9)."""
from datetime import date
from procuresense.tools.lead_time import estimate, reference as R
from procuresense.tools.lead_time.schema import Options


def score(data_dir) -> dict:
    rows = R.load(data_dir / "reference" / "lead_time_reference.csv")
    o, tested, hit, widths, detail = Options(), 0, 0, [], []
    for hidden in rows:
        rest = [r for r in rows if r.ref_id != hidden.ref_id]
        est = estimate(rest, hidden.equipment_type, {}, date(2027, 1, 25), o)
        if est is None: continue
        tested += 1
        lo, hi = hidden.lo, (float("inf") if hidden.open_ended else hidden.hi)
        ok = not (hi < est["p10"] or lo > est["p90"])
        hit += ok; widths.append(est["p90"] - est["p10"]); detail.append(dict(hidden=hidden.ref_id, covered=ok, p10=round(est["p10"], 1), p90=round(est["p90"], 1), strength=est["strength"]))
    types = {r.equipment_type for r in rows}
    return dict(rows=len(rows), types=len(types), tested=tested, interval_overlap_rate=round(hit / tested, 3) if tested else None,
                mean_interval_width_weeks=round(sum(widths) / len(widths), 1) if widths else None, detail=detail,
                abstains_on_unknown_type=estimate(rows, "unknown_gizmo", {}, date(2027, 1, 25), o) is None)
