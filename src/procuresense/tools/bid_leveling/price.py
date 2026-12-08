"""Price leveling: plain code, no LLM (guide 7.1 step 7). Never fills a gap with a made-up number."""
from statistics import median


def level_prices(vendors, base, priced, status, required):
    """
    vendors: [vendor_id]; base: {v: (amount|None, currency, Source|None)}
    priced: {v: {item_id: (amount, Source)}}; status: {(v,item): str}; required: [item_id]
    returns (price_table list, flags list)
    """
    table, flags = [], []
    for v in vendors:
        amount, cur, bsrc = base.get(v, (None, "USD", None))
        adders, gaps = [], []
        for item in required:
            if status.get((v, item), "not_mentioned") == "included":
                continue
            if item in priced.get(v, {}):
                amt, src = priced[v][item]
                adders.append(dict(scope_item_id=item, amount=amt, basis="priced_by_vendor_in_own_bid",
                                   reference_vendor_id=v, sources=[src]))
                continue
            others = [(o, priced[o][item]) for o in vendors if o != v and item in priced.get(o, {})]
            if others:
                if len(others) < 2:
                    flags.append(dict(vendor_id=v, scope_item_id=item,
                                      reason="leveled price depends on fewer than two other bids",
                                      what_to_check=f"Get a firm price for {item} from {v}"))
                adders.append(dict(scope_item_id=item, amount=float(median(a for _, (a, _) in others)),
                                   basis="priced_in_other_bid", reference_vendor_id=",".join(o for o, _ in others),
                                   sources=[s for _, (_, s) in others]))
            else:
                gaps.append(item)
        leveled = None if amount is None else amount + sum(a["amount"] for a in adders)
        table.append(dict(vendor_id=v, currency=cur, base_price=amount,
                          base_price_source=bsrc, adders=adders, leveled_price=leveled,
                          unpriced_gaps=gaps, price_comparable=(amount is not None and not gaps)))
    return table, flags
