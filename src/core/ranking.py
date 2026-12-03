"""Classifica di convenienza: punteggio 0-100 su prezzo totale, valutazione e n. recensioni."""

import math

WEIGHTS = {"price": 0.70, "rating": 0.20, "reviews": 0.10}


def build(offers: list[dict], weights: dict = WEIGHTS) -> list[dict]:
    # 1) migliore offerta per store (prezzo + spedizione)
    by_store: dict[str, dict] = {}
    for o in offers:
        o = {**o, "total": round(o["price"] + (o.get("shipping") or 0), 2)}
        key = o["store"].lower()
        if key not in by_store or o["total"] < by_store[key]["total"]:
            by_store[key] = o
    items = list(by_store.values())
    if not items:
        return []

    # 2) scarta accessori/ricambi: sotto il 35% della mediana
    totals = sorted(o["total"] for o in items)
    median = totals[len(totals) // 2]
    items = [o for o in items if o["total"] >= median * 0.35]

    # 3) punteggio
    lo = min(o["total"] for o in items)
    hi = max(o["total"] for o in items)
    max_rev = math.log1p(max((o.get("reviews") or 0) for o in items))

    for o in items:
        s_price = 1 - (o["total"] - lo) / (hi - lo) if hi > lo else 1
        s_rating = o["rating"] / 5 if o.get("rating") is not None else 0.6  # neutro se manca
        s_rev = math.log1p(o.get("reviews") or 0) / max_rev if max_rev > 0 else 0.5
        o["score"] = round(100 * (weights["price"] * s_price + weights["rating"] * s_rating + weights["reviews"] * s_rev), 1)
        o["diff_from_best"] = round(o["total"] - lo, 2)

    items.sort(key=lambda o: (-o["score"], o["total"]))
    for i, o in enumerate(items, 1):
        o["rank"] = i
    return items
