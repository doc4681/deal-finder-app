"""Decide which Google Shopping listings are really the searched product.

Google Shopping mixes accessories, bundles, spare parts and other
generations into the results. Three cheap, explainable checks:
  1. title match: every model-like word of the query (numbers, codes,
     brand/model words) must appear in the title as a whole word, so
     "Pro 2" does not pass for "Pro 3" and "iPhone 16" not for "iPhone 16e";
  2. accessory / bundle words in the title (unless the query asks for them);
  3. price sanity against the median of the remaining offers.
"""
from __future__ import annotations

import re
from statistics import median

from .normalize import looks_like_accessory

_TOKEN = re.compile(r"[a-z0-9äöüàèéìòùç]+")
_UNIT = re.compile(r"^(\d+)(gb|tb|mb|mm|cm|hz|mah|zoll|inch|ml|kg|w|l|g)$")
# Words that describe colour/language/filler: never required to match.
_OPTIONAL = {
    "nero", "nera", "bianco", "bianca", "schwarz", "weiss", "weiß", "black", "white", "blu", "blue",
    "blau", "grigio", "grey", "gray", "grau", "silver", "silber", "argento", "oro", "gold", "rosso",
    "red", "rot", "verde", "green", "grün", "rosa", "pink", "viola", "purple", "titanium", "titan",
    "neu", "new", "nuovo", "original", "originale",
    "the", "and", "und", "con", "mit", "per", "für", "for", "gen", "generation", "generazione",
}
_BUNDLE = re.compile(
    r"\b(bundle|set mit|kit|combo|doppelpack|2er[- ]pack|2[- ]pack|pack of|"
    r"inkl\.? (?:h[üu]lle|cover|schutz)|mit (?:h[üu]lle|cover|schutzfolie)|"
    r"\+ ?(?:h[üu]lle|case|cover|folie|kabel|charger|ladeger[äa]t))\b", re.I)
# "mit MagSafe Case": the case that ships with the product, not an accessory
_WITH_CASE = re.compile(r"\b(?:mit|with|con|inkl?\.?|incl\.?)\s+(?:[\w-]+\s+){0,2}?(?:case|etui)\b", re.I)
_FOR_ANOTHER = re.compile(r"\b(f[üu]r|for|per|compatible with|kompatibel mit|compatibile con|pour)\s+\S", re.I)
_PARTS = re.compile(r"\b(ersatz\w*|replacement|ricambio|spare|ear ?tips?|ohrpolster|aufsatz|"
                    r"einzeln\w*|left|right|links|rechts|sinistro|destro|single)\b", re.I)


def tokens(text: str | None) -> list[str]:
    out: list[str] = []
    for t in _TOKEN.findall((text or "").lower()):
        m = _UNIT.match(t)
        out.extend(m.groups() if m else [t])
    return out


def required_tokens(query: str) -> list[str]:
    """Words every matching title must contain."""
    req = []
    for t in tokens(query):
        if t in _OPTIONAL:
            continue
        if t.isdigit() or (len(t) >= 3):
            req.append(t)
    return req


def title_matches(title: str | None, query: str) -> bool:
    req = required_tokens(query)
    if not req:
        return True
    have = set(tokens(title))
    # joined forms: "air pods" ~ "airpods"
    joined = "".join(tokens(title))
    return all(t in have or (len(t) >= 4 and t in joined) for t in req)


def _for_another_product(title: str, query: str) -> bool:
    return bool(_FOR_ANOTHER.search(title)) and not _FOR_ANOTHER.search(query)


def filter_offers(offers: list[dict], query: str) -> tuple[list[dict], int]:
    """Return (kept, hidden_count). `offers` need title and price_chf."""
    def noise(o: dict) -> bool:
        t = o.get("title") or ""
        if looks_like_accessory(_WITH_CASE.sub(" ", t), query) or _for_another_product(t, query):
            return True
        if _BUNDLE.search(t) and not _BUNDLE.search(query):
            return True
        return bool(_PARTS.search(t)) and not _PARTS.search(query)

    pool = [o for o in offers if not noise(o)]
    matched = [o for o in pool if title_matches(o.get("title"), query)]
    if len(matched) < 2 <= len(pool):
        # too strict for this query (e.g. odd wording): fall back to numbers/codes only
        digits = [t for t in required_tokens(query) if any(c.isdigit() for c in t)]
        have = lambda o: set(tokens(o.get("title")))  # noqa: E731
        relaxed = [o for o in pool if all(t in have(o) for t in digits)]
        matched = relaxed if len(relaxed) >= len(matched) else matched
    kept = matched

    prices = [o["price_chf"] for o in kept if o.get("price_chf")]
    if len(prices) >= 3:
        med = median(prices)
        low, high = (0.45 if len(prices) >= 5 else 0.35) * med, 2.5 * med
        kept = [o for o in kept if o.get("price_chf") and low <= o["price_chf"] <= high]
    return kept, len(offers) - len(kept)
