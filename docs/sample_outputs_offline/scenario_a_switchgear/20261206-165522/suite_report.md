# ProcureStack suite report: PKG-SWGR-001
Scenario `scenario_a_switchgear` as of 2027-03-15. Suite status: **needs_human_review**.
_All data is SYNTHETIC except the lead-time reference table, which cites public sources._

## 1. The decision in three lines
1. **Award:** 3 bids compared on 8 required scope items; 4 hidden exclusion(s) found. Lowest as quoted: V-APEX; lowest after leveling: V-BRIGHTLINE. Recommendation: recommend with conditions for V-BRIGHTLINE.
2. **Approval:** 26 requirements checked: 17 comply, 5 deviate, 2 missing, 2 unclear. Overall: non compliant; blocking deviations R-003, R-006, R-009, R-018; missing mandatory items R-023, R-024. A resubmittal is likely. 2 item(s) need a person.
3. **Schedule:** 2 critical, 1 high, 2 medium, 12 low-risk purchase orders (2 already delivered). Expected delivery of the package: 2027-06-14 to 2028-09-04 (evidence weak).

## 2. Bid leveling
| Vendor | Base price | Leveled price | Quoted lead time | Rank |
|---|---|---|---|---|
| V-BRIGHTLINE | USD 1,240,000 [bid_brightline.md line 13-13] | USD 1,292,000 | 36.0 weeks | 1 |
| V-COBALT | USD 1,520,000 [bid_cobalt.md line 17-17] | USD 1,533,000 | 24.0 weeks | 2 |
| V-APEX | USD 1,230,000 [bid_apex.md line 14-14] | USD 1,344,000 | 28.0 weeks | 3 |

**Recommendation:** recommend with conditions for V-BRIGHTLINE

- V-BRIGHTLINE has the best overall score (0.8958); breakdown {'price': 1.0, 'scope': 0.875, 'schedule': 0.6667}.
- Leveled price 1,292,000 versus lowest-as-quoted vendor V-APEX.
- Condition: Clarify before award: V-BRIGHTLINE does not include Spare parts / spare breakers (excluded).

Hidden exclusions and conditions:
- **price qualification** (medium): V-APEX has a price condition: escalation after 60 days [bid_apex.md line 20-20]
- **hidden exclusion** (high): V-APEX does not include Freight and offloading at site (excluded). [bid_apex.md line 17-17]
- **hidden exclusion** (high): V-APEX does not include Start-up and commissioning support (excluded). [bid_apex.md line 18-18]
- **price qualification** (medium): V-APEX price validity (30 days) is shorter than the RFQ asks (90 days). [bid_apex.md line 19-19]
- **hidden exclusion** (high): V-BRIGHTLINE does not include Spare parts / spare breakers (excluded). [bid_brightline.md line 16-16]
- **hidden exclusion** (high): V-COBALT does not include Operator training (excluded). [bid_cobalt.md line 22-22]
- **non conforming item** (high): V-COBALT offers 3200 A for main bus rating, lineup 2; the RFQ requires 4000 A. [bid_cobalt.md line 7-7]
- **price qualification** (medium): V-COBALT price validity (60 days) is shorter than the RFQ asks (90 days). [bid_cobalt.md line 23-23]

## 3. Spec and submittal compliance
26 requirements checked: 17 comply, 5 deviate, 2 missing, 2 unclear. Overall: non compliant; blocking deviations R-003, R-006, R-009, R-018; missing mandatory items R-023, R-024. A resubmittal is likely. 2 item(s) need a person.

| Req | Clause | Status | Why |
|---|---|---|---|
| R-003 | 2.1.C | **deviates** | Submittal states 50 kA; spec requires not less than 65 kA. [spec_section.md line 11-11] [submittal_brightline.md line 9-9] |
| R-006 | 2.1.F | **deviates** | Submittal states 54 in; spec requires not more than 48 in. [spec_section.md line 14-14] [submittal_brightline.md line 12-12] |
| R-009 | 2.2.B | **deviates** | Submittal lists the 2002 edition; spec requires 2015. [spec_section.md line 19-19] [submittal_brightline.md line 15-15] |
| R-017 | 2.4.C | **unclear** | Spec allows 'or equal'; an engineer must judge whether the offered item is equal. [spec_section.md line 31-31] [submittal_brightline.md line 23-23] |
| R-018 | 2.5.A | **deviates** | Vendor-declared exception: Exception: finish colour will be RAL 7035 light grey in lieu of ANSI 61 light gray. [spec_section.md line 34-34] [submittal_brightline.md line 24-24] |
| R-020 | 2.5.C | **unclear** | This requirement refers to another section that is not part of the documents provided; a person must check it. [spec_section.md line 36-36] |
| R-021 | 2.6.A | **deviates** | Submittal addresses 2.6.A. [spec_section.md line 39-39] [submittal_brightline.md line 26-26] |
| R-023 | 2.7.A | **missing** | Nothing in the submittal addresses this requirement (searched twice). [spec_section.md line 43-43] |
| R-024 | 2.7.B | **missing** | Nothing in the submittal addresses this requirement (searched twice). [spec_section.md line 44-44] |

## 4. Lead time
lv_switchgear: expect 20 to 84 weeks (median 52) from order, i.e. delivery between 2027-06-14 and 2028-09-04 (upper end is a lower bound). Evidence is weak (3 sourced rows). The quoted 36 weeks sits inside the evidence range (20-84 weeks).
- ref-001: eCommerce Fastlane, "standard switchgear running roughly 20 to 44 weeks" (https://ecommercefastlane.com/electrical-panel-lead-times-contractors-facility-managers/, read 2026-12-06)
- ref-002: Nexans, "standard switchboards near 52 weeks, power circuit breaker switchboards past 84 weeks" (https://www.nexans.com/?p=35662, read 2026-12-06)
- ref-003: Nexans, "standard switchboards near 52 weeks, power circuit breaker switchboards past 84 weeks" (https://www.nexans.com/?p=35662, read 2026-12-06)
- Evidence strength: **weak** (only one row, or the sources conflict). To narrow the range: A written factory slot confirmation from the vendor; A recent quote for the same rating and configuration from a second vendor.

## 5. Top at-risk purchase orders
| # | PO | Item | Level | Score | Expected (P50 / P90) | Need | Float | Warning signs |
|---|---|---|---|---|---|---|---|---|
| 1 | PO-1004 | Diesel generator 2 MW | **critical** | 100.0 | 2027-10-05 / 2027-10-26 | 2027-08-15 | 0 d | R1 delivery is promised after the need-on-site date (2027-10-05 vs need 2027-08-15) ; R6 a vendor note uses hedging language ("tentative") ; R9 the delivery date was revised later (2027-06-10 moved to 2027-10-05)  |
| 2 | PO-1001 | LV switchgear lineup 1 (4000 A) | **critical** | 88.0 | 2027-08-20 / 2028-09-04 | 2027-08-02 | 0 d | R1 delivery is promised after the need-on-site date (2027-08-20 vs need 2027-08-02) ; R4 the submittal is not approved (submitted) ; R5 the compliance check found blocking deviations (R-003, R-006, R-009, R-018)  |
| 3 | PO-1002 | LV switchgear lineup 2 (4000 A) | **high** | 70.0 | 2027-08-12 / 2028-09-04 | 2027-08-16 | 0 d | R4 the submittal is not approved (submitted) ; R5 the compliance check found blocking deviations (R-003, R-006, R-009, R-018)  |
| 4 | PO-1005 | Chiller 500 ton | **medium** | 35.3 | 2027-08-01 / 2027-08-22 | 2027-08-10 | 0 d | R3 the vendor has not acknowledged the PO (no acknowledgement) ; R4 the submittal is not approved (not_submitted) ; R7 there has been no recent update (last update 59 days before 2027-03-15)  |
| 5 | PO-1006 | UPS system 1 MW | **medium** | 30.8 | 2027-07-25 / 2027-08-15 | 2027-08-02 | 0 d | R3 the vendor has not acknowledged the PO (acknowledged 39 days after order) ; R6 a vendor note uses hedging language ("pending") ; R7 there has been no recent update (last update 33 days before 2027-03-15)  |

- **PO-1004** suggestions: request expedite (Ask the vendor what it would take to pull delivery in before the need-on-site date.); resequence install (Check whether installation can be resequenced around the late delivery.); confirm slot in writing (Ask the vendor to confirm the factory slot and ship date in writing.)
- **PO-1001** suggestions: request expedite (Ask the vendor what it would take to pull delivery in before the need-on-site date.); resequence install (Check whether installation can be resequenced around the late delivery.); expedite submittal review (Prioritise the submittal review so manufacture release is not waiting on approval.)
- **PO-1002** suggestions: expedite submittal review (Prioritise the submittal review so manufacture release is not waiting on approval.); early release long lead parts (Discuss early release of long-lead parts while open items are resolved.)
- **PO-1005** suggestions: escalate to vendor executive (Escalate above the account contact; the vendor has missed or moved commitments.); confirm slot in writing (Ask the vendor to confirm the factory slot and ship date in writing.); expedite submittal review (Prioritise the submittal review so manufacture release is not waiting on approval.)
- **PO-1006** suggestions: escalate to vendor executive (Escalate above the account contact; the vendor has missed or moved commitments.); confirm slot in writing (Ask the vendor to confirm the factory slot and ship date in writing.)

Looked risky but rated low (float or delivery absorbs it): PO-1009 (R1), PO-1014 (R3), PO-1013 (R7).
Not on the schedule: PO-1019 (Temporary construction power skid).
Scoring: P90 allowance without lead-time evidence is 21 days (from risk_rules.yaml).

## 6. Cross-check warnings
- **X1** (high): The recommended vendor V-BRIGHTLINE does not comply: blocking deviations R-003, R-006, R-009, R-018; missing mandatory items R-023, R-024. The next-ranked vendor in the leveling is V-COBALT; its submittal has not been checked.
- **X3** (medium): A resubmittal is likely, which adds time before manufacture can be released. The added time is not quantified here because no sourced figure exists; ask the vendor for its resubmittal turnaround.
- **X4** (high): PO-1001 (LV switchgear lineup 1 (4000 A)): the lead-time P90 date 2028-09-04 is later than the need-on-site date 2027-08-02; delivery-risk rated it critical (score 88.0). Lead-time evidence is weak.
- **X4** (high): PO-1002 (LV switchgear lineup 2 (4000 A)): the lead-time P90 date 2028-09-04 is later than the need-on-site date 2027-08-16; delivery-risk rated it high (score 70.0). Lead-time evidence is weak.

## 7. Needs a person
- _compliance_: unclear: needs an engineer - 2.4.C: Spec allows 'or equal'; an engineer must judge whether the offered item is equal.
- _compliance_: unclear: needs an engineer - 2.5.C: This requirement refers to another section that is not part of the documents provided; a person must check it.
- _lead_time_: sources conflict - Sources disagree (ref-001 vs ref-002, ref-001 vs ref-003, ref-002 vs ref-003): their ranges do not overlap, so the range was widened.
- _lead_time_: evidence is weak - Get a written factory slot confirmation or a recent quote for this exact equipment.
- _delivery_risk_: level is high on the P50 view but critical on the P90 view - PO-1001 (LV switchgear lineup 1 (4000 A)) is critical risk: expected 2027-08-20 (P50) / 2028-09-04 (P90) against need 2027-08-02 with 0 days of float; delivery is promised after the need-on-site date; the submittal is not approved; the compliance check found blocking deviations.
- _delivery_risk_: level is medium on the P50 view but high on the P90 view - PO-1002 (LV switchgear lineup 2 (4000 A)) is high risk: expected 2027-08-12 (P50) / 2028-09-04 (P90) against need 2027-08-16 with 0 days of float; the submittal is not approved; the compliance check found blocking deviations.
- _delivery_risk_: last update is 59 days old - PO-1005 (Chiller 500 ton) is medium risk: expected 2027-08-01 (P50) / 2027-08-22 (P90) against need 2027-08-10 with 0 days of float; the vendor has not acknowledged the PO; the submittal is not approved; there has been no recent update.
- _delivery_risk_: last update is 33 days old - PO-1006 (UPS system 1 MW) is medium risk: expected 2027-07-25 (P50) / 2027-08-15 (P90) against need 2027-08-02 with 0 days of float; the vendor has not acknowledged the PO; a vendor note uses hedging language; there has been no recent update.
- _delivery_risk_: confidence 0.5 below 0.6 - PO-1010 has no linked activity; matched to A-330 (Install generator paralleling gear) by name similarity (100).
- _delivery_risk_: PO-1019 is not on the schedule and a vendor note uses hedging language - Find which activity needs Temporary construction power skid and add the link.
- _crosscheck_: X1 - The recommended vendor V-BRIGHTLINE does not comply: blocking deviations R-003, R-006, R-009, R-018; missing mandatory items R-023, R-024. The next-ranked vendor in the leveling is V-COBALT; its submittal has not been checked.

## 8. Cost and time of this run
| Tool | Model | LLM calls | Input tokens | Output tokens | Seconds | Est. cost USD |
|---|---|---|---|---|---|---|
| bid_leveling | fake-model | 5 | 0 | 0 | 0.0 | 0.0 |
| compliance | fake-model | 8 | 0 | 0 | 0.0 | 0.0 |
| lead_time | fake-model | 0 | 0 | 0 | 0.0 | 0.0 |
| delivery_risk | fake-model | 0 | 0 | 0 | 0.0 | 0.0 |
| **total** | | 13 | 0 | 0 | 0.0 | 0.0000 |
_Tools 3 and 4 use no LLM: every number there is computed in code._
