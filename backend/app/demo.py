"""Sample data used ONLY when SERPAPI_KEY is not configured, so the app can
be tried end to end. Shops and prices are fictional and the API marks every
response as demo (demo=true); the UI shows a banner."""
from __future__ import annotations


def demo_shopping(q: str) -> dict:
    t = q.strip() or "Prodotto"
    return {"shopping_results": [
        {"title": t, "source": "Negozio Demo CH A", "price": "CHF 249.00", "extracted_price": 249.0,
         "delivery": "Kostenloser Versand", "product_link": "https://example.com/demo-a"},
        {"title": t, "source": "Negozio Demo CH B", "price": "CHF 239.00", "extracted_price": 239.0,
         "extracted_old_price": 289.0, "delivery": "+CHF 7.90 Versand", "product_link": "https://example.com/demo-b"},
        {"title": t, "source": "Negozio Demo DE", "price": "€215.00", "extracted_price": 215.0,
         "delivery": "Free delivery", "product_link": "https://example.com/demo-c"},
        {"title": t, "source": "Negozio Demo (spedizione ignota)", "price": "CHF 229.00",
         "extracted_price": 229.0, "product_link": "https://example.com/demo-d"},
    ]}


def demo_lens() -> dict:
    return {"visual_matches": [
        {"title": "Prodotto di prova (demo)", "link": "https://example.com/demo", "exact_matches": True},
        {"title": "Prodotto di prova (demo) alternativa", "link": "https://example.com/demo2"},
    ]}
