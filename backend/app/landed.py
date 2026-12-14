"""Landed-price rules for Switzerland, from the deal-finder plugin
(market-switzerland.md, checked Dec 2026). Re-check the constants before
relying on them for large purchases.

Sources: bazg.admin.ch (import VAT, CHF 5 threshold), seco.admin.ch
(industrial tariffs abolished 1.1.2024), post.ch (clearance fees).
"""
from __future__ import annotations

from dataclasses import dataclass, field

CH_VAT_STANDARD = 0.081
CH_VAT_REDUCED = 0.026
VAT_MIN_LEVIED_CHF = 5.0          # tax amounts <= CHF 5 are not levied
POST_FEE_EU_CHF = 13.0             # Swiss Post basic fee, consignments from EU
POST_FEE_OTHER_CHF = 16.0          # from other countries
POST_FEE_PCT_OF_GOODS = 0.03       # + 3 % of declared goods value

EU_COUNTRIES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK",
    "SI", "ES", "SE",
}


@dataclass
class Landed:
    item_chf: float
    shipping_chf: float | None
    import_vat_chf: float = 0.0
    clearance_fee_chf: float = 0.0
    total_chf: float | None = None
    is_estimate: bool = False
    notes: list[str] = field(default_factory=list)


def _r(x: float) -> float:
    return round(x + 1e-9, 2)


def landed_price_ch(
    price: float,
    currency: str,
    shipping: float | None,
    fx_to_chf: float | None,
    origin_country: str | None = None,
    vat_collected_at_checkout: bool = False,
    reduced_rate: bool = False,
) -> Landed:
    """Compute the landed price in CHF for a buyer in Switzerland.

    - CHF offers from Swiss shops: price + shipping.
    - Foreign offers where the shop collects Swiss VAT (DDP): price + shipping.
    - Otherwise: + import VAT (if > CHF 5) + Swiss Post clearance fee.
      No customs duty on industrial goods since 1.1.2024 (food may differ).
    """
    currency = currency.upper()
    notes: list[str] = []
    if currency == "CHF":
        rate = 1.0
    elif fx_to_chf is None:
        return Landed(item_chf=float("nan"), shipping_chf=None,
                      notes=[f"No exchange rate for {currency}: not computed"])
    else:
        rate = fx_to_chf

    item = _r(price * rate)
    ship = None if shipping is None else _r(shipping * rate)
    if ship is None:
        notes.append("Shipping not verified")

    domestic = currency == "CHF" and (origin_country in (None, "CH", "LI"))
    if domestic or vat_collected_at_checkout:
        total = None if ship is None else _r(item + ship)
        if vat_collected_at_checkout and not domestic:
            notes.append("Shop states Swiss VAT is collected at checkout")
        return Landed(item, ship, total_chf=total, notes=notes)

    # Cross-border without VAT collection: estimate import costs.
    customs_value = item + (ship or 0.0)
    vat = customs_value * (CH_VAT_REDUCED if reduced_rate else CH_VAT_STANDARD)
    vat = _r(vat) if vat > VAT_MIN_LEVIED_CHF else 0.0
    fee = 0.0
    if vat > 0:
        from_eu = origin_country in EU_COUNTRIES or origin_country == "EU"
        base = POST_FEE_EU_CHF if from_eu else POST_FEE_OTHER_CHF
        fee = _r(base + POST_FEE_PCT_OF_GOODS * item)
        notes.append("Clearance fee assumes Swiss Post; other carriers differ")
    if origin_country is None:
        notes.append("Shop country unknown: assumed non-EU clearance fee")
    notes.append("Estimate: verify at checkout whether Swiss VAT is collected")
    total = _r(item + (ship or 0.0) + vat + fee)
    return Landed(item, ship, vat, fee, total, is_estimate=True, notes=notes)
