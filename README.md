# ProcureSense (working name)

Four specialist procurement agents that an agent like Amber can call over MCP.
Kaya AI Grand Challenge, Track 03 (Vertical Agents). Division: <Students|Professionals>.

## Why
Buyers compare bids by hand, check datasheets line by line, guess lead times and miss what will really be late.
Each tool turns one of those jobs into a structured, cited result a procurement team can act on next day.
They hand off to each other: the cheapest bid as quoted is not the cheapest after leveling, the leveled winner's submittal is checked, its lead time is tested against public evidence, and the schedule is re-ranked with all of that.

## The tools
| Tool | MCP name | Input | Output |
|---|---|---|---|
| Bid Leveling | `level_bids` | RFQ + 2 or more bids | scope matrix, hidden exclusions, leveled prices, ranking, recommendation |
| Spec & Submittal Compliance | `check_compliance` | spec + submittal | every requirement: complies / deviates / missing / unclear, both quotes cited |
| Lead Time Prediction | `predict_lead_time` | equipment profile, order date, optional vendor quote | P10 / P50 / P90 weeks and dates, evidence strength, quote realism; abstains on unknown types |
| Schedule & Delivery Risk | `assess_delivery_risk` | schedule + POs + vendor notes (+ upstream handoffs) | ranked at-risk POs, warning signs with row sources, suggested actions |

Every tool returns the same JSON envelope (`status`, `confidence`, `summary`, `result`, `findings` with verified quotes, `warnings`, `handoff`, `meta`).

## Quick start
    git clone <repo> && cd procuresense
    pip install -r requirements.txt
    cp .env.example .env        # set PROCURESENSE_MODEL (exact model id) and ANTHROPIC_API_KEY
    make test                   # offline, no key needed
    make demo                   # full pipeline on scenario A -> out/<scenario>/<time>/suite_report.md

(Without `make`: `PYTHONPATH=src python -m procuresense.cli run data/scenario_a_switchgear`.)

## Use it from an MCP client
Claude Code: `claude mcp add procuresense -- env PYTHONPATH=src python -m procuresense.mcp_server`
Claude Desktop: merge `demo/mcp_client_config.json` into your config (set the absolute path). Prompts used in the demo: `demo/demo_prompts.md`.

## How we avoid making things up
- The LLM only extracts and explains (tools 1 and 2). Prices, unit conversions, dates, scores and quantiles are computed in code; tools 3 and 4 use no LLM at all.
- Every finding carries a verbatim quote and locator. `core/citations.py` checks it against the document (a changed number such as 65 kA vs 50 kA fails). Unverified low/medium findings are dropped; high/critical ones are kept but flagged for a person with confidence capped at 0.4.
- "Not mentioned", "missing", "unclear" and "insufficient evidence" are normal outputs. Silence is never treated as inclusion or compliance.
- Tool 3 abstains on an equipment type it has no sourced evidence for, widens the range when sources are thin or conflict, and prints its evidence strength.
- Confidence comes from checkable signals (quote verified, passes agree, directness), not from the model's self-report. Below 0.6 a finding goes to the "Needs a person" queue.
- `tests/test_no_ground_truth_leak.py` proves `src/` never reads an answer key.
- Cross-checks (`crosscheck.py`): X1 recommended vendor does not comply, X2 vendor quote outside the evidence range, X3 resubmittal likely, X4 P90 date after need date, X5 any tool needs a person.

## Results (offline test suite and planted answer keys, scenario A)
Fill from `make eval` (tools 1, 2) and `make eval-nokey` (tools 3, 4) and paste `docs/eval_report.md`. Numbers from our own scripted-LLM runs must not be presented as real-model accuracy.
Tool 4 (no LLM, verified in `tests/test_delivery_risk.py`): top-3 recall 3/3, 0 decoys in the top 5, level accuracy 100% on the planted scenario.
Tool 3 leave-one-out over the 13 sourced rows: the hidden row's range overlaps the estimated P10-P90 in 8 of 11 testable cases (73%); mean interval width 26.7 weeks. We report it as measured.

## Models, cost and speed
Model: <paste PROCURESENSE_MODEL>. Tools 3 and 4 make no LLM calls. Fill the table from a real run (the last section of every `suite_report.md` prints it):
| Tool | LLM calls | Input tokens | Output tokens | Seconds | Est. cost USD |
|---|---|---|---|---|---|
| Bid Leveling | | | | | |
| Compliance | | | | | |
| Lead Time | 0 | 0 | 0 | <1 | 0 |
| Delivery Risk | 0 | 0 | 0 | <1 | 0 |

## Data
All scenario documents are SYNTHETIC with fictional vendors. The lead-time reference table is built from public web pages with URL, publisher, date read and a short snippet per row. See `docs/data_provenance.md` and `data/reference/sources.md`.

## Limitations (honest list)
- Tools 1 and 2 have only been tested against our own synthetic scenario A with a scripted LLM in the test suite; real-model accuracy must be measured with `make eval`.
- No held-out scenario B was built, so "works on new equipment" is shown only by tool 3 and 4's design, not by a second end-to-end scenario.
- Tool 3's evidence is thin (13 rows, trade-press and vendor pages, six equipment types) and sometimes conflicts; it says so and returns wide ranges. UPS, chillers, busway and cable are not covered and abstain.
- Tool 3 has no numeric driver multipliers (none are sourced); `context_notes` are not used yet.
- Tool 4 detects hedging language by keyword (not by an LLM); weights and the "sign points scaled by criticality" tweak are our tuning on the planted scenario.
- Documents are markdown/CSV in the demo; the PDF/XLSX readers exist but were not exercised on real bids. Scanned PDFs/OCR are not supported.
- This is a decision aid; a person must approve awards and submittals.
docs/sample_outputs_offline was produced with a scripted model and is not an accuracy result
## Team
<names, affiliations>
