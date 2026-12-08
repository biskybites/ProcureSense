# Data provenance

| Path | What it is | Synthetic or public | How it was made |
|---|---|---|---|
| data/scenario_a_switchgear/rfq_scope.md, bids/*.md | RFQ and three vendor bids (fictional vendors Apex, Brightline, Cobalt) | SYNTHETIC | written for this hackathon |
| data/scenario_a_switchgear/spec_section.md, submittals/submittal_brightline.md | Short specification and a submittal with planted problems | SYNTHETIC | `scripts/compliance_scenario_a.py` |
| data/scenario_a_switchgear/ground_truth.json | Answer key for tools 1 and 2 | SYNTHETIC | same script; read only by evals/ |
| data/scenario_a_switchgear/schedule.csv, purchase_orders.csv, vendor_notes.md | Project schedule, 18 POs, vendor notes (5 planted risks, 4 decoys) | SYNTHETIC | written for this hackathon |
| data/scenario_a_switchgear/ground_truth_delivery_risk.json | Answer key for tool 4 | SYNTHETIC | read only by evals/ |
| data/scenario_a_switchgear/equipment_profile.json, scenario.json, requests/*.json | Inputs for tool 3 and the pipeline | SYNTHETIC | written for this hackathon |
| data/reference/scope_taxonomy.yaml, synonyms.yaml, risk_rules.yaml, driver_adjustments.yaml | Our own vocabularies and rule weights | OURS | design choices, documented in README |
| data/reference/lead_time_reference.csv | 13 lead-time evidence rows | **PUBLIC** | read from the web on 2026-12-06; URL, publisher, date read and a short verbatim snippet on every row (see data/reference/sources.md) |

All vendor names are fictional. No confidential client data was used.
