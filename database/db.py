"""SQLite connection, schema and demo seed data."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "railway.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  pw_hash TEXT NOT NULL, salt TEXT NOT NULL, is_admin INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS stations(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS trains(
  id INTEGER PRIMARY KEY, number TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  src_id INTEGER NOT NULL REFERENCES stations(id), dst_id INTEGER NOT NULL REFERENCES stations(id),
  dep TEXT NOT NULL, arr TEXT NOT NULL, duration TEXT NOT NULL, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS train_classes(
  train_id INTEGER REFERENCES trains(id), cls TEXT, fare REAL NOT NULL, capacity INTEGER NOT NULL,
  PRIMARY KEY(train_id, cls));
CREATE TABLE IF NOT EXISTS bookings(
  id INTEGER PRIMARY KEY, pnr TEXT UNIQUE NOT NULL, user_id INTEGER REFERENCES users(id),
  train_id INTEGER REFERENCES trains(id), cls TEXT NOT NULL, journey_date TEXT NOT NULL,
  pname TEXT NOT NULL, age INTEGER, gender TEXT, mobile TEXT, email TEXT,
  seat_no INTEGER, status TEXT NOT NULL CHECK(status IN ('CONFIRMED','WL','CANCELLED')),
  fare REAL, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS cancellations(
  id INTEGER PRIMARY KEY, booking_id INTEGER REFERENCES bookings(id),
  prev_status TEXT, refund REAL, cancelled_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS ix_seat ON bookings(train_id, cls, journey_date, status);
CREATE UNIQUE INDEX IF NOT EXISTS ux_seat ON bookings(train_id, cls, journey_date, seat_no)
  WHERE status='CONFIRMED';
"""

DEMO = [  # DEMO DATA - not live Indian Railways data
    ("16022", "Kaveri Express (Demo)", "Mysuru", "Bengaluru", "06:30", "09:15", "2h 45m"),
    ("12608", "Garden City Link (Demo)", "Bengaluru", "Chennai", "06:00", "11:30", "5h 30m"),
    ("17301", "Karnataka Link (Demo)", "Mysuru", "Hubballi", "22:00", "06:30", "8h 30m"),
    ("12785", "Deccan Link (Demo)", "Bengaluru", "Hyderabad", "18:30", "06:00", "11h 30m"),
    ("11042", "Coast Link (Demo)", "Chennai", "Mumbai", "11:45", "12:30", "24h 45m"),
]
CLASSES = {"SL": (350, 12), "3A": (900, 8), "2A": (1300, 6)}  # fare, seats (small so waiting list is easy to demo)


def conn():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)  # we manage transactions explicitly
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db():
    from backend.services import hash_pw
    c = conn()
    c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM stations").fetchone()[0] == 0:
        for n in ["Mysuru", "Bengaluru", "Chennai", "Hubballi", "Hyderabad", "Mumbai"]:
            c.execute("INSERT INTO stations(name) VALUES(?)", (n,))
        sid = {r["name"]: r["id"] for r in c.execute("SELECT * FROM stations")}
        for num, nm, s, d, dep, arr, dur in DEMO:
            tid = c.execute("INSERT INTO trains(number,name,src_id,dst_id,dep,arr,duration) VALUES(?,?,?,?,?,?,?)",
                            (num, nm, sid[s], sid[d], dep, arr, dur)).lastrowid
            for k, (f, cap) in CLASSES.items():
                c.execute("INSERT INTO train_classes VALUES(?,?,?,?)", (tid, k, f, cap))
        h, salt = hash_pw("admin123")
        c.execute("INSERT INTO users(name,email,pw_hash,salt,is_admin) VALUES('Admin','admin@rjh.com',?,?,1)", (h, salt))
    c.close()


if __name__ == "__main__":
    init_db(); print("Database ready:", DB)
