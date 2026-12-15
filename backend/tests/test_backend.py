import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

os.environ["HISTORY_DB"] = ":memory:"
from app import main  # noqa: E402
from app.history import PriceHistory  # noqa: E402
from app.landed import landed_price_ch  # noqa: E402
from app.normalize import parse_amount, parse_shipping, suggest_query  # noqa: E402


def test_domestic_chf():
    l = landed_price_ch(799.0, "CHF", 0.0, None)
    assert l.total_chf == 799.0 and not l.is_estimate


def test_plugin_worked_example():
    # market-switzerland.md: EUR 300 + EUR 10 shipping, rate 0.94, from DE
    l = landed_price_ch(300, "EUR", 10, 0.94, origin_country="DE")
    assert l.item_chf == 282.0 and l.shipping_chf == 9.4
    assert l.import_vat_chf == 23.6          # 8.1% of 291.40
    assert l.clearance_fee_chf == 21.46      # 13 + 3% of 282
    assert l.total_chf == 336.46 and l.is_estimate


def test_vat_under_5_chf_not_levied():
    l = landed_price_ch(50, "EUR", 5, 1.0, origin_country="DE")
    assert l.import_vat_chf == 0 and l.clearance_fee_chf == 0 and l.total_chf == 55


def test_missing_shipping_and_fx():
    assert landed_price_ch(100, "CHF", None, None).total_chf is None
    assert landed_price_ch(100, "EUR", 0, None).total_chf is None


@pytest.mark.parametrize("s,v", [("CHF 1’299.00", 1299.0), ("1.299,00 €", 1299.0),
                                 ("9,90", 9.9), ("$1,299.00", 1299.0)])
def test_parse_amount(s, v):
    assert parse_amount(s) == v


def test_parse_shipping():
    assert parse_shipping("Kostenloser Versand") == 0.0
    assert parse_shipping("+CHF 9.90 Versand") == 9.9
    assert parse_shipping(None) is None


def test_history_verdict():
    h = PriceHistory(":memory:")
    today = date(2026, 12, 14)
    assert h.verdict("k", 100, today)["verdict"] == "no_history"
    for i, p in enumerate([110, 105, 100, 108, 112, 109, 111]):
        h.record("k", p, today - timedelta(days=i + 1))
    assert h.verdict("k", 99, today)["verdict"] == "genuine_low"
    assert h.verdict("k", 104, today)["verdict"] == "good"
    assert h.verdict("k", 115, today)["verdict"] == "normal"


def test_suggest_query():
    m = [{"title": "Apple AirPods Pro 2 USB-C", "exact_match": True},
         {"title": "AirPods Pro 2 Apple weiss"}, {"title": "Apple AirPods Pro (2. Gen)"}]
    assert suggest_query(m) == "Apple AirPods Pro 2"


FAKE_SHOP = {"shopping_results": [
    {"title": "X", "source": "DE shop", "price": "€700.00", "extracted_price": 700,
     "delivery": "Free delivery", "product_link": "https://e/1"},
    {"title": "X", "source": "Digitec", "price": "CHF 749.00", "extracted_price": 749,
     "delivery": "Kostenloser Versand", "product_link": "https://e/2"},
    {"title": "X", "source": "Brack", "price": "CHF 739.00", "extracted_price": 739,
     "product_link": "https://e/3"},
]}


def test_search_endpoint():
    main._search_cache.clear()
    main.app.state.serp = lambda p: FAKE_SHOP
    main.app.state.fx = lambda c: {"rate": 0.94, "date": "2026-12-12", "source": "test"}
    r = TestClient(main.app).get("/search", params={"q": "X"}).json()
    # one price per offer, sorted ascending; unknown shipping -> shelf price + marker
    prices = [o["price_chf"] for o in r["offers"]]
    assert prices == sorted(prices)
    assert r["best"]["shop"] == "Brack" and r["best"]["plus_shipping"] is True
    de = next(o for o in r["offers"] if o["shop"] == "DE shop")
    assert de["foreign"] and de["landed"]["is_estimate"] and de["landed"]["import_vat_chf"] > 0
    assert r["deal"]["verdict"] == "no_history"


AIRPODS = {"shopping_results": [
    {"title": "Apple AirPods Pro 3", "source": "Digitec", "price": "CHF 249.00", "extracted_price": 249,
     "delivery": "Kostenloser Versand", "product_link": "https://e/1"},
    {"title": "Apple AirPods Pro (3. Generation) mit MagSafe Case", "source": "Brack", "price": "CHF 239.00",
     "extracted_price": 239, "product_link": "https://e/2"},
    {"title": "Apple AirPods Pro 3", "source": "Brack", "price": "CHF 255.00", "extracted_price": 255,
     "product_link": "https://e/2b"},
    {"title": "Apple AirPods Pro 3 Interdiscount", "source": "Interdiscount", "price": "CHF 259.00",
     "extracted_price": 259, "delivery": "Gratis Lieferung", "product_link": "https://e/3"},
    {"title": "Hülle für AirPods Pro 3 Silikon", "source": "Case Shop", "price": "CHF 15.34",
     "extracted_price": 15.34, "product_link": "https://e/4"},
    {"title": "AirPods Pro 3 Schutzcase", "source": "Case Shop 2", "price": "CHF 12.00",
     "extracted_price": 12, "product_link": "https://e/5"},
    {"title": "Apple AirPods Pro 2 USB-C", "source": "Galaxus", "price": "CHF 199.00", "extracted_price": 199,
     "delivery": "Kostenloser Versand", "product_link": "https://e/6"},
    {"title": "Apple AirPods Pro 3 + Hülle Bundle", "source": "Bundle Shop", "price": "CHF 279.00",
     "extracted_price": 279, "product_link": "https://e/7"},
    {"title": "AirPods Pro 3 Ersatz Ohrpolster 4 Paar", "source": "Parts", "price": "CHF 9.90",
     "extracted_price": 9.9, "product_link": "https://e/8"},
    {"title": "Apple AirPods Pro 3 Ladecase", "source": "Ad", "price": "CHF 5.00", "extracted_price": 5,
     "product_link": "https://e/9"},
]}


def test_airpods_pro_3_only_the_product():
    main._search_cache.clear()
    main.app.state.serp = lambda p: AIRPODS
    r = TestClient(main.app).get("/search", params={"q": "Airpods pro 3"}).json()
    shops = [o["shop"] for o in r["offers"]]
    assert shops == ["Brack", "Digitec", "Interdiscount"]     # no cases, no Pro 2, one row per shop
    assert r["best"]["shop"] == "Brack" and r["best"]["price_chf"] == 239.0
    assert r["product"]["title"].startswith("Apple AirPods Pro")
    assert r["hidden_accessories"] == 6


def test_title_matching_generations_and_variants():
    from app.relevance import title_matches
    assert title_matches("Apple AirPods Pro 3", "airpods pro 3")
    assert not title_matches("Apple AirPods Pro 2", "airpods pro 3")
    assert not title_matches("Apple iPhone 16e 128GB", "iPhone 16 128GB")
    assert title_matches("Apple iPhone 16 128 GB Schwarz", "iPhone 16 128GB nero")
    assert title_matches("Sony WH-1000XM5", "sony wh 1000xm5")


def test_notes_are_italian():
    l = landed_price_ch(100, "EUR", None, 0.94, origin_country="DE")
    assert all("not " not in n.lower() for n in l.notes)


def test_lens_endpoint(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://api.example")
    seen = {}

    def fake(p):
        seen.update(p)
        return {"visual_matches": [{"title": "Sony WH-1000XM5 Black", "link": "u",
                                    "exact_matches": True},
                                   {"title": "Sony WH-1000XM5 Kopfhörer"}]}
    main.app.state.serp = fake
    r = TestClient(main.app).post("/lens", files={"image": ("a.jpg", b"\xff\xd8x", "image/jpeg")}).json()
    assert seen["engine"] == "google_lens" and seen["url"].startswith("https://api.example/img/")
    assert r["suggested_query"] == "Sony WH-1000XM5"
    assert main._images == {}


def test_suggest_queries_ignores_shops_and_listicles():
    from app.normalize import suggest_queries
    ms = [{"title": "Best Headphones 2026: Top 10 tested", "source": ""},
          {"title": "Sony WH-1000XM5 Black - Galaxus", "source": "Galaxus"},
          {"title": "Sony WH-1000XM4 Silver", "source": ""},
          {"title": "Sony WH-1000XM5 bei Amazon.de", "source": "Amazon.de"}]
    s = suggest_queries(ms)
    assert s[0] == "Sony WH-1000XM5" and "Galaxus" not in " ".join(s)


def test_accessory_filter_and_cache_and_limit(monkeypatch):
    from app.normalize import looks_like_accessory
    assert looks_like_accessory("Hülle für iPhone 16", "iPhone 16")
    assert not looks_like_accessory("Hülle für iPhone 16", "iphone 16 hülle")
    assert not looks_like_accessory("Apple iPhone 16 128GB", "iPhone 16")
    calls = []
    raw = {"shopping_results": [
        {"title": "iPhone 16 Case", "source": "A", "price": "CHF 9", "extracted_price": 9, "delivery": "free"},
        {"title": "iPhone 16 128GB", "source": "B", "price": "CHF 700", "extracted_price": 700, "delivery": "free"}]}
    main.app.state.serp = lambda p: (calls.append(p), raw)[1]
    main._search_cache.clear()
    c = TestClient(main.app)
    r = c.get("/search", params={"q": "iPhone 16"}).json()
    assert [o["shop"] for o in r["offers"]] == ["B"] and r["hidden_accessories"] == 1
    c.get("/search", params={"q": "iphone 16"})
    assert len(calls) == 1                          # second call served from cache
    r2 = c.get("/search", params={"q": "iPhone 16", "accessories": "true"}).json()
    assert len(r2["offers"]) == 2


def test_daily_limit(monkeypatch):
    monkeypatch.setenv("SERPAPI_KEY", "k")
    monkeypatch.setattr(main, "SERP_DAILY_LIMIT", 1)
    main._serp_usage.clear()
    class R:
        def raise_for_status(self): pass
        def json(self): return {}
    monkeypatch.setattr(main.httpx, "get", lambda *a, **k: R())
    assert main.serp_call({"engine": "google_shopping", "q": "x"}) == {}
    with pytest.raises(main.HTTPException) as e:
        main.serp_call({"engine": "google_shopping", "q": "y"})
    assert e.value.status_code == 429
