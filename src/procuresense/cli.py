"""python -m procuresense.cli <command> ...
  level_bids | check_compliance | predict_lead_time | assess_delivery_risk   <request.json>   run one tool
  run <scenario_folder>                                                                      full pipeline 1 -> 2 -> 3 -> 4
  eval <scenario_name>                                                                       score tools against ground truth
"""
import json, sys
from pathlib import Path
from .core.context import make_context
from .tools import bid_leveling, compliance, lead_time, delivery_risk

TOOLS = {"level_bids": bid_leveling, "check_compliance": compliance, "predict_lead_time": lead_time, "assess_delivery_risk": delivery_risk}


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] in TOOLS:
        mod = TOOLS[a[0]]
        print(mod.run(mod.Request(**json.load(open(a[1]))), make_context()).model_dump_json(indent=2)); return
    if len(a) == 2 and a[0] == "run":
        from .pipeline import run_scenario
        res = run_scenario(a[1], data_dir=make_context().settings.data_dir)
        print(res["report_md"]); print(f"\nSuite status: {res['status']}. Files written to {res['out_dir']}"); return
    if len(a) == 2 and a[0] == "eval":
        from evals.run_evals import main as ev
        ev(a[1]); return
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
