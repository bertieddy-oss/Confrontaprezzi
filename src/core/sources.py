"""Fonti dei prezzi: Google Shopping (SerpAPI), eBay Browse API, Keepa (storico Amazon.it)."""

import base64
import time

from . import price as P
from .net import get_json, post_form


def serpapi_shopping(api_key: str, query: str, gl: str = "it", hl: str = "it", num: int = 40) -> list[dict]:
    data = get_json(
        "https://serpapi.com/search.json",
        {
            "engine": "google_shopping",
            "q": query,
            "gl": gl,
            "hl": hl,
            "google_domain": f"google.{gl}",
            "num": num,
            "api_key": api_key,
        },
    )
    results = (data.get("shopping_results") or []) + (data.get("inline_shopping_results") or [])
    offers = []
    for r in results:
        price = r.get("extracted_price") or P.parse(r.get("price", ""))
        if not price or price <= 0:
            continue
        ext = r.get("extensions") or [""]
        offers.append(
            {
                "source": "google",
                "store": (r.get("source") or "Sconosciuto").strip(),
                "title": r.get("title", ""),
                "price": float(price),
                "old_price": float(r["extracted_old_price"]) if r.get("extracted_old_price") else None,
                "shipping": P.parse_shipping(r.get("delivery") or ext[0]),
                "rating": float(r["rating"]) if r.get("rating") else None,
                "reviews": int(r["reviews"]) if r.get("reviews") else None,
                "link": r.get("link") or r.get("product_link"),
                "thumbnail": r.get("thumbnail"),
            }
        )
    return offers


class Ebay:
    """eBay Italia. Il token OAuth viene tenuto in memoria finché è valido."""

    def __init__(self, client_id: str, client_secret: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self._token: str | None = None
        self._expires = 0.0

    def _get_token(self) -> str:
        if self._token and self._expires > time.time() + 60:
            return self._token
        auth = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        data = post_form(
            "https://api.ebay.com/identity/v1/oauth2/token",
            {"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
            {"Authorization": f"Basic {auth}"},
        )
        self._token = data["access_token"]
        self._expires = time.time() + int(data.get("expires_in", 7200))
        return self._token

    def search(self, query: str, limit: int = 15) -> list[dict]:
        data = get_json(
            "https://api.ebay.com/buy/browse/v1/item_summary/search",
            {
                "q": query,
                "limit": limit,
                "filter": "conditionIds:{1000},buyingOptions:{FIXED_PRICE}",
                "sort": "price",
            },
            {"Authorization": f"Bearer {self._get_token()}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT"},
        )
        offers = []
        for it in data.get("itemSummaries") or []:
            price = float((it.get("price") or {}).get("value") or 0)
            if price <= 0:
                continue
            ship = (((it.get("shippingOptions") or [{}])[0]).get("shippingCost") or {}).get("value")
            seller = it.get("seller") or {}
            offers.append(
                {
                    "source": "ebay",
                    "store": "eBay",
                    "title": it.get("title", ""),
                    "price": price,
                    "old_price": None,
                    "shipping": float(ship) if ship is not None else None,
                    "rating": round(float(seller["feedbackPercentage"]) / 20, 1) if seller.get("feedbackPercentage") else None,
                    "reviews": int(seller["feedbackScore"]) if seller.get("feedbackScore") else None,
                    "link": it.get("itemWebUrl"),
                    "thumbnail": (it.get("image") or {}).get("imageUrl"),
                }
            )
        return offers


def keepa_history(api_key: str, query: str, months: int) -> dict | None:
    """Storico Amazon.it (domain 8). Restituisce {'asin','title','points':[{'t','p'}]}."""
    found = get_json(
        "https://api.keepa.com/search",
        {"key": api_key, "domain": 8, "type": "product", "term": query},
        timeout=40,
    )
    asin = (found.get("asinList") or [None])[0] or ((found.get("products") or [{}])[0]).get("asin")
    if not asin:
        return None

    data = get_json(
        "https://api.keepa.com/product",
        {"key": api_key, "domain": 8, "asin": asin, "history": 1, "days": months * 31},
        timeout=40,
    )
    prod = (data.get("products") or [None])[0]
    if not prod:
        return None

    csv = prod.get("csv") or []
    series = csv[0] if csv and csv[0] and sum(1 for v in csv[0][1::2] if v > 0) >= 2 else (csv[1] if len(csv) > 1 else None)
    series = series or []

    start = time.time() - months * 31 * 86400
    points = []
    for i in range(0, len(series) - 1, 2):
        t = (series[i] + 21564000) * 60  # minuti Keepa -> Unix
        p = series[i + 1]
        if p > 0 and t >= start:
            points.append({"t": t, "p": p / 100})
    return {"asin": asin, "title": prod.get("title", ""), "points": points}
