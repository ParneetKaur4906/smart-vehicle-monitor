import sqlite3
from datetime import datetime
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate TEXT NOT NULL,
                vehicle_type TEXT DEFAULT 'vehicle',
                camera_name TEXT DEFAULT 'Webcam',
                confidence REAL DEFAULT 0.0,
                snapshot_path TEXT,
                is_watchlist INTEGER DEFAULT 0,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                dwell_sec INTEGER DEFAULT 0,
                status TEXT DEFAULT 'INSIDE'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                plate TEXT PRIMARY KEY,
                owner TEXT DEFAULT 'Unknown',
                tag TEXT DEFAULT 'VIP'
            )
        """)
        conn.commit()


def upsert_vehicle_session(
    plate: str,
    vehicle_type: str,
    camera_name: str,
    confidence: float,
    snapshot_path: str = "",
    is_watchlist: bool = False,
):
    """Creates a new INSIDE session or updates last_seen & dwell_sec for an active one."""
    now_dt = datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    plate = plate.upper().strip()

    with get_conn() as conn:
        active = conn.execute(
            "SELECT * FROM logs WHERE plate = ? AND status = 'INSIDE' ORDER BY id DESC LIMIT 1",
            (plate,),
        ).fetchone()

        if active:
            first_dt = datetime.strptime(active["first_seen"], "%Y-%m-%d %H:%M:%S")
            dwell = int((now_dt - first_dt).total_seconds())
            conn.execute(
                "UPDATE logs SET last_seen = ?, dwell_sec = ?, camera_name = ? WHERE id = ?",
                (now_str, dwell, camera_name, active["id"]),
            )
            conn.commit()
            return active["id"], False, dwell

        cur = conn.execute(
            """
            INSERT INTO logs
                (plate, vehicle_type, camera_name, confidence, snapshot_path, is_watchlist, first_seen, last_seen, dwell_sec, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 'INSIDE')
            """,
            (plate, vehicle_type, camera_name, round(confidence, 2), snapshot_path, int(is_watchlist), now_str, now_str),
        )
        conn.commit()
        return cur.lastrowid, True, 0


def mark_exited_vehicles(timeout_sec: int = 45):
    """Marks vehicles as EXITED if they haven't been seen within timeout_sec."""
    now_dt = datetime.now()
    with get_conn() as conn:
        rows = conn.execute("SELECT id, first_seen, last_seen FROM logs WHERE status = 'INSIDE'").fetchall()
        for r in rows:
            last_dt = datetime.strptime(r["last_seen"], "%Y-%m-%d %H:%M:%S")
            if (now_dt - last_dt).total_seconds() >= timeout_sec:
                first_dt = datetime.strptime(r["first_seen"], "%Y-%m-%d %H:%M:%S")
                dwell = int((last_dt - first_dt).total_seconds())
                conn.execute(
                    "UPDATE logs SET status = 'EXITED', dwell_sec = ? WHERE id = ?",
                    (dwell, r["id"]),
                )
        conn.commit()


def get_recent_logs(limit: int = 200, search: str = ""):
    with get_conn() as conn:
        if search:
            like = f"%{search.upper().strip()}%"
            rows = conn.execute(
                "SELECT * FROM logs WHERE UPPER(plate) LIKE ? ORDER BY id DESC LIMIT ?",
                (like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
    return [dict(r) for r in rows]


def get_inside_vehicles():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM logs WHERE status = 'INSIDE' ORDER BY last_seen DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_last_seen(plate_query: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM logs WHERE UPPER(plate) LIKE ? ORDER BY id DESC LIMIT 1",
            (f"%{plate_query.upper().strip()}%",),
        ).fetchone()
    return dict(row) if row else None


def get_today_count():
    today = datetime.now().strftime("%Y-%m-%d")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM logs WHERE first_seen LIKE ?",
            (f"{today}%",),
        ).fetchone()
    return row["cnt"] if row else 0


def get_watchlist():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM watchlist ORDER BY plate ASC").fetchall()
    return [dict(r) for r in rows]


def add_to_watchlist(plate: str, owner: str = "Unknown", tag: str = "VIP"):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO watchlist (plate, owner, tag) VALUES (?, ?, ?)",
            (plate.upper().strip(), owner.strip(), tag.strip()),
        )
        conn.commit()


def remove_from_watchlist(plate: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM watchlist WHERE plate = ?", (plate.upper().strip(),))
        conn.commit()
