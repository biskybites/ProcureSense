"""Scores Tool 2 against ground truth. Only evals/ may read ground_truth.json."""
import json
from pathlib import Path


def score(env: dict, gt_path: Path) -> dict:
    gt = json.loads(gt_path.read_text())["compliance"]
    pred = {r["req_id"]: r["status"] for r in env["result"]["requirements"]}
    common = [k for k in gt if k in pred]
    acc = sum(pred[k] == gt[k] for k in common) / len(gt)
    dev = [k for k in gt if gt[k] == "deviates"]
    dev_recall = sum(pred.get(k) == "deviates" for k in dev) / len(dev) if dev else 1.0
    false_comp = [k for k in common if pred[k] == "complies" and gt[k] in ("deviates", "missing")]
    srcs = [r["spec_source"] for r in env["result"]["requirements"]] + [s for r in env["result"]["requirements"] for s in r["submittal_sources"]]
    return dict(status_accuracy=round(acc, 3), deviation_recall=dev_recall,
                false_compliance_rate=len(false_comp) / len(gt), false_compliance_ids=false_comp,
                citation_validity=(sum(s["verified"] for s in srcs) / len(srcs)) if srcs else 1.0,
                n_requirements=len(pred), n_ground_truth=len(gt))
