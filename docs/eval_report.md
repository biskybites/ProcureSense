# Evaluation report (scenario A)

**Status of each number.** Measured = produced by running the code in this repo today. NOT YET MEASURED = needs a real model run (`make eval`).

## Tool 4 Delivery Risk (no LLM) - measured
Run: `make eval-nokey` (compliance handoff for V-BRIGHTLINE supplied as upstream).
| Metric | Result |
|---|---|
| Top-3 recall of planted real risks | 3/3 |
| Decoys in the top 5 | 0 of 4 |
| False-alarm rate on decoys | 0.0 |
| Level accuracy over the 9 labelled POs | 100% |
| Spearman vs expected order of the 5 real risks | 1.0 |
| Unlinked PO reported / inferred link flagged | yes / yes |
| Warning-sign sources verified | 100% |
**Caveat:** the schedule, POs and answer key were written by us together and the scoring weights were tuned on this same scenario, so these results show the logic works as designed, not that it generalises. There is no scenario B yet.

## Tool 3 Lead Time (no LLM) - measured
Leave-one-out over 13 sourced rows (6 equipment types): the hidden row's range overlapped the estimated P10-P90 in **8 of 11** testable cases (73%); mean interval width 26.7 weeks; abstains on an unknown equipment type (tested); same input gives the same quantiles (tested).
Misses: ref-001, ref-003, ref-007 (sources that genuinely disagree with the others). With so few rows, evidence is reported as weak or moderate and ranges are widened.

## Tools 1 and 2 - NOT YET MEASURED with a real model
`make eval` scores them against `ground_truth.json` (hidden-exclusion recall, leveled price error, per-requirement status accuracy, false-compliance rate, citation validity).
In the offline test suite (a scripted fake LLM, so it tests our code, not a model) they reproduce the planted answers: 4/4 hidden exclusions, leveled prices exact, 26 requirements with zero false compliance. Paste the real-run numbers here after `make eval`, and run it 3 times to report the spread.

## Failure analysis (fill after real runs, keep honest)
Known gaps: no scenario B; tool 3's public evidence is thin and sometimes conflicting; tool 4's hedging rule is keyword-based; only markdown/CSV documents were exercised.
