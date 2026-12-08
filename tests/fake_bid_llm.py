"""Scripted stand-in for a model, so tests run offline. It 'reads' the bids by finding quotes in the real files."""
import json, re
from pathlib import Path
from procuresense.core.ingest.store import DocumentStore

DATA = Path(__file__).resolve().parents[1] / "data"
store = DocumentStore(DATA)
BIDS = "scenario_a_switchgear/bids/bid_{}.md"


def loc(doc_id, quote):
    for b in store.get(doc_id).blocks:
        if quote.lower() in b.text.lower():
            return b.id
    raise AssertionError(f"quote not in {doc_id}: {quote}")


def C(doc, quote, **kw):
    return dict(quote=quote, locator=loc(doc, quote), **kw)


def rfq():
    d = "scenario_a_switchgear/rfq_scope.md"
    items = [("S-FREIGHT", "Freight and offloading at site", "delivered to site and offloaded"),
             ("S-FWT", "Factory witness test", "Factory witness test, with 5 working days notice"),
             ("S-COMMISSIONING", "Start-up and commissioning support", "Start-up and commissioning support by a factory service engineer"),
             ("S-SPARES", "Spare breakers", "Two (2) spare breakers of each frame size"),
             ("S-TRAINING", "Operator training", "Operator training, one session of 4 hours"),
             ("S-OM-MANUALS", "O&M manuals", "Operation and maintenance manuals and as-built drawings"),
             ("S-SEISMIC", "Seismic certification", "Seismic certification for the installation location"),
             ("S-WARRANTY", "Warranty", "Warranty of 24 months from energization")]
    return dict(required_items=[C(d, q, scope_item_id=i, label=l) for i, l, q in items],
                validity=C(d, "Prices shall be valid for at least 90 days", value_text="90 days"))


def st(doc, item, status, quote):
    return C(doc, quote, scope_item_id=item, status=status)


def pl(doc, item, amt, quote, desc=""):
    return C(doc, quote, scope_item_id=item, amount=amt, currency="USD", description=desc)


def apex():
    d = BIDS.format("apex")
    return dict(
        base_price=pl(d, None, 1230000, "Total base price: USD 1,230,000"),
        priced_items=[pl(d, "S-TRAINING", 12000, "Operator training, 4 hours | USD 12,000"),
                      pl(d, "S-SEISMIC", 48000, "Seismic certification | USD 48,000")],
        statements=[st(d, "S-FREIGHT", "excluded", "Pricing is FOB factory. Freight and offloading by others."),
                    st(d, "S-COMMISSIONING", "excluded", "Start-up and commissioning is not included and is available on request."),
                    st(d, "S-FWT", "included", "complete with factory witness test"),
                    st(d, "S-SPARES", "included", "Two spare breakers per frame size | included"),
                    st(d, "S-TRAINING", "included", "Operator training, 4 hours | USD 12,000"),
                    st(d, "S-OM-MANUALS", "included", "Operation and maintenance manuals and as-built drawings | included"),
                    st(d, "S-SEISMIC", "included", "Seismic certification | USD 48,000"),
                    st(d, "S-WARRANTY", "included", "Warranty: 24 months from energization.")],
        qualifications=[],   # <- first pass MISSES the escalation clause; the keyword guard must catch it
        terms=dict(lead_time=C(d, "Delivery: 28 weeks from receipt", value_text="28 weeks"),
                   price_validity=C(d, "Prices valid for 30 days", value_text="30 days"),
                   warranty=C(d, "Warranty: 24 months", value_text="24 months")))


def bright():
    d = BIDS.format("brightline")
    return dict(
        base_price=pl(d, None, 1240000, "Total base price: USD 1,240,000"),
        priced_items=[pl(d, "S-FREIGHT", 48000, "Freight and offloading at site | USD 48,000"),
                      pl(d, "S-COMMISSIONING", 62000, "Start-up and commissioning, one visit | USD 62,000"),
                      pl(d, "S-TRAINING", 14000, "Operator training, 4 hours | USD 14,000"),
                      pl(d, "S-SEISMIC", 45000, "Seismic certification | USD 45,000"),
                      pl(d, "S-SPARES", 52000, "can be added as an option at USD 52,000")],
        statements=[st(d, "S-FREIGHT", "included", "Freight and offloading at site | USD 48,000"),
                    st(d, "S-COMMISSIONING", "included", "Start-up and commissioning, one visit | USD 62,000"),
                    st(d, "S-FWT", "included", "with factory witness test"),
                    st(d, "S-SPARES", "excluded", "Spare breakers are excluded from this proposal"),
                    st(d, "S-TRAINING", "included", "Operator training, 4 hours | USD 14,000"),
                    st(d, "S-OM-MANUALS", "included", "Operation and maintenance manuals and as-built drawings | included"),
                    st(d, "S-SEISMIC", "included", "Seismic certification | USD 45,000"),
                    st(d, "S-WARRANTY", "included", "Warranty: 24 months from energization.")],
        terms=dict(lead_time=C(d, "Lead time: 36 weeks", value_text="36 weeks"),
                   price_validity=C(d, "Prices valid for 90 days", value_text="90 days"),
                   warranty=C(d, "Warranty: 24 months", value_text="24 months")))


def cobalt(silent_om=False):
    d = BIDS.format("cobalt")
    sts = [st(d, "S-FREIGHT", "included", "Freight and offloading at site | USD 52,000"),
           st(d, "S-COMMISSIONING", "included", "Start-up and commissioning | USD 66,000"),
           st(d, "S-FWT", "included", "incl. factory witness test"),
           st(d, "S-SPARES", "included", "Two spare breakers per frame size | included"),
           st(d, "S-TRAINING", "excluded", "Operator training is excluded."),
           st(d, "S-SEISMIC", "included", "Seismic certification | USD 50,000"),
           st(d, "S-WARRANTY", "included", "Warranty: 24 months from energization.")]
    if not silent_om:
        sts.append(st(d, "S-OM-MANUALS", "included", "Operation and maintenance manuals and as-built drawings | included"))
    return dict(
        base_price=pl(d, None, 1520000, "Total base price: USD 1,520,000"),
        priced_items=[pl(d, "S-FREIGHT", 52000, "Freight and offloading at site | USD 52,000"),
                      pl(d, "S-COMMISSIONING", 66000, "Start-up and commissioning | USD 66,000"),
                      pl(d, "S-SEISMIC", 50000, "Seismic certification | USD 50,000")],
        statements=sts,
        non_conformities=[C(d, "Lineup 2 | main bus | 3200 A | 65 kA", description="main bus rating, lineup 2",
                            bid_value_text="3200 A", rfq_value_text="4000 A")],
        terms=dict(lead_time=C(d, "Delivery: 24 weeks", value_text="24 weeks"),
                   price_validity=C(d, "Prices valid for 60 days", value_text="60 days"),
                   warranty=C(d, "Warranty: 24 months", value_text="24 months")))


def make_fake(silent_om=False, tamper=None):
    def fn(purpose, user):
        if purpose == "extract_rfq":
            return rfq()
        if purpose.startswith("guard:"):
            items = []
            for line in user.split("Lines:")[1].splitlines():
                m = re.match(r"\[(.+?)\] (.*)", line)
                if m:
                    esc = "escalation" in m.group(2).lower()
                    items.append(dict(locator=m.group(1), quote=m.group(2), classification="qualification" if esc else "harmless",
                                      summary="escalation after 60 days" if esc else ""))
            return dict(items=items)
        v = purpose.split(":")[1]
        out = dict(apex=apex, brightline=bright, cobalt=lambda: cobalt(silent_om))[v.split("-")[1].lower()]()
        if tamper and v == "V-APEX":
            tamper(out)
        return out
    return fn
