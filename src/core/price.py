"""Lettura di prezzi e spedizioni scritti in formato italiano."""

import re

_NUM = re.compile(r"\d[\d.,\s]*")


def parse(text: str) -> float | None:
    """'1.299,00 €' -> 1299.0 ; '€ 49,90' -> 49.9"""
    m = _NUM.search(text or "")
    if not m:
        return None
    n = re.sub(r"\s+", "", m.group(0)).rstrip(".,")
    if re.search(r",\d{1,2}$", n):  # formato italiano
        n = n.replace(".", "").replace(",", ".")
    else:
        n = n.replace(",", "")
    try:
        return float(n)
    except ValueError:
        return None


def parse_shipping(text: str) -> float | None:
    """0 se gratuita, None se sconosciuta."""
    t = (text or "").lower()
    if not t:
        return None
    if any(w in t for w in ("gratis", "gratuita", "free")):
        return 0.0
    if any(w in t for w in ("spedizion", "consegna", "shipping")):
        return parse(t)
    return None
