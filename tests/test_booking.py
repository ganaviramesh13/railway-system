import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from database import db
db.DB = pathlib.Path(tempfile.mkdtemp()) / "test.db"
from backend import services as S
import pytest
db.init_db()
P = dict(name="A", age=30, gender="Male", mobile="9876543210", email="a@b.com")
D = "2030-01-01"


def test_duplicate_seat_rejected():
    S.register("T", "t@t.com", "secret1"); u = S.login("t@t.com", "secret1")["id"]
    S.book(u, 1, "SL", D, P, seat=5)
    with pytest.raises(ValueError):
        S.book(u, 1, "SL", D, P, seat=5)


def test_fifo_waiting_list_promotion():
    u = S.login("t@t.com", "secret1")["id"]
    pnrs = [S.book(u, 1, "2A", D, P) for _ in range(6)]   # fills all 6 seats
    w1, w2 = S.book(u, 1, "2A", D, P), S.book(u, 1, "2A", D, P)
    assert S.pnr_status(w1)["wl_pos"] == 1 and S.pnr_status(w2)["wl_pos"] == 2
    assert S.cancel(pnrs[2], u) == w1                      # earliest waiting passenger promoted
    b = S.pnr_status(w1); assert b["status"] == "CONFIRMED" and b["seat_no"] == 3
    assert S.pnr_status(w2)["wl_pos"] == 1
    assert S.pnr_status(pnrs[2])["status"] == "CANCELLED"
