"""Turn raw SerpApi Google Shopping / Google Lens results into offers."""
from __future__ import annotations

import re
from collections import Counter

_CUR_PATTERNS = [
    (re.compile(r"CHF|Fr\.|SFr", re.I), "CHF"),
    (re.compile(r"€|EUR", re.I), "EUR"),
    (re.compile(r"£|GBP", re.I), "GBP"),
    (re.compile(r"US\$|\$|USD", re.I), "USD"),
]
_FREE = re.compile(r"free|gratis|kostenlos|gratuit|gratuita", re.I)
_NUM = re.compile(r"(\d{1,3}(?:[’'.,\s]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)")


def detect_currency(text: str | None) -> str | None:
    if not text:
        return None
    for pat, cur in _CUR_PATTERNS:
        if pat.search(text):
            return cur
    return None


def parse_amount(text: str) -> float | None:
    m = _NUM.search(text)
    if not m:
        return None
    raw = m.group(1).replace("’", "").replace("'", "").replace(" ", "")
    # "1.299,00" -> 1299.00 ; "1,299.00" -> 1299.00 ; "9,90" -> 9.90
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".") if raw.rfind(",") > raw.rfind(".") \
            else raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".") if len(raw.split(",")[-1]) <= 2 else raw.replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return None


def parse_shipping(delivery: str | None) -> float | None:
    """0.0 if the listing says free delivery, the amount if one is shown,
    None if unknown (shown in the app as 'shipping not verified')."""
    if not delivery:
        return None
    if _FREE.search(delivery):
        return 0.0
    return parse_amount(delivery)


def shopping_offers(raw: dict) -> list[dict]:
    out = []
    for r in raw.get("shopping_results", []) or []:
        price = r.get("extracted_price")
        if price is None:
            continue
        out.append({
            "title": r.get("title"),
            "shop": r.get("source"),
            "price": float(price),
            "currency": detect_currency(r.get("price")) or "CHF",
            "old_price": r.get("extracted_old_price"),
            "shipping": parse_shipping(r.get("delivery")),
            "delivery_text": r.get("delivery"),
            "url": r.get("product_link") or r.get("link"),
            "thumbnail": r.get("thumbnail"),
            "rating": r.get("rating"),
            "reviews": r.get("reviews"),
        })
    return out


def lens_matches(raw: dict) -> list[dict]:
    out = []
    for r in raw.get("visual_matches", []) or []:
        p = r.get("price") or {}
        out.append({
            "title": r.get("title"),
            "source": r.get("source"),
            "url": r.get("link"),
            "thumbnail": r.get("thumbnail"),
            "price": p.get("extracted_value"),
            "currency": p.get("currency"),
            "exact_match": bool(r.get("exact_matches")),
        })
    return out


_STOP = {"the", "and", "with", "für", "mit", "und", "de", "di", "la", "le",
         "new", "neu", "-", "|", "/"}


def suggest_query(matches: list[dict], max_words: int = 6) -> str | None:
    """Best guess at the product name: words of the top (exact) match title
    that recur in other matches' titles. The user can always edit it."""
    titles = [m["title"] for m in matches if m.get("title")]
    if not titles:
        return None
    exact = [m["title"] for m in matches if m.get("exact_match") and m.get("title")]
    top = (exact or titles)[0]
    counts = Counter(w.lower() for t in titles[:10] for w in set(t.split()))
    words = [w for w in top.split()
             if w.lower() not in _STOP and counts[w.lower()] >= 2]
    return " ".join(words[:max_words]) or top
