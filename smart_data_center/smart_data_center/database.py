"""SQLite storage layer for Smart Data Center Operations."""
import os
import sqlite3
from datetime import datetime

DB_PATH = os.environ.get(
    "SDC_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "datacenter.db")
)

RACKS = [
    ("RACK-A1", "Hall A / Row 1"),
    ("RACK-A2", "Hall A / Row 1"),
    ("RACK-B1", "Hall B / Row 2"),
    ("RACK-B2", "Hall B / Row 2"),
    ("RACK-C1", "Hall C / Row 3"),
    ("RACK-C2", "Hall C / Row 3"),
]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    conn = get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS racks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                location TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rack_id INTEGER NOT NULL,
                ts TEXT NOT NULL,
                temperature REAL NOT NULL,
                humidity REAL NOT NULL,
                cpu_load REAL NOT NULL,
                it_power_kw REAL NOT NULL,
                cooling_power_kw REAL NOT NULL,
                FOREIGN KEY (rack_id) REFERENCES racks(id)
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rack_id INTEGER NOT NULL,
                ts TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                resolved INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (rack_id) REFERENCES racks(id)
            );
            CREATE INDEX IF NOT EXISTS idx_readings_rack_ts ON readings(rack_id, id);
            """
        )
        if conn.execute("SELECT COUNT(*) FROM racks").fetchone()[0] == 0:
            conn.executemany("INSERT INTO racks (name, location) VALUES (?, ?)", RACKS)
        conn.commit()
    finally:
        conn.close()


def list_racks():
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM racks ORDER BY id")]
    finally:
        conn.close()


def save_reading(rack_id, r):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO readings (rack_id, ts, temperature, humidity, cpu_load,"
            " it_power_kw, cooling_power_kw) VALUES (?,?,?,?,?,?,?)",
            (rack_id, now_iso(), r["temperature"], r["humidity"], r["cpu_load"],
             r["it_power_kw"], r["cooling_power_kw"]),
        )
        conn.commit()
    finally:
        conn.close()


def latest_readings():
    """Most recent reading for every rack."""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT k.id AS rack_id, k.name, k.location, r.ts, r.temperature, r.humidity,
                   r.cpu_load, r.it_power_kw, r.cooling_power_kw
            FROM racks k
            LEFT JOIN readings r ON r.id = (
                SELECT MAX(id) FROM readings WHERE rack_id = k.id)
            ORDER BY k.id
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def history(rack_id, limit=60):
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT ts, temperature, humidity, cpu_load, it_power_kw, cooling_power_kw"
            " FROM readings WHERE rack_id = ? ORDER BY id DESC LIMIT ?",
            (rack_id, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()


def add_alert(rack_id, severity, message):
    """Insert an alert unless an identical unresolved one already exists."""
    conn = get_conn()
    try:
        dup = conn.execute(
            "SELECT id FROM alerts WHERE rack_id=? AND message=? AND resolved=0",
            (rack_id, message),
        ).fetchone()
        if dup:
            return False
        conn.execute(
            "INSERT INTO alerts (rack_id, ts, severity, message) VALUES (?,?,?,?)",
            (rack_id, now_iso(), severity, message),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def list_alerts(only_open=True, limit=50):
    conn = get_conn()
    try:
        where = "WHERE a.resolved = 0" if only_open else ""
        rows = conn.execute(
            f"SELECT a.id, a.ts, a.severity, a.message, a.resolved, k.name AS rack"
            f" FROM alerts a JOIN racks k ON k.id = a.rack_id {where}"
            f" ORDER BY a.id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def resolve_alert(alert_id):
    conn = get_conn()
    try:
        cur = conn.execute("UPDATE alerts SET resolved = 1 WHERE id = ?", (alert_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def resolve_cleared(rack_id, active_messages):
    """Auto-resolve open alerts for a rack whose condition is no longer present."""
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, message FROM alerts WHERE rack_id=? AND resolved=0", (rack_id,)
        ).fetchall()
        for row in rows:
            if row["message"] not in active_messages:
                conn.execute("UPDATE alerts SET resolved=1 WHERE id=?", (row["id"],))
        conn.commit()
    finally:
        conn.close()
