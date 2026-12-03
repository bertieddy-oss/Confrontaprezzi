"""Dati di esempio quando non è impostata la chiave SerpAPI."""

import math
import time
import urllib.parse
import zlib

from .similar import tokens


def _link(q: str) -> str:
    return "https://www.google.it/search?tbm=shop&q=" + urllib.parse.quote_plus(q)


def offers(q: str) -> list[dict]:
    base = 100 + zlib.crc32(q.encode()) % 700
    stores = [
        ("Amazon.it", 0.97, 0.0, 4.6, 12450),
        ("MediaWorld", 1.02, 0.0, 4.3, 3200),
        ("Unieuro", 0.99, 4.9, 4.2, 2100),
        ("eBay", 0.91, 6.9, 4.7, 54000),
        ("ePrice", 0.95, 9.9, 3.9, 640),
        ("Euronics", 1.05, 0.0, 4.1, 980),
        ("Trony", 1.04, 5.0, None, None),
        ("Yeppon", 0.93, 7.5, 4.0, 410),
    ]
    return [
        {
            "source": "demo", "store": s, "title": q.capitalize(), "price": round(base * k, 2),
            "old_price": round(base * 1.15, 2), "shipping": ship, "rating": r, "reviews": rev,
            "link": _link(f"{q} {s}"), "thumbnail": None,
        }
        for s, k, ship, r, rev in stores
    ]


def similar_pool(q: str, target: float) -> list[dict]:
    brand = (tokens(q) or ["marca"])[0].capitalize()
    models = [
        (f"{brand} Modello Plus (versione precedente)", 0.88, "Amazon.it", 4.5, 8200),
        ("Concorrente Alfa Pro", 0.95, "MediaWorld", 4.4, 1900),
        ("Concorrente Beta X2", 1.08, "Unieuro", 4.2, 760),
        (f"{brand} Edizione Lite", 0.79, "eBay", 4.1, 2300),
        ("Concorrente Gamma Max", 1.18, "Euronics", 4.6, 3100),
        ("Concorrente Delta One", 1.02, "ePrice", 3.8, 210),
        ("Prodotto fuori fascia", 1.6, "Amazon.it", 4.9, 9000),
    ]
    return [
        {
            "source": "demo", "store": s, "title": t, "price": round(target * k, 2), "old_price": None,
            "shipping": 0.0, "rating": r, "reviews": rev, "link": _link(t), "thumbnail": None,
        }
        for t, k, s, r, rev in models
    ]


def amazon_history(best_total: float, months: int) -> dict:
    pts, days = [], months * 30
    for d in range(days, -1, -3):
        wave = math.sin(d / 17) * 0.06 + (d / days) * 0.12
        promo = -0.12 if 40 < d < 47 else 0  # finto Black Friday
        pts.append({"t": time.time() - d * 86400, "p": round(best_total * (1 + wave + promo), 2)})
    return {"asin": "DEMO", "title": "Esempio", "points": pts}


def local_history(ranking: list[dict], months: int) -> dict:
    out = {}
    for i, o in enumerate(ranking[:4]):
        out[o["store"]] = [
            {"t": time.time() - d * 86400, "p": round(o["total"] * (1 + math.sin((d + i * 11) / 23) * 0.05 + d / 2500), 2)}
            for d in range(months * 30, -1, -7)
        ]
    return out
