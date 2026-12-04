"""Filtro di pertinenza: tiene solo le offerte che corrispondono alle caratteristiche cercate.

Le caratteristiche tecniche vengono riconosciute anche se scritte in modi diversi:
  2K = QHD = WQHD = 1440p = 2560x1440      27" = 27'' = 27 pollici = 27 inch
  240 Hz = 240hz                            1 TB = 1tb    QD-OLED / WOLED = OLED
"""

import re

# (espressione, sostituzione): portano tutto a una forma unica
_SYNONYMS = [
    (r"[“”″]|''", '"'),
    (r"(\d{2,3})\s*hz\b", r" \1hz "),
    (r"\b(?:2k|w?qhd|1440p|2560\s*x\s*1440)\b", " qhd "),
    (r"\b(?:4k|uhd|2160p|3840\s*x\s*2160)\b", " uhd "),
    (r"\b(?:fhd|full\s*hd|1080p|1920\s*x\s*1080)\b", " fhd "),
    (r"\b(?:5k|5120\s*x\s*2880)\b", " 5k "),
    (r"\b(\d+)\s*(gb|tb|mah|w)\b", r" \1\2 "),
    (r"\bqd[\s-]?oled\b|\bw-?oled\b", " oled "),
    (r"\bmini[\s-]?led\b", " miniled "),
]

_STOP = {"di", "da", "il", "la", "lo", "le", "gli", "con", "per", "e", "in", "un", "una", "the", "and", "with", "for", "a"}

# parole tecniche: pesano il doppio come i numeri
_TECH = {"oled", "qled", "miniled", "ips", "va", "tn", "qhd", "uhd", "fhd", "5k", "curvo", "curved",
         "wifi", "bluetooth", "5g", "nvme", "ssd", "hdd", "ddr4", "ddr5", "usb", "hdmi", "anc"}

# famiglie di caratteristiche che si escludono a vicenda (27in contro 32in, 240hz contro 144hz…)
_FAMILIES = [
    re.compile(r"^\d{2,3}in$"),
    re.compile(r"^\d{2,3}hz$"),
    re.compile(r"^(?:qhd|uhd|fhd|5k)$"),
    re.compile(r"^\d+(?:gb|tb)$"),
]


_INCH = re.compile(r"(\d{2,3}(?:[.,]\d)?)\s*(?:\"|pollici|inch(?:es)?|-inch|zoll)")


def _inches(m: re.Match) -> str:
    # 26,5" e 27" sono la stessa classe di schermo: arrotonda
    return f" {round(float(m.group(1).replace(',', '.')) + 0.01)}in "


def normalize(text: str) -> str:
    t = (text or "").lower()
    t = re.sub(r"[“”″]|''", '"', t)
    t = _INCH.sub(_inches, t)
    for pat, rep in _SYNONYMS:
        t = re.sub(pat, rep, t)
    return t


def tokens(text: str) -> list[str]:
    seen, out = set(), []
    for tok in re.split(r"[^\w]+", normalize(text)):
        if tok and tok not in _STOP and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _weight(tok: str) -> int:
    return 2 if tok in _TECH or re.search(r"\d", tok) else 1


def score(title: str, query: str) -> float:
    """0..1 = quanta parte della ricerca (pesata) si trova nel titolo. 0 se c'è una caratteristica in conflitto."""
    q = tokens(query)
    t = set(tokens(title))
    if not q:
        return 1.0

    for fam in _FAMILIES:
        wanted = {x for x in q if fam.match(x)}
        found = {x for x in t if fam.match(x)}
        if wanted and found and not (wanted & found):
            return 0.0  # es. cercavi 27" e questo è 32"

    total = sum(_weight(x) for x in q)
    got = sum(_weight(x) for x in q if x in t)
    return got / total


def filter_offers(offers: list[dict], query: str, strict: float = 0.75, relaxed: float = 0.5, min_results: int = 3):
    """Restituisce (offerte_tenute, scartate, modo) con modo = 'esatto' | 'allargato' | 'tutto'."""
    scored = [(score(o.get("title", ""), query), o) for o in offers]
    for threshold, mode in ((strict, "esatto"), (relaxed, "allargato")):
        kept = [{**o, "match": round(s, 2)} for s, o in scored if s >= threshold]
        if len(kept) >= min_results or (mode == "allargato" and kept):
            return kept, len(offers) - len(kept), mode
    return [{**o, "match": round(s, 2)} for s, o in scored], 0, "tutto"
