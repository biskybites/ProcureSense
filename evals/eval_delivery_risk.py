"""Scores Tool 4 against its planted answer key. Only evals/ may read ground-truth files."""
import json
from pathlib import Path


def _spearman(a: list, b: list) -> float:
    common = [x for x in a if x in b]
    n = len(common)
    if n < 2: return 1.0
    ra = {x: i for i, x in enumerate(common)}
    rb = {x: i for i, x in enumerate(sorted(common, key=b.index))}
    d2 = sum((ra[x] - rb[x]) ** 2 for x in common)
    return round(1 - 6 * d2 / (n * (n * n - 1)), 3)


def score(env: dict, gt_path: Path) -> dict:
    gt = json.loads(gt_path.read_text())
    ranked = [r["po_id"] for r in env["result"]["risks"]]
    exp = gt["real_risks_in_expected_order"]
    top3 = set(ranked[:3]); top5 = ranked[:5]
    levels = {r["po_id"]: r["risk_level"] for r in env["result"]["risks"]}
    srcs = [s for f in env["findings"] for s in f["sources"]]
    return dict(top3_recall=round(len(top3 & set(exp[:3])) / 3, 3),
                decoys_in_top5=[d for d in gt["decoys"] if d in top5],
                false_alarm_rate=round(sum(levels.get(d) not in ("low",) for d in gt["decoys"]) / len(gt["decoys"]), 3),
                level_accuracy=round(sum(levels.get(k) == v for k, v in gt["levels"].items()) / len(gt["levels"]), 3),
                spearman_vs_expected=_spearman([p for p in ranked if p in exp], exp),
                unlinked_ok=sorted(u["po_id"] for u in env["result"]["unlinked_pos"]) == sorted(gt["unlinked_pos"]),
                inferred_ok=all(any(p in d["detail"] for d in env["result"]["data_quality"]) for p in gt["inferred_links"]),
                citation_validity=(sum(s["verified"] for s in srcs) / len(srcs)) if srcs else 1.0)
