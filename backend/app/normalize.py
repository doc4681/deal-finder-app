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
         "new", "neu", "-", "|", "/", "–", "buy", "kaufen", "acheter", "comprare",
         "bei", "at", "chez", "da", "on", "auf", "jetzt", "online"}
# titles that describe an article/list/deal rather than one product
_NOISE = {"best", "top", "review", "reviews", "test", "vs", "deals", "deal",
          "guide", "angebote", "vergleich", "comparison", "beste", "migliori"}
_DOMAIN = re.compile(r"\b[\w-]+\.(?:com|ch|de|fr|it|at|net|org|shop|co\.uk)\b", re.I)
_SEP = re.compile(r"\s+[|\-–—•·]\s+")


def _is_model_token(w: str) -> bool:
    """Model codes like XM5, A2894, 16GB: letters+digits (or a long number)."""
    return (any(c.isdigit() for c in w) and any(c.isalpha() for c in w)) or \
        (w.isdigit() and len(w) >= 3)


def clean_title(title: str, sources: set[str] | None = None) -> str:
    """Drop shop names / domains that Lens appends to product titles."""
    sources = {s.lower() for s in (sources or set()) if s}
    parts = _SEP.split(_DOMAIN.sub("", title))
    kept = [p for p in parts
            if not any(src and (src in p.lower() or p.lower() in src) for src in sources)]
    return re.sub(r"\s+", " ", " ".join(kept[:1] + [p for p in kept[1:2] if len(p.split()) > 2]
                                         if kept else parts[:1])).strip()


def suggest_query(matches: list[dict], max_words: int = 6) -> str | None:
    """Best guess at the product name. Cleans shop names, then picks the title
    whose words agree most with the other matches (exact matches and model
    codes weigh more, listicles weigh less) and keeps the words that recur.
    The user can always edit it."""
    return (suggest_queries(matches, max_words) or [None])[0]


def suggest_queries(matches: list[dict], max_words: int = 6, limit: int = 3) -> list[str]:
    sources = {m.get("source") or "" for m in matches}
    items = [(clean_title(m["title"], sources), bool(m.get("exact_match")))
             for m in matches[:15] if m.get("title")]
    items = [(t, e) for t, e in items if t]
    if not items:
        return []
    toks = [[w for w in t.split() if w.lower() not in _STOP] for t, _ in items]
    df = Counter(w.lower() for ws in toks for w in set(ws))

    def score(i: int) -> float:
        ws = toks[i]
        sc = sum(df[w.lower()] - 1 for w in set(ws))
        sc += 5 * sum(_is_model_token(w) and df[w.lower()] >= 2 for w in set(ws))
        sc += 4 if items[i][1] else 0
        sc -= 6 * sum(w.lower() in _NOISE for w in ws)
        return sc

    out: list[str] = []
    for i in sorted(range(len(items)), key=score, reverse=True):
        ws = toks[i]
        keep = [w for w in ws if df[w.lower()] >= 2 or _is_model_token(w)]
        q = " ".join((keep or ws)[:max_words])
        if q and q.lower() not in {o.lower() for o in out}:
            out.append(q)
        if len(out) >= limit:
            break
    return out


_ACCESSORY = re.compile(
    r"\b(cover|custodia|custodie|case|h[üu]lle|etui|schutzh[üu]lle|schutzfolie|displayschutz|"
    r"pellicola|screen protector|panzerglas|tempered glass|vetro temperato|ladekabel|"
    r"cavo|cable|kabel|caricabatterie|ladeger[äa]t|charger|adapter|adattatore|"
    r"tasche|borsa|sleeve|strap|cinturino|armband|halter|supporto|stand|"
    r"ersatzteil|spare part|ricambio|display ersatz)\b", re.I)


def looks_like_accessory(title: str | None, query: str) -> bool:
    """True if the listing title looks like an accessory (cover, cable, ...) and
    the user's own query does not ask for one. Words are matched whole."""
    if not title:
        return False
    hits = {m.group(0).lower() for m in _ACCESSORY.finditer(title)}
    wanted = {m.group(0).lower() for m in _ACCESSORY.finditer(query)}
    return bool(hits - wanted)
