"""All business logic: auth, search, booking, FIFO waiting list, cancellation, PNR, admin."""
import hashlib, os, secrets
import pandas as pd
from database import db


def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16).hex()
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex(), salt


# ---------- auth ----------
def register(name, email, pw):
    if not name.strip() or "@" not in email or len(pw) < 6:
        raise ValueError("Enter a name, a valid email and a password of 6+ characters.")
    h, s = hash_pw(pw)
    c = db.conn()
    try:
        c.execute("INSERT INTO users(name,email,pw_hash,salt) VALUES(?,?,?,?)", (name.strip(), email.lower().strip(), h, s))
    except Exception:
        raise ValueError("This email is already registered.")
    finally:
        c.close()


def login(email, pw):
    c = db.conn()
    u = c.execute("SELECT * FROM users WHERE email=?", (email.lower().strip(),)).fetchone()
    c.close()
    if u and hash_pw(pw, u["salt"])[0] == u["pw_hash"]:
        return {"id": u["id"], "name": u["name"], "is_admin": bool(u["is_admin"])}
    return None


# ---------- trains ----------
def stations():
    c = db.conn(); r = {x["name"]: x["id"] for x in c.execute("SELECT * FROM stations ORDER BY name")}; c.close(); return r


def _confirmed(c, tid, cls, date):
    return {r[0] for r in c.execute("SELECT seat_no FROM bookings WHERE train_id=? AND cls=? AND journey_date=? AND status='CONFIRMED'", (tid, cls, str(date)))}


def train_classes(tid, date):
    c = db.conn(); out = []
    for r in c.execute("SELECT * FROM train_classes WHERE train_id=?", (tid,)).fetchall():
        out.append({"cls": r["cls"], "fare": r["fare"], "cap": r["capacity"],
                    "free": r["capacity"] - len(_confirmed(c, tid, r["cls"], date))})
    c.close(); return out


def search(src_id, dst_id, date, cls=None):
    c = db.conn()
    rows = c.execute("""SELECT t.*, a.name sn, b.name dn FROM trains t JOIN stations a ON a.id=t.src_id
        JOIN stations b ON b.id=t.dst_id WHERE t.active=1 AND t.src_id=? AND t.dst_id=?""", (src_id, dst_id)).fetchall()
    c.close()
    out = []
    for r in rows:
        d = dict(r); d["classes"] = [k for k in train_classes(r["id"], date) if not cls or k["cls"] == cls]
        if d["classes"]: out.append(d)
    return out


def get_train(tid):
    c = db.conn()
    r = c.execute("""SELECT t.*, a.name sn, b.name dn FROM trains t JOIN stations a ON a.id=t.src_id
        JOIN stations b ON b.id=t.dst_id WHERE t.id=?""", (tid,)).fetchone()
    c.close(); return dict(r)


def free_seats(tid, cls, date):
    c = db.conn()
    cap = c.execute("SELECT capacity FROM train_classes WHERE train_id=? AND cls=?", (tid, cls)).fetchone()[0]
    taken = _confirmed(c, tid, cls, date); c.close()
    return [s for s in range(1, cap + 1) if s not in taken], cap, taken


# ---------- booking (transactional) ----------
def book(user_id, tid, cls, date, p, seat=None):
    """Confirmed if a seat is free, otherwise waiting list (FIFO by booking id)."""
    c = db.conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT fare, capacity FROM train_classes WHERE train_id=? AND cls=?", (tid, cls)).fetchone()
        if not row: raise ValueError("Invalid train/class.")
        fare, cap = row
        taken = _confirmed(c, tid, cls, date)
        free = [s for s in range(1, cap + 1) if s not in taken]
        if free:
            seat = seat or free[0]
            if seat not in free: raise ValueError(f"Seat {seat} was just booked by someone else. Pick another.")
            status = "CONFIRMED"
        else:
            seat, status = None, "WL"
        while True:
            pnr = "RJ" + str(secrets.randbelow(10**10)).zfill(10)
            if not c.execute("SELECT 1 FROM bookings WHERE pnr=?", (pnr,)).fetchone(): break
        c.execute("""INSERT INTO bookings(pnr,user_id,train_id,cls,journey_date,pname,age,gender,mobile,email,seat_no,status,fare)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (pnr, user_id, tid, cls, str(date), p["name"], p["age"], p["gender"], p["mobile"], p["email"], seat, status, fare))
        c.execute("COMMIT"); return pnr
    except Exception:
        if c.in_transaction: c.execute("ROLLBACK")
        raise
    finally:
        c.close()


# ---------- cancellation + FIFO promotion ----------
def cancel(pnr, user_id=None):
    """Cancels a booking; if it held a seat, promotes the earliest waiting-list booking. Returns promoted PNR or None."""
    c = db.conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        b = c.execute("SELECT * FROM bookings WHERE pnr=?", (pnr,)).fetchone()
        if not b or (user_id is not None and b["user_id"] != user_id): raise ValueError("Booking not found.")
        if b["status"] == "CANCELLED": raise ValueError("Already cancelled.")
        c.execute("UPDATE bookings SET status='CANCELLED', seat_no=NULL WHERE id=?", (b["id"],))
        c.execute("INSERT INTO cancellations(booking_id,prev_status,refund) VALUES(?,?,?)", (b["id"], b["status"], round(b["fare"] * 0.8, 2)))
        promoted = None
        if b["status"] == "CONFIRMED":
            w = c.execute("""SELECT * FROM bookings WHERE train_id=? AND cls=? AND journey_date=? AND status='WL'
                             ORDER BY id LIMIT 1""", (b["train_id"], b["cls"], b["journey_date"])).fetchone()
            if w:
                c.execute("UPDATE bookings SET status='CONFIRMED', seat_no=?, note=? WHERE id=?",
                          (b["seat_no"], "Promoted from waiting list - your ticket is now confirmed!", w["id"]))
                promoted = w["pnr"]
        c.execute("COMMIT"); return promoted
    except Exception:
        if c.in_transaction: c.execute("ROLLBACK")
        raise
    finally:
        c.close()


# ---------- PNR / my bookings ----------
Q = """SELECT b.*, t.number, t.name train, t.dep, t.arr, t.duration, a.name src, d.name dst FROM bookings b
       JOIN trains t ON t.id=b.train_id JOIN stations a ON a.id=t.src_id JOIN stations d ON d.id=t.dst_id """


def _wl(c, r):
    d = dict(r)
    if d["status"] == "WL":
        d["wl_pos"] = c.execute("SELECT COUNT(*) FROM bookings WHERE train_id=? AND cls=? AND journey_date=? AND status='WL' AND id<=?",
                                (d["train_id"], d["cls"], d["journey_date"], d["id"])).fetchone()[0]
    return d


def pnr_status(pnr):
    c = db.conn(); r = c.execute(Q + "WHERE b.pnr=?", (pnr.strip().upper(),)).fetchone()
    out = _wl(c, r) if r else None; c.close(); return out


def user_bookings(uid):
    c = db.conn(); out = [_wl(c, r) for r in c.execute(Q + "WHERE b.user_id=? ORDER BY b.id DESC", (uid,)).fetchall()]; c.close(); return out


# ---------- admin ----------
def all_bookings():
    c = db.conn(); df = pd.read_sql_query(Q + "ORDER BY b.id DESC", c); c.close(); return df


def admin_stats():
    df = all_bookings(); c = db.conn()
    s = {"trains": c.execute("SELECT COUNT(*) FROM trains WHERE active=1").fetchone()[0],
         "passengers": c.execute("SELECT COUNT(*) FROM users WHERE is_admin=0").fetchone()[0]}
    c.close()
    s.update(bookings=len(df), confirmed=int((df.status == "CONFIRMED").sum()), waiting=int((df.status == "WL").sum()),
             cancelled=int((df.status == "CANCELLED").sum()), revenue=float(df[df.status == "CONFIRMED"].fare.sum()))
    return s, df


def add_train(number, name, src_id, dst_id, dep, arr, dur, classes):
    c = db.conn()
    try:
        c.execute("BEGIN")
        tid = c.execute("INSERT INTO trains(number,name,src_id,dst_id,dep,arr,duration) VALUES(?,?,?,?,?,?,?)",
                        (number, name, src_id, dst_id, dep, arr, dur)).lastrowid
        for k, (f, cap) in classes.items(): c.execute("INSERT INTO train_classes VALUES(?,?,?,?)", (tid, k, f, cap))
        c.execute("COMMIT")
    except Exception as e:
        if c.in_transaction: c.execute("ROLLBACK")
        raise ValueError(f"Could not add train: {e}")
    finally:
        c.close()


def delete_train(tid):  # soft delete keeps booking history intact
    c = db.conn(); c.execute("UPDATE trains SET active=0 WHERE id=?", (tid,)); c.close()


def all_trains():
    c = db.conn(); df = pd.read_sql_query("SELECT id, number, name, dep, arr, duration FROM trains WHERE active=1", c); c.close(); return df
