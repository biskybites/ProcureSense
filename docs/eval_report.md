
# Evaluation Report

## Evaluation setup

Offline tests use a scripted stand-in for the model, so they check application logic rather than actual model accuracy.

Real-model configuration:
- Model: openai/gpt-oss-120b
- Provider: Groq

## Tool 3: Lead Time

Leave-one-out evaluation (no LLM):

- Reference rows: 13
- Equipment types: 6
- Tested rows: 11
- Interval overlap rate: 63.6% (7/11)
- Mean interval width: 28.8 weeks
- Abstains on unknown equipment type: True

## Tool 4: Delivery Risk

Rule-based evaluation (no LLM):

- Top-3 recall: 1.00
- Decoys in top 5: 0
- False alarm rate: 0.00
- Level accuracy: 1.00
- Spearman correlation: 1.00
- Unlinked OK: True
- Inferred OK: True
- Citation validity: 1.00

These results apply to the evaluation scenario and do not establish
equivalent real-world performance.

## Tool 1: Bid Leveling

Pending real-model run.

## Tool 2: Compliance

Pending evaluation.

## What still goes wrong

- A PO with status `on_hold` is not scored as risky.
- A vendor quote far above an open-ended evidence range is labelled "within".
- Two lead-time rows come from one article.
- Tool 3 has no drivers for seismic, custom configuration or vendor backlog.
- Lead-time evaluation has 7 of 11 intervals overlapping the hidden reference values.
- The mean predicted interval width is 28.8 weeks, indicating relatively broad estimates.
