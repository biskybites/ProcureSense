"""suite_report.md, built ONLY from the four envelopes (guide 6.5). Facts repeat their source locator in [brackets]."""


def _loc(sources, n=1):
    s = [x for x in sources if x.get("verified")][:n]
    return " ".join(f"[{x['doc_id'].split('/')[-1]} {x['locator']}]" for x in s)


def _money(x, cur="USD"):
    return f"{cur} {x:,.0f}" if x is not None else "n/a"


def build(sc, env, checks, queue, notes, status) -> str:
    bl, cp, lt, dr = (env.get(k) for k in ("bid_leveling", "compliance", "lead_time", "delivery_risk"))
    L = [f"# ProcureSense suite report: {sc['package_id']}", f"Scenario `{sc['scenario_id']}` as of {sc['as_of_date']}. Suite status: **{status}**.",
         "_All data is SYNTHETIC except the lead-time reference table, which cites public sources._", ""]
    # 1 decision
    L.append("## 1. The decision in three lines")
    v = bl["handoff"].get("recommended_vendor_id") if bl and bl["status"] != "error" else None
    L.append(f"1. **Award:** {bl['summary'] if bl else 'bid leveling did not run'}")
    L.append(f"2. **Approval:** {cp['summary'] if cp else '; '.join(notes) or 'not checked'}")
    L.append(f"3. **Schedule:** {dr['result']['summary']['headline'][0] if dr and dr['status'] != 'error' else 'delivery risk did not run'}"
             + (f" Expected delivery of the package: {lt['result']['estimate']['p10_date']} to {lt['result']['estimate']['p90_date']} (evidence {lt['handoff']['evidence_strength']})." if lt and lt["result"].get("estimate") else ""))
    L.append("")
    # 2 bid leveling
    L.append("## 2. Bid leveling")
    if bl and bl["status"] != "error":
        r = bl["result"]
        L += ["| Vendor | Base price | Leveled price | Quoted lead time | Rank |", "|---|---|---|---|---|"]
        rk = {x["vendor_id"]: x for x in r["ranking"]}
        for p in sorted(r["price_table"], key=lambda p: rk[p["vendor_id"]]["rank"]):
            lead = r["terms"].get(p["vendor_id"], {}).get("quoted_lead_time_weeks", {}).get("value")
            L.append(f"| {p['vendor_id']} | {_money(p['base_price'], p['currency'])} {_loc([p['base_price_source']])} | {_money(p['leveled_price'], p['currency'])}"
                     f"{'' if p['price_comparable'] else ' (lower bound)'} | {lead if lead is not None else 'n/a'} weeks | {rk[p['vendor_id']]['rank']} |")
        L += ["", f"**Recommendation:** {r['recommendation']['decision'].replace('_', ' ')}" + (f" for {r['recommendation']['vendor_id']}" if r['recommendation']['vendor_id'] else ""), ""]
        L += [f"- {x}" for x in r["recommendation"]["rationale"]] + [f"- Condition: {x}" for x in r["recommendation"]["conditions"]]
        L += ["", "Hidden exclusions and conditions:"]
        for f in bl["findings"]:
            if f["kind"] in ("hidden_exclusion", "price_qualification", "non_conforming_item", "quantity_mismatch", "scope_gap", "alternate_offered", "currency_issue"):
                L.append(f"- **{f['kind'].replace('_', ' ')}** ({f['severity']}): {f['statement']} {_loc(f['sources'])}")
    else:
        L.append("Not available." + (f" {bl['warnings']}" if bl else ""))
    # 3 compliance
    L += ["", "## 3. Spec and submittal compliance"]
    if cp and cp["status"] != "error":
        L.append(f"{cp['summary']}")
        L += ["", "| Req | Clause | Status | Why |", "|---|---|---|---|"]
        for q in cp["result"]["requirements"]:
            if q["status"] != "complies":
                L.append(f"| {q['req_id']} | {q['clause_ref']} | **{q['status']}** | {q['reasoning']} {_loc([q['spec_source']] + q['submittal_sources'], 2)} |")
    else:
        L.append("; ".join(notes) or "Not run.")
    # 4 lead time
    L += ["", "## 4. Lead time"]
    if lt and lt["status"] != "error":
        L.append(lt["summary"])
        for u in lt["result"]["reference_rows_used"]:
            L.append(f"- {u['ref_id']}: {u['source_publisher']}, \"{u['snippet']}\" ({u['url']}, read {u['retrieved_on']})")
        L.append(f"- Evidence strength: **{lt['result']['evidence_strength']}** ({lt['result']['evidence_reason']}). To narrow the range: " + "; ".join(lt["result"]["what_would_narrow_the_range"]) + ".")
    else:
        L.append("Not run.")
    # 5 delivery risk
    L += ["", "## 5. Top at-risk purchase orders"]
    if dr and dr["status"] != "error":
        L += ["| # | PO | Item | Level | Score | Expected (P50 / P90) | Need | Float | Warning signs |", "|---|---|---|---|---|---|---|---|---|"]
        for r in [r for r in dr["result"]["risks"] if r["risk_level"] != "low"][:10]:
            L.append(f"| {r['rank']} | {r['po_id']} | {r['item']} | **{r['risk_level']}** | {r['risk_score']} | {r['expected_delivery_p50']} / {r['expected_delivery_p90']} | {r['need_on_site']} | {r['float_days']} d | "
                     + "; ".join(f"{s['rule_id']} {s['description']} {_loc([x for x in s['sources']])}" for s in r["warning_signs"]) + " |")
        L.append("")
        for r in [r for r in dr["result"]["risks"] if r["risk_level"] != "low"][:5]:
            L.append(f"- **{r['po_id']}** suggestions: " + "; ".join(f"{m['action'].replace('_', ' ')} ({m['rationale']})" for m in r["mitigations"]))
        low = [r for r in dr["result"]["risks"] if r["risk_level"] == "low" and r["warning_signs"]]
        if low:
            L += ["", "Looked risky but rated low (float or delivery absorbs it): " + ", ".join(f"{r['po_id']} ({'; '.join(s['rule_id'] for s in r['warning_signs'])})" for r in low) + "."]
        if dr["result"]["unlinked_pos"]: L.append("Not on the schedule: " + ", ".join(f"{u['po_id']} ({u['item']})" for u in dr["result"]["unlinked_pos"]) + ".")
        L.append(f"Scoring: P90 allowance without lead-time evidence is {dr['result']['scoring']['slip_allowance_days']} days (from risk_rules.yaml).")
    else:
        L.append("Not run.")
    # 6 cross-checks
    L += ["", "## 6. Cross-check warnings"]
    L += [f"- **{c['rule']}** ({c['severity']}): {c['message']}" for c in checks if c["rule"] != "X5"] or ["None."]
    # 7 queue
    L += ["", "## 7. Needs a person"]
    L += [f"- _{q['tool']}_: {q.get('reason', '')} - {q.get('what_to_check', '')}" for q in queue] or ["Nothing flagged."]
    # 8 cost
    L += ["", "## 8. Cost and time of this run", "| Tool | Model | LLM calls | Input tokens | Output tokens | Seconds | Est. cost USD |", "|---|---|---|---|---|---|---|"]
    tot = [0, 0, 0, 0.0, 0.0]
    for k, e in env.items():
        if not e: continue
        m = e["meta"]
        L.append(f"| {k} | {m['model']} | {m['llm_calls']} | {m['input_tokens']} | {m['output_tokens']} | {m['latency_s']} | {m['cost_usd_est']} |")
        for i, key in enumerate(("llm_calls", "input_tokens", "output_tokens", "latency_s", "cost_usd_est")): tot[i] += m[key]
    L.append(f"| **total** | | {tot[0]} | {tot[1]} | {tot[2]} | {tot[3]:.1f} | {tot[4]:.4f} |")
    L.append("_Tools 3 and 4 use no LLM: every number there is computed in code._")
    return "\n".join(L) + "\n"
