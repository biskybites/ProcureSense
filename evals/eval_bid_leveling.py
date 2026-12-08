import json, sys
from pathlib import Path


def score(env: dict, gt_path: Path) -> dict:
    gt = json.loads(gt_path.read_text())["bid_leveling"]
    found = {(f["sources"] and None, ) for f in []}  # placeholder to keep structure simple
    cells = {}
    for row in env["result"]["scope_matrix"]:
        for v, c in row["cells"].items():
            cells[(v, row["scope_item_id"])] = c["status"]
    truth = {(e["vendor_id"], e["scope_item_id"]) for e in gt["hidden_exclusions"]}
    pred = {k for k, s in cells.items() if s in ("excluded", "by_others") and k[1] in {t[1] for t in truth}}
    tp = len(truth & pred)
    recall = tp / len(truth) if truth else 1.0
    precision = tp / len(pred) if pred else 1.0
    errs = {}
    for r in env["result"]["price_table"]:
        t = gt["leveled_prices"].get(r["vendor_id"])
        if t and r["leveled_price"]:
            errs[r["vendor_id"]] = abs(r["leveled_price"] - t) / t * 100
    allsrc = [s for f in env["findings"] for s in f["sources"]]
    return dict(exclusion_recall=round(recall, 3), exclusion_precision=round(precision, 3),
                price_error_pct=errs, max_price_error_pct=max(errs.values()) if errs else None,
                recommended_ok=env["handoff"]["recommended_vendor_id"] == gt["recommended_vendor_id"],
                verified_quote_share=(sum(s["verified"] for s in allsrc) / len(allsrc)) if allsrc else 1.0)
