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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS track_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                tracker_generation INTEGER NOT NULL,
                frame_id INTEGER,
                source_timestamp REAL NOT NULL,
                isac_enabled INTEGER NOT NULL,
                track_id INTEGER NOT NULL,
                range_m REAL NOT NULL,
                velocity_mps REAL NOT NULL,
                snr_db REAL NOT NULL,
                confirmed INTEGER NOT NULL,
                age_s REAL NOT NULL,
                measurement_age_s REAL NOT NULL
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


def log_track_observations(session_id, tracker_generation, frame_id, source_timestamp, isac_enabled, tracks):
    """Append each track state once per processed frame, including predictions."""
    if not tracks:
        return
    records = [(session_id, tracker_generation, frame_id, source_timestamp, int(isac_enabled),
                t['track_id'], t['range_m'], t['velocity_mps'], t['snr_db'], int(t['confirmed']),
                t.get('age_s', 0.), t.get('measurement_age_s', 0.)) for t in tracks]
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.executemany(
            """INSERT INTO track_observations
               (session_id, tracker_generation, frame_id, source_timestamp, isac_enabled,
                track_id, range_m, velocity_mps, snr_db, confirmed, age_s, measurement_age_s)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", records)
        conn.commit()


def get_track_history_end() -> int:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return conn.execute('SELECT COALESCE(MAX(id), 0) FROM track_observations').fetchone()[0]


def iter_track_observations(last_id):
    """Export a fixed prefix in batches, releasing read locks between batches."""
    after_id = 0
    while after_id < last_id:
        with closing(sqlite3.connect(DB_PATH)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                'SELECT * FROM track_observations WHERE id > ? AND id <= ? ORDER BY id LIMIT 1000',
                (after_id, last_id)).fetchall()
        if not rows:
            break
        yield from rows
        after_id = rows[-1]['id']
