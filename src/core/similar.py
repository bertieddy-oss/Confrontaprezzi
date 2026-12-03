"""Articoli simili: prodotti diversi, stessa categoria, prezzo vicino al più conveniente."""

import re

STOP = {"di", "da", "il", "la", "lo", "le", "gli", "con", "per", "e", "in", "the", "and", "with", "for"}
COLORS = {
    "nero", "nera", "bianco", "bianca", "grigio", "grigia", "blu", "rosso", "rossa", "verde", "oro",
    "argento", "rosa", "black", "white", "grey", "gray", "silver", "gold", "blue", "red", "green", "pink",
}


def tokens(text: str) -> list[str]:
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    seen, out = set(), []
    for t in text.split():
        if t not in STOP and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def broaden(query: str) -> str:
    """Toglie modello, capacità e colore: 'iPhone 16 128GB nero' -> 'iphone'."""
    keep = [t for t in tokens(query) if not re.search(r"\d", t) and t not in COLORS]
    return " ".join(keep) or query


def similarity(a: str, b: str) -> float:
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def is_same_product(title: str, query: str) -> bool:
    qt, tt = tokens(query), set(tokens(title))
    model = [t for t in qt if re.search(r"\d", t)]
    if model and all(t in tt for t in model) and len(set(qt) & tt) >= len(qt) - 1:
        return True
    return similarity(title, query) >= 0.75


def pick(offers: list[dict], query: str, best_title: str, target: float, tolerance: float = 0.25, limit: int = 12) -> list[dict]:
    lo, hi = target * (1 - tolerance), target * (1 + tolerance)
    groups: dict[str, dict] = {}

    for o in offers:
        total = round(o["price"] + (o.get("shipping") or 0), 2)
        if not (lo <= total <= hi) or not o.get("title"):
            continue
        if is_same_product(o["title"], query) or similarity(o["title"], best_title) >= 0.8:
            continue
        key = " ".join([t for t in tokens(o["title"]) if t not in COLORS][:6])
        stores = groups[key]["stores"] if key in groups else set()
        stores.add(o["store"])
        if key not in groups or total < groups[key]["total"]:
            groups[key] = {**o, "total": total}
        groups[key]["stores"] = stores

    items = []
    for g in groups.values():
        g = dict(g)
        g["store_count"] = len(g.pop("stores"))
        g["diff"] = round(g["total"] - target, 2)
        g["diff_pct"] = round(100 * (g["total"] - target) / target, 1)
        items.append(g)
    items.sort(key=lambda g: (abs(g["diff"]), -(g.get("rating") or 0)))
    return items[:limit]
