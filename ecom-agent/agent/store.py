"""SQLite persistence: products, approval queue, spend ledger."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "agent.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    sku         TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    cost        REAL NOT NULL,
    price       REAL,
    stock       INTEGER DEFAULT 0,
    notes       TEXT DEFAULT '',
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS queue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    summary     TEXT NOT NULL,
    payload     TEXT DEFAULT '',
    cost        REAL DEFAULT 0,
    status      TEXT DEFAULT 'pending',
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
    decided_at  TEXT
);

CREATE TABLE IF NOT EXISTS spend (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT NOT NULL,
    amount      REAL NOT NULL,
    reason      TEXT DEFAULT '',
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    detail      TEXT DEFAULT '',
    created_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class Store:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # -- products ---------------------------------------------------------
    def add_product(self, sku: str, name: str, cost: float, stock: int = 0,
                    notes: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO products (sku, name, cost, stock, notes) "
            "VALUES (?, ?, ?, ?, ?)",
            (sku, name, float(cost), int(stock), notes),
        )
        self.conn.commit()

    def get_product(self, sku: str) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT * FROM products WHERE sku = ?", (sku,)
        ).fetchone()
        return dict(row) if row else None

    def list_products(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM products ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def set_price(self, sku: str, price: float) -> None:
        self.conn.execute(
            "UPDATE products SET price = ? WHERE sku = ?", (float(price), sku)
        )
        self.conn.commit()

    # -- approval queue ---------------------------------------------------
    def enqueue(self, kind: str, summary: str, payload: str = "",
                cost: float = 0.0) -> int:
        cur = self.conn.execute(
            "INSERT INTO queue (kind, summary, payload, cost) VALUES (?, ?, ?, ?)",
            (kind, summary, payload, float(cost)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def pending(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM queue WHERE status = 'pending' ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_queued(self, item_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT * FROM queue WHERE id = ?", (item_id,)
        ).fetchone()
        return dict(row) if row else None

    def decide(self, item_id: int, status: str) -> bool:
        cur = self.conn.execute(
            "UPDATE queue SET status = ?, decided_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'pending'",
            (status, item_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    # -- spend ------------------------------------------------------------
    def spent_today(self) -> float:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM spend WHERE day = ?",
            (date.today().isoformat(),),
        ).fetchone()
        return float(row["total"])

    def record_spend(self, amount: float, reason: str = "") -> None:
        self.conn.execute(
            "INSERT INTO spend (day, amount, reason) VALUES (?, ?, ?)",
            (date.today().isoformat(), float(amount), reason),
        )
        self.conn.commit()

    # -- events -----------------------------------------------------------
    def log(self, kind: str, detail: str = "") -> None:
        self.conn.execute(
            "INSERT INTO events (kind, detail) VALUES (?, ?)", (kind, detail)
        )
        self.conn.commit()
