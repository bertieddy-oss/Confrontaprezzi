"""Mette insieme fonti, classifica, storico e articoli simili."""

from . import demo, ranking, relevance, similar, sources
from .store import Store, normalize


class PriceService:
    def __init__(self, store: Store):
        self.store = store
        self._ebay: sources.Ebay | None = None

    # ---------- impostazioni ----------
    @property
    def serpapi_key(self) -> str:
        return self.store.get("serpapi_key").strip()

    @property
    def months(self) -> int:
        return int(self.store.get("history_months", "6") or 6)

    @property
    def is_demo(self) -> bool:
        return not self.serpapi_key

    def _ebay_client(self) -> sources.Ebay | None:
        cid, sec = self.store.get("ebay_client_id").strip(), self.store.get("ebay_client_secret").strip()
        if not (cid and sec):
            return None
        if not self._ebay or self._ebay.client_id != cid or self._ebay.client_secret != sec:
            self._ebay = sources.Ebay(cid, sec)
        return self._ebay

    # ---------- ricerche ----------
    def _shopping(self, query: str) -> list[dict]:
        return self.store.cached(
            "gs|" + normalize(query),
            lambda: sources.serpapi_shopping(self.serpapi_key, query),
        )

    def collect(self, query: str, warnings: list[str]) -> list[dict]:
        if self.is_demo:
            return demo.offers(query)
        offers = list(self._shopping(query))
        ebay = self._ebay_client()
        if ebay:
            try:
                offers += self.store.cached("eb|" + normalize(query), lambda: ebay.search(query))
            except Exception as e:
                warnings.append(f"eBay non disponibile: {e}")
        kept, _, _ = relevance.filter_offers(offers, query)
        self.store.record(query, ranking.build(kept))
        return offers

    def search(self, query: str, strict: bool = True) -> dict:
        warnings: list[str] = []
        offers = self.collect(query, warnings)
        if strict:
            kept, dropped, mode = relevance.filter_offers(offers, query)
        else:
            kept, dropped, mode = offers, 0, "off"
        rank = ranking.build(kept)
        months = self.months

        amazon = None
        if self.is_demo and rank:
            amazon = demo.amazon_history(min(o["total"] for o in rank), months)
        elif self.store.get("keepa_key").strip():
            try:
                amazon = self.store.cached(
                    f"kp|{months}|" + normalize(query),
                    lambda: sources.keepa_history(self.store.get("keepa_key").strip(), query, months),
                    ttl=24 * 3600,
                )
            except Exception as e:
                warnings.append(f"Keepa non disponibile: {e}")

        local = demo.local_history(rank, months) if self.is_demo else self.store.series(query, months)

        totals = [o["total"] for o in rank]
        summary = None
        if totals:
            best = min(rank, key=lambda o: o["total"])
            summary = {
                "stores": len(rank),
                "min": min(totals),
                "max": max(totals),
                "avg": round(sum(totals) / len(totals), 2),
                "saving": round(max(totals) - min(totals), 2),
                "best_store": best["store"],
            }
        return {
            "query": query,
            "demo": self.is_demo,
            "warnings": warnings,
            "filter": {"mode": mode, "kept": len(kept), "dropped": dropped, "total": len(offers)},
            "summary": summary,
            "ranking": rank,
            "history": {"months": months, "amazon": amazon, "stores": local},
        }

    def similar(self, query: str, tolerance: float = 0.25) -> dict:
        main = demo.offers(query) if self.is_demo else self._shopping(query)
        rank = ranking.build(relevance.filter_offers(main, query)[0])
        if not rank:
            return {"query": query, "items": []}
        best = min(rank, key=lambda o: o["total"])
        broad = similar.broaden(query)

        if self.is_demo:
            pool = demo.similar_pool(query, best["total"])
        else:
            pool = list(main)
            if normalize(broad) != normalize(query):
                pool += self._shopping(broad)

        return {
            "query": query,
            "broad": broad,
            "target": best["total"],
            "best": {"store": best["store"], "title": best["title"]},
            "range": (round(best["total"] * (1 - tolerance), 2), round(best["total"] * (1 + tolerance), 2)),
            "items": similar.pick(pool, query, best["title"], best["total"], tolerance),
        }
