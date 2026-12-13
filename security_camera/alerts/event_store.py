"""Lưu lịch sử sự kiện xâm nhập vào SQLite và quản lý ảnh chụp."""
from __future__ import annotations

import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            REAL    NOT NULL,
    camera_id     TEXT    NOT NULL,
    camera_name   TEXT    NOT NULL,
    track_id      TEXT    NOT NULL,
    confidence    REAL    NOT NULL,
    snapshot      TEXT,
    notify_status TEXT    NOT NULL DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
"""


class EventStore:
    def __init__(self, events_dir: Path, max_snapshots: int = 500):
        self.events_dir = Path(events_dir)
        self.snapshot_dir = self.events_dir / "snapshots"
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self.max_snapshots = max_snapshots
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.events_dir / "events.db", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        self._db.commit()

    def add(self, camera_id: str, camera_name: str, track_id: str, confidence: float,
            snapshot: str | None, ts: float | None = None, status: str = "pending") -> dict:
        ts = ts or time.time()
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO events (ts, camera_id, camera_name, track_id, confidence, snapshot, notify_status)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ts, camera_id, camera_name, track_id, confidence, snapshot, status),
            )
            self._db.commit()
            event_id = cur.lastrowid
        self._prune_snapshots()
        return self.get(event_id)

    def set_status(self, event_id: int, status: str) -> dict | None:
        with self._lock:
            self._db.execute("UPDATE events SET notify_status = ? WHERE id = ?", (status, event_id))
            self._db.commit()
        return self.get(event_id)

    def get(self, event_id: int) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def list(self, limit: int = 50, camera_id: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM events", []
        if camera_id:
            sql, args = sql + " WHERE camera_id = ?", [camera_id]
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(max(1, min(int(limit), 500)))
        with self._lock:
            rows = self._db.execute(sql, args).fetchall()
        return [_row_to_dict(r) for r in rows]

    def count_today(self) -> dict[str, int]:
        midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        with self._lock:
            rows = self._db.execute(
                "SELECT camera_id, COUNT(*) AS n FROM events WHERE ts >= ? GROUP BY camera_id", (midnight,)
            ).fetchall()
        return {r["camera_id"]: r["n"] for r in rows}

    def snapshot_path(self, name: str) -> Path | None:
        path = (self.snapshot_dir / name).resolve()
        if path.parent != self.snapshot_dir.resolve() or not path.is_file():
            return None  # chặn truy cập file ngoài thư mục ảnh
        return path

    def _prune_snapshots(self) -> None:
        """Giữ tối đa max_snapshots ảnh, xoá ảnh cũ nhất (sự kiện vẫn còn trong lịch sử)."""
        files = sorted(self.snapshot_dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
        excess = files[: max(0, len(files) - self.max_snapshots)]
        if not excess:
            return
        names = [p.name for p in excess]
        for p in excess:
            p.unlink(missing_ok=True)
        with self._lock:
            self._db.executemany("UPDATE events SET snapshot = NULL WHERE snapshot = ?", [(n,) for n in names])
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()


def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["time"] = datetime.fromtimestamp(d["ts"]).strftime("%H:%M:%S %d/%m/%Y")
    return d
