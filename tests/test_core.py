"""Test della logica (senza interfaccia). Esegui: python -m pytest tests  oppure  python tests/test_core.py"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from core import price, ranking, relevance, similar  # noqa: E402
from core.service import PriceService  # noqa: E402
from core.store import Store  # noqa: E402


def test_price_parse():
    assert price.parse("1.299,00 €") == 1299.0
    assert price.parse("€ 49,90") == 49.9
    assert price.parse_shipping("Spedizione gratuita") == 0.0
    assert price.parse_shipping("+ 4,99 € di spedizione") == 4.99
    assert price.parse_shipping("") is None


def test_ranking_cheapest_wins_and_accessories_dropped():
    offers = [
        {"store": "A", "title": "x", "price": 100, "shipping": 0, "rating": 4.5, "reviews": 100},
        {"store": "B", "title": "x", "price": 130, "shipping": 0, "rating": 4.5, "reviews": 100},
        {"store": "C", "title": "cover", "price": 9, "shipping": 0, "rating": 5, "reviews": 9999},
    ]
    r = ranking.build(offers)
    assert [o["store"] for o in r] == ["A", "B"]
    assert r[0]["rank"] == 1 and r[1]["diff_from_best"] == 30


def test_similar():
    assert similar.broaden("iPhone 16 128GB nero") == "iphone"
    offers = [
        {"title": "Apple iPhone 16 128GB Nero", "price": 800, "shipping": 0, "store": "A", "rating": 4.5},
        {"title": "Apple iPhone 15 128GB", "price": 720, "shipping": 0, "store": "B", "rating": 4.6},
        {"title": "Samsung Galaxy S25 256GB", "price": 790, "shipping": 0, "store": "C", "rating": 4.4},
        {"title": "Samsung Galaxy S25 256GB blu", "price": 780, "shipping": 5, "store": "D", "rating": None},
        {"title": "Cover iPhone 16", "price": 15, "shipping": 0, "store": "E", "rating": 4},
    ]
    items = similar.pick(offers, "iPhone 16 128GB nero", "Apple iPhone 16 128GB Nero", 800)
    titles = [i["title"] for i in items]
    assert len(items) == 2
    assert "Apple iPhone 15 128GB" in titles
    assert next(i for i in items if "Galaxy" in i["title"])["store_count"] == 2


def test_service_demo_and_history():
    with tempfile.TemporaryDirectory() as d:
        store = Store(os.path.join(d, "t.db"))
        svc = PriceService(store)
        res = svc.search("Dyson V15 Detect")
        assert res["demo"] and res["summary"]["stores"] == 8
        assert res["history"]["amazon"]["points"]
        sim = svc.similar("Dyson V15 Detect", 0.25)
        assert sim["items"] and all(sim["range"][0] <= i["total"] <= sim["range"][1] for i in sim["items"])

        store.record("Test", ranking.build(res["ranking"]))
        assert store.tracked() == ["Test"]
        assert len(store.series("test", 6)) == 8
        store.set("serpapi_key", "abc")
        assert not svc.is_demo


def test_relevance_monitor():
    q = 'monitor oled 2k 27" 240hz'
    ok = [
        'LG UltraGear Monitor Gaming OLED 27" QHD 2560x1440 240Hz',
        "MSI MAG 271QPX QD-OLED 26,5 pollici WQHD 240 Hz",
        "Monitor 27'' OLED 1440p 240hz",
    ]
    ko = [
        "Samsung Odyssey OLED G6 27 pollici 1440p 360Hz",  # Hz diversi
        "ASUS Monitor 27 IPS Full HD 240 Hz",              # non OLED, FHD
        "Monitor OLED 32 pollici 4K 240Hz",                # 32" e 4K
        "Supporto monitor 27 pollici",                     # accessorio
    ]
    assert all(relevance.score(t, q) >= 0.75 for t in ok)
    assert all(relevance.score(t, q) < 0.75 for t in ko)


def test_relevance_filter_relaxes_when_few():
    offers = [{"title": "Monitor OLED 27 pollici QHD", "price": 500, "store": "A"}]
    kept, dropped, mode = relevance.filter_offers(offers, 'monitor oled 2k 27" 240hz')
    assert mode == "allargato" and len(kept) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
