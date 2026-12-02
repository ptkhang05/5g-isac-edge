"""SQLite storage cho telemetry, cảnh báo an toàn và benchmark ISAC vs No-ISAC."""
import sqlite3
from contextlib import closing
import time
from pathlib import Path
from typing import Dict, List

DB_PATH = Path(__file__).parent / "port_telemetry.db"


def init_db() -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS safety_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                agv_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                isac_enabled INTEGER NOT NULL,
                distance_m REAL,
                ttc_s REAL,
                detail TEXT
            )
            """
        )
        conn.commit()


def log_safety_event(
    agv_id: str,
    event_type: str,
    isac_enabled: bool,
    distance_m: float,
    ttc_s: float,
    detail: str = "",
) -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            INSERT INTO safety_events (timestamp, agv_id, event_type, isac_enabled, distance_m, ttc_s, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (time.time(), agv_id, event_type, int(isac_enabled), distance_m, ttc_s, detail),
        )
        conn.commit()


def get_recent_events(limit: int = 20) -> List[Dict]:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM safety_events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
