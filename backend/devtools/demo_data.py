"""Prepare a COPY of the database for public screenshots (DEMO_DATA=1).

The development data is already synthetic, so this is a light pass:
  - the tenant was named after a real restaurant brand -> a fictional name
  - device push tokens (credentials, not display data) -> cleared
  - placeholder menu items left from manual testing -> real-looking dishes
  - the history was recorded in early 2025 -> moved forward so it ends "now".
    Each series moves as one block, so relative order is kept: FIFO order of
    stock boxes, the shape of the sales history the forecasts learn from, and
    reading patterns are all unchanged.

Never run against backend/db.sqlite3 itself: run_test_backend.py passes a temp copy.
Returns {old_mobile: new_mobile} for the test accounts (unchanged here).
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

DEMO_RESTAURANT = "Maple & Ember Kitchen"
MENU_RENAMES = {"Testing": "Paneer Tikka Wrap", "haha": "Mango Lassi"}


def _days_until(con: sqlite3.Connection, sql: str, target: date) -> int:
    latest = con.execute(sql).fetchone()[0]
    return 0 if latest is None else (target - date.fromisoformat(str(latest)[:10])).days


def _bring_history_forward(con: sqlite3.Connection) -> None:
    today = date.today()
    # sales: the last order day becomes yesterday (forecasts start tomorrow)
    orders = _days_until(con, "SELECT max(ordered_at) FROM order_order", today - timedelta(days=1))
    con.execute("UPDATE order_order SET ordered_at = datetime(ordered_at, ?)", (f"{orders:+d} days",))
    # machine readings: the last reading day becomes today
    readings = _days_until(con, "SELECT max(recorded_on) FROM restaurant_machineconditionrecord", today)
    con.execute("UPDATE restaurant_machineconditionrecord SET recorded_on = date(recorded_on, ?)",
                (f"{readings:+d} days",))
    # stock boxes move with the sales history: expiry dates stay ahead of "today" in the
    # same order (FIFO unchanged); scan times move too but never into the future
    con.execute("UPDATE inventory_qrcode SET expiry_at = datetime(expiry_at, ?) WHERE expiry_at IS NOT NULL",
                (f"{orders:+d} days",))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con.execute("UPDATE inventory_qrcode SET last_scanned_at = min(datetime(last_scanned_at, ?), ?) "
                "WHERE last_scanned_at IS NOT NULL", (f"{orders:+d} days", now))


def anonymise(db_path: Path, media_root: Path, keep_mobiles: list[str]) -> dict[str, str]:
    db_path = Path(db_path)
    if db_path.resolve() == (Path(__file__).resolve().parent.parent / "db.sqlite3").resolve():
        raise RuntimeError("refusing to modify the real database; pass a copy")
    con = sqlite3.connect(db_path)
    try:
        con.execute("UPDATE restaurant_restaurant SET name = ?", (DEMO_RESTAURANT,))
        con.execute("UPDATE user_manager_baseuser SET fcm_token = NULL")
        for old, new in MENU_RENAMES.items():
            con.execute("UPDATE order_menuitem SET name = ? WHERE name = ?", (new, old))
        _bring_history_forward(con)
        con.commit()
    finally:
        con.close()
    return {m: m for m in keep_mobiles}
