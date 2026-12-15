"""Deal Finder backend: keeps the SerpApi key off the phone, normalises
results, computes Swiss landed prices and keeps its own price history.

Endpoints
  GET  /search?q=...        price comparison (Google Shopping, CH)
  POST /lens                photo -> visual matches (Google Lens, CH)
  GET  /img/{token}         short-lived image URL that Google Lens fetches
  GET  /health
"""
from __future__ import annotations

import os
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Callable

import httpx
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile

from .demo import demo_lens, demo_shopping
from .history import PriceHistory
from .landed import landed_price_ch
from .normalize import lens_matches, shopping_offers, suggest_queries
from .relevance import filter_offers

SERPAPI_URL = "https://serpapi.com/search.json"
FX_URL = os.getenv("FX_URL", "https://api.frankfurter.dev/v2/rate/{base}/CHF")  # ECB-based reference rates
IMG_TTL_S = 600
SEARCH_CACHE_TTL_S = 600
# Protects the SerpApi quota (free plan: 250 searches/month) when the public URL leaks.
SERP_DAILY_LIMIT = int(os.getenv("SERP_DAILY_LIMIT", "40"))
MAX_IMG_BYTES = 8 * 1024 * 1024

app = FastAPI(title="Deal Finder API", version="0.1.0")
app.state.history = PriceHistory(os.getenv("HISTORY_DB", "price_history.sqlite3"))
_images: dict[str, tuple[bytes, str, float]] = {}
_fx_cache: dict[str, tuple[float, dict]] = {}
_search_cache: dict[tuple[str, str], tuple[float, dict]] = {}
_serp_usage: dict[str, int] = {}   # ISO day -> SerpApi calls made (in memory)


def check_token(x_app_token: str | None = Header(default=None)) -> None:
    expected = os.getenv("APP_TOKEN")
    if expected and x_app_token != expected:
        raise HTTPException(401, "bad app token")


def serp_call(params: dict) -> dict:
    key = os.getenv("SERPAPI_KEY")
    if not key:  # demo mode: fictional sample data, flagged in the response
        return demo_lens() if params.get("engine") == "google_lens" else demo_shopping(params.get("q", ""))
    day = datetime.now(timezone.utc).date().isoformat()
    if _serp_usage.get(day, 0) >= SERP_DAILY_LIMIT:
        raise HTTPException(429, f"Limite giornaliero di {SERP_DAILY_LIMIT} ricerche raggiunto. Riprova domani.")
    _serp_usage.clear() if day not in _serp_usage else None
    _serp_usage[day] = _serp_usage.get(day, 0) + 1
    r = httpx.get(SERPAPI_URL, params={**params, "api_key": key}, timeout=60)
    r.raise_for_status()
    return r.json()


def fx_call(currency: str) -> dict | None:
    """Rate currency->CHF with its source and date, cached for 1 hour."""
    hit = _fx_cache.get(currency)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    try:
        r = httpx.get(FX_URL.format(base=currency), timeout=15)
        r.raise_for_status()
        data = r.json()
        info = {"rate": float(data["rate"]), "date": data.get("date"),
                "source": "ECB reference rate via Frankfurter"}
    except Exception:
        return None
    _fx_cache[currency] = (time.time(), info)
    return info


app.state.serp: Callable[[dict], dict] = serp_call
app.state.fx: Callable[[str], dict | None] = fx_call


def product_key(q: str) -> str:
    q = q.strip().lower()
    if re.fullmatch(r"\d{8}|\d{12,14}", q):
        return f"ean:{q}"
    return "q:" + re.sub(r"\s+", " ", q)


def is_demo() -> bool:
    return not os.getenv("SERPAPI_KEY")


@app.get("/health")
def health():
    return {"ok": True, "demo": is_demo()}


@app.get("/search", dependencies=[Depends(check_token)])
def search(q: str, hl: str = "de", accessories: bool = False):
    if not q.strip():
        raise HTTPException(400, "empty query")
    ck = (q.strip().lower() + ("|acc" if accessories else ""), hl)
    hit = _search_cache.get(ck)
    if hit and time.time() - hit[0] < SEARCH_CACHE_TTL_S:
        return hit[1]
    raw = app.state.serp({"engine": "google_shopping", "q": q, "gl": "ch", "hl": hl})
    offers = shopping_offers(raw)
    fx_used: dict[str, dict] = {}
    for o in offers:
        cur = o["currency"]
        fx = None
        if cur != "CHF":
            fx = fx_used.get(cur) or app.state.fx(cur)
            if fx:
                fx_used[cur] = fx
        landed = landed_price_ch(
            o["price"], cur, o["shipping"], fx["rate"] if fx else None,
            origin_country="EU" if cur == "EUR" else None)
        o["landed"] = landed.__dict__ | {"total_chf": landed.total_chf}
        if o["landed"]["item_chf"] != o["landed"]["item_chf"]:  # NaN -> null
            o["landed"]["item_chf"] = None
        o["claimed_discount"] = bool(o["old_price"] and o["old_price"] > o["price"])
        # One price figure per offer: the full total when known, otherwise the
        # shelf price (the app then adds a small "+ spedizione" marker).
        total, item = o["landed"]["total_chf"], o["landed"]["item_chf"]
        o["price_chf"] = total if total is not None else item
        o["plus_shipping"] = total is None
        o["foreign"] = cur != "CHF"
    offers = [o for o in offers if o["price_chf"] is not None]

    hidden = 0
    if not accessories:
        offers, hidden = filter_offers(offers, q)
    # one row per shop: its cheapest listing
    offers.sort(key=lambda o: o["price_chf"])
    seen: set[str] = set()
    unique = []
    for o in offers:
        k = (o.get("shop") or o.get("url") or "").lower()
        if k in seen:
            continue
        seen.add(k)
        unique.append(o)
    offers = unique
    best = offers[0] if offers else None
    product = None
    if best:
        product = {"title": best.get("title"), "thumbnail": best.get("thumbnail")}
    deal = None
    key = product_key(q)
    if best:
        deal = app.state.history.verdict(key, best["price_chf"])
        app.state.history.record(key, best["price_chf"])
    result = {
        "demo": is_demo(),
        "query": q,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Google Shopping via SerpApi (gl=ch)",
        "fx": fx_used,
        "product": product,
        "best": best,
        "deal": deal,
        "hidden_accessories": hidden,
        "offers": offers,
    }
    _search_cache[ck] = (time.time(), result)
    if len(_search_cache) > 200:
        _search_cache.pop(next(iter(_search_cache)))
    return result


@app.post("/lens", dependencies=[Depends(check_token)])
async def lens(request: Request, image: UploadFile = File(...), hl: str = "de"):
    base = os.getenv("PUBLIC_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or str(request.base_url)
    data = await image.read()
    if not data or len(data) > MAX_IMG_BYTES:
        raise HTTPException(413, "image empty or larger than 8 MB")
    now = time.time()
    for t in [t for t, v in _images.items() if v[2] < now]:
        _images.pop(t, None)
    token = secrets.token_urlsafe(24)
    _images[token] = (data, image.content_type or "image/jpeg", now + IMG_TTL_S)
    try:
        raw = app.state.serp({"engine": "google_lens", "url": f"{base.rstrip('/')}/img/{token}",
                              "country": "ch", "hl": hl})
    finally:
        _images.pop(token, None)  # Lens has fetched it by the time it answers
    matches = lens_matches(raw)
    suggestions = suggest_queries(matches)
    return {"demo": is_demo(), "suggested_query": suggestions[0] if suggestions else None,
            "suggestions": suggestions, "matches": matches[:30],
            "source": "Google Lens via SerpApi (country=ch)"}


@app.get("/img/{token}")
def img(token: str):
    v = _images.get(token)
    if not v or v[2] < time.time():
        raise HTTPException(404)
    return Response(content=v[0], media_type=v[1])

