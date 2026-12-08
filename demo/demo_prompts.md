# Exact prompts typed into Claude Desktop / Claude Code (acting as "Amber") during the video

Setup once: `claude mcp add procuresense -- env PYTHONPATH=src python -m procuresense.mcp_server` (or paste demo/mcp_client_config.json into Claude Desktop).
All document ids are paths under `data/`.

1. **Bid leveling**
   "Use level_bids for package PKG-SWGR-001. RFQ: scenario_a_switchgear/rfq_scope.md. Bids: V-APEX scenario_a_switchgear/bids/bid_apex.md, V-BRIGHTLINE scenario_a_switchgear/bids/bid_brightline.md, V-COBALT scenario_a_switchgear/bids/bid_cobalt.md. Who is cheapest as quoted, who is cheapest after leveling, and what are the hidden exclusions? Show the quotes."
2. **Compliance** (on the vendor tool 1 recommended)
   "Now use check_compliance for V-BRIGHTLINE. Spec: scenario_a_switchgear/spec_section.md. Submittal: scenario_a_switchgear/submittals/submittal_brightline.md. Show the deviations with both quotes and the items you are not sure about."
3. **Lead time**
   "Use predict_lead_time for lv_switchgear, 480V, 4000 A, custom, quantity 2, region US, order date 2027-01-25, vendor quoted 36 weeks. Is the quote realistic and how strong is the evidence?"
4. **Delivery risk** (with upstream)
   "Use assess_delivery_risk with schedule scenario_a_switchgear/schedule.csv, POs scenario_a_switchgear/purchase_orders.csv, notes scenario_a_switchgear/vendor_notes.md, as of 2027-03-15. Pass the compliance and lead-time handoffs from the previous steps as upstream. Rank the risks and explain why PO-1009 is low."
5. **Trust moment**
   "Use predict_lead_time for equipment type ups, order date 2027-01-25." (it must abstain)
6. **Fallback if MCP misbehaves:** `make demo` and show out/<scenario>/<timestamp>/suite_report.md
