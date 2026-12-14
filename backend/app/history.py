"""Own price history (SQLite). SerpApi gives no history, so the backend
records the best landed price it sees per product key and day, and builds
the 30/90-day lows from what it actually observed. No history = say so."""
from __future__ import annotations

import sqlite3
import statistics
from datetime import date, timedelta


class PriceHistory:
    def __init__(self, path: str = "price_history.sqlite3"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS obs (key TEXT, day TEXT, best REAL,"
            " PRIMARY KEY (key, day))")
        self.db.commit()

    def record(self, key: str, best_chf: float, day: date | None = None) -> None:
        d = (day or date.today()).isoformat()
        self.db.execute(
            "INSERT INTO obs(key, day, best) VALUES (?,?,?) "
            "ON CONFLICT(key, day) DO UPDATE SET best=MIN(best, excluded.best)",
            (key, d, best_chf))
        self.db.commit()

    def window(self, key: str, days: int, today: date | None = None) -> list[float]:
        start = ((today or date.today()) - timedelta(days=days)).isoformat()
        rows = self.db.execute(
            "SELECT best FROM obs WHERE key=? AND day>=?", (key, start)).fetchall()
        return [r[0] for r in rows]

    def verdict(self, key: str, current: float, today: date | None = None) -> dict:
        """Verdict labels from the plugin's deal-verification.md.
        Needs at least 7 observed days, otherwise 'no_history'."""
        w90 = self.window(key, 90, today)
        w30 = self.window(key, 30, today)
        if len(w90) < 7:
            return {"verdict": "no_history", "days_observed": len(w90),
                    "low30": min(w30) if w30 else None,
                    "low90": min(w90) if w90 else None, "typical90": None}
        low90, typical = min(w90), statistics.median(w90)
        if current <= low90:
            v = "genuine_low"
        elif current <= low90 * 1.05 and current < typical:
            v = "good"
        else:
            v = "normal"
        return {"verdict": v, "days_observed": len(w90), "low30": min(w30),
                "low90": low90, "typical90": typical}
