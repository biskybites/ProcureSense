"""Scores every tool against its planted answer key. This (and the eval_*.py files) are the ONLY code allowed to read ground-truth files.
Usage: PYTHONPATH=src python -m evals.run_evals scenario_a_switchgear        (needs ANTHROPIC_API_KEY + PROCURESENSE_MODEL in .env)
       PYTHONPATH=src python -m evals.run_evals scenario_a_switchgear --tools 3,4     (tools 3 and 4 need no API key)"""
import json, sys, time
from pathlib import Path
from procuresense.core.context import make_context
from procuresense.tools import bid_leveling, compliance, lead_time, delivery_risk
from . import eval_bid_leveling, eval_compliance, eval_delivery_risk, eval_lead_time


def main(scenario: str, tools=(1, 2, 3, 4)):
    ctx = make_context()
    D = ctx.settings.data_dir
    sd = D / scenario
    req = lambda n: json.loads((sd / "requests" / n).read_text())
    out = {}
    if 1 in tools:
        env = bid_leveling.run(bid_leveling.Request(**req("bid_leveling.json")), make_context()).model_dump()
        out["bid_leveling"] = dict(metrics=eval_bid_leveling.score(env, sd / "ground_truth.json"), status=env["status"], meta=env["meta"])
    if 2 in tools:
        env = compliance.run(compliance.Request(**req("compliance.json")), make_context()).model_dump()
        out["compliance"] = dict(metrics=eval_compliance.score(env, sd / "ground_truth.json"), status=env["status"], meta=env["meta"])
    if 3 in tools:
        out["lead_time"] = dict(metrics=eval_lead_time.score(D))
    if 4 in tools:
        env = delivery_risk.run(delivery_risk.Request(**req("delivery_risk.json")), make_context()).model_dump()
        out["delivery_risk"] = dict(metrics=eval_delivery_risk.score(env, sd / "ground_truth_delivery_risk.json"), status=env["status"])
    res = Path("evals/results"); res.mkdir(parents=True, exist_ok=True)
    f = res / f"{scenario}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    f.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v["metrics"] for k, v in out.items()}, indent=1, default=str)); print("written:", f)


if __name__ == "__main__":
    a = sys.argv[1:]
    tools = tuple(int(x) for x in a[a.index("--tools") + 1].split(",")) if "--tools" in a else (1, 2, 3, 4)
    main(a[0], tools)
