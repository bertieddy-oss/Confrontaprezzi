"""Database SQLite locale: impostazioni (chiavi API), storico prezzi, cache delle ricerche."""

import json
import re
import sqlite3
import threading
import time
from datetime import datetime


def normalize(q: str) -> str:
    return re.sub(r"\s+", " ", q.lower()).strip()


class Store:
    def __init__(self, path: str):
        self._lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS prices(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL, store TEXT NOT NULL, price REAL NOT NULL, ts INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_q ON prices(query, ts);
            CREATE TABLE IF NOT EXISTS tracked(query TEXT PRIMARY KEY, label TEXT NOT NULL, added INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY, v TEXT NOT NULL, ts INTEGER NOT NULL);
            """
        )
        self.db.commit()

    # ---------- impostazioni ----------
    def get(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self.db.execute("SELECT v FROM settings WHERE k=?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key: str, value: str) -> None:
        with self._lock:
            self.db.execute("INSERT OR REPLACE INTO settings(k, v) VALUES(?, ?)", (key, value))
            self.db.commit()

    # ---------- cache (6 ore) ----------
    def cached(self, key: str, fn, ttl: int = 6 * 3600):
        with self._lock:
            row = self.db.execute("SELECT v, ts FROM cache WHERE k=?", (key,)).fetchone()
        if row and row[1] > time.time() - ttl:
            return json.loads(row[0])
        value = fn()
        with self._lock:
            self.db.execute(
                "INSERT OR REPLACE INTO cache(k, v, ts) VALUES(?, ?, ?)",
                (key, json.dumps(value), int(time.time())),
            )
            self.db.execute("DELETE FROM cache WHERE ts < ?", (int(time.time()) - 7 * 86400,))
            self.db.commit()
        return value

    # ---------- storico ----------
    def record(self, query: str, ranking: list[dict]) -> None:
        """Un punto al giorno per store (il più basso)."""
        q = normalize(query)
        today = int(datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        best: dict[str, float] = {}
        for o in ranking:
            if o["store"] not in best or o["total"] < best[o["store"]]:
                best[o["store"]] = o["total"]
        now = int(time.time())
        with self._lock:
            for store, p in best.items():
                self.db.execute("DELETE FROM prices WHERE query=? AND store=? AND ts>=?", (q, store, today))
                self.db.execute("INSERT INTO prices(query, store, price, ts) VALUES(?,?,?,?)", (q, store, p, now))
            self.db.execute("INSERT OR IGNORE INTO tracked(query, label, added) VALUES(?,?,?)", (q, query, now))
            self.db.commit()

    def series(self, query: str, months: int) -> dict[str, list[dict]]:
        with self._lock:
            rows = self.db.execute(
                "SELECT store, price, ts FROM prices WHERE query=? AND ts>=? ORDER BY ts",
                (normalize(query), int(time.time()) - months * 31 * 86400),
            ).fetchall()
        out: dict[str, list[dict]] = {}
        for store, p, t in rows:
            out.setdefault(store, []).append({"t": t, "p": p})
        return out

    def tracked(self, limit: int = 12) -> list[str]:
        with self._lock:
            rows = self.db.execute("SELECT label FROM tracked ORDER BY added DESC LIMIT ?", (limit,)).fetchall()
        return [r[0] for r in rows]

    def forget(self, label: str) -> None:
        q = normalize(label)
        with self._lock:
            self.db.execute("DELETE FROM tracked WHERE query=?", (q,))
            self.db.execute("DELETE FROM prices WHERE query=?", (q,))
            self.db.commit()
