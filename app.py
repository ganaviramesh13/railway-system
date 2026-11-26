"""Railway Journey Hub - Streamlit frontend. All data goes through backend/services.py."""
import datetime as dt
import streamlit as st
import streamlit.components.v1 as components
from database.db import init_db
from backend import services as S
from frontend.styles import CSS
from utils.validators import validate_passenger

st.set_page_config("Railway Journey Hub", "🚆", layout="wide")
init_db()
st.markdown(CSS, unsafe_allow_html=True)
ss = st.session_state
for k, v in {"page": "home", "user": None, "sel": [], "sel_key": None, "jd": dt.date.today()}.items():
    ss.setdefault(k, v)
ST = S.stations(); NAMES = list(ST)
ss.setdefault("frm", NAMES[0]); ss.setdefault("to", NAMES[1])


def go(page, **kw): ss.page = page; ss.update(kw)
def swap(): ss.frm, ss.to = ss.to, ss.frm
def badge(s): return f'<span class="badge {s}">{"WAITING LIST" if s == "WL" else s}</span>'


def nav():
    c = st.columns([3, 1, 1, 1.3, 1.2, 1.2])
    c[0].markdown('<div class="brand"><span>🚆</span>Railway Journey Hub</div>', unsafe_allow_html=True)
    c[1].button("Home", on_click=go, args=("home",), use_container_width=True)
    c[2].button("PNR Status", on_click=go, args=("pnr",), use_container_width=True)
    c[3].button("My Bookings", on_click=go, args=("bookings",), use_container_width=True)
    if ss.user:
        if ss.user["is_admin"]: c[4].button("Admin", on_click=go, args=("admin",), use_container_width=True)
        c[5].button(f"Logout ({ss.user['name'].split()[0]})", on_click=lambda: (ss.update(user=None), go("home")), use_container_width=True)
    else:
        c[4].button("Admin Login", on_click=go, args=("login",), use_container_width=True)
        c[5].button("Login / Register", on_click=go, args=("login",), type="primary", use_container_width=True)


def page_login():
    st.subheader("Welcome back")
    t1, t2 = st.tabs(["Login", "Register"])
    with t1, st.form("lf"):
        e = st.text_input("Email"); p = st.text_input("Password", type="password")
        st.caption("Demo admin: admin@rjh.com / admin123")
        if st.form_submit_button("Login", type="primary"):
            u = S.login(e, p)
            if u: ss.user = u; go("admin" if u["is_admin"] else "home"); st.rerun()
            else: st.error("Invalid email or password.")
    with t2, st.form("rf"):
        n = st.text_input("Full name"); e2 = st.text_input("Email "); p2 = st.text_input("Password (6+ chars)", type="password")
        if st.form_submit_button("Create account", type="primary"):
            try: S.register(n, e2, p2); st.success("Registered! Now log in.")
            except ValueError as x: st.error(str(x))


def page_home():
    st.markdown('<div class="hero"><h1>Your Journey Begins Here</h1><p>Discover trains, explore destinations, and book your next journey with ease.</p></div>', unsafe_allow_html=True)
    with st.container(border=True):
        a, b, c, d, e = st.columns([3, .7, 3, 2.2, 2.2], vertical_alignment="bottom")
        a.selectbox("From", NAMES, key="frm"); b.button("⇄", on_click=swap, help="Swap stations")
        c.selectbox("To", NAMES, key="to"); d.date_input("Journey date", key="jd", min_value=dt.date.today())
        d2 = e.selectbox("Class", ["Any", "SL", "3A", "2A"], key="cls")
        if st.button("Search Trains", type="primary", use_container_width=True):
            if ss.frm == ss.to: st.error("Source and destination must differ.")
            else: go("results"); st.rerun()
    st.markdown("### Popular routes")
    r = st.columns(5)
    for i, (s, t) in enumerate([("Mysuru", "Bengaluru"), ("Bengaluru", "Chennai"), ("Mysuru", "Hubballi"), ("Bengaluru", "Hyderabad"), ("Chennai", "Mumbai")]):
        r[i].button(f"{s} → {t}", key=f"pr{i}", on_click=lambda s=s, t=t: (ss.update(frm=s, to=t), go("results")), use_container_width=True)
    st.markdown("### Why Railway Journey Hub?")
    f = st.columns(3)
    for col, (h, t) in zip(f, [("🎟️ Instant PNR", "Unique PNR for every booking."), ("🔁 Smart waiting list", "First-in, first-out auto promotion."), ("💺 Pick your seat", "Live seat map, no double booking.")]):
        with col.container(border=True): st.markdown(f"**{h}**"); st.caption(t)
    st.caption("Railway Journey Hub is a college project using demo data - not connected to Indian Railways.")


def page_results():
    st.button("← Modify search", on_click=go, args=("home",))
    cls = None if ss.cls == "Any" else ss.cls
    res = S.search(ST[ss.frm], ST[ss.to], ss.jd, cls)
    st.subheader(f"{ss.frm} → {ss.to} · {ss.jd:%d %b %Y}")
    if not res: st.info("No trains found for this route/class.")
    for t in res:
        with st.container(border=True):
            c = st.columns([3, 2, 2, 3, 2])
            c[0].markdown(f'<div class="tname">{t["name"]}</div><div class="muted">Train #{t["number"]}</div>', unsafe_allow_html=True)
            c[1].markdown(f'<div class="time">{t["dep"]}</div><div class="muted">{t["sn"]}</div>', unsafe_allow_html=True)
            c[2].markdown(f'<div class="time">{t["arr"]}</div><div class="muted">{t["dn"]} · {t["duration"]}</div>', unsafe_allow_html=True)
            c[3].markdown("<br>".join(f'**{k["cls"]}** ₹{k["fare"]:.0f} · ' + (f'{k["free"]} seats' if k["free"] else "WL open") for k in t["classes"]), unsafe_allow_html=True)
            c[4].button("Book Now", key=f"b{t['id']}", type="primary", on_click=go, args=("book",), kwargs={"train": t["id"]}, use_container_width=True)
            with st.expander("View Details"):
                st.write(f"**Route:** {t['sn']} ({t['dep']}) → {t['dn']} ({t['arr']}) · Runs daily · Duration {t['duration']}")
                st.dataframe([{"Class": k["cls"], "Fare (₹)": k["fare"], "Total seats": k["cap"], "Available": k["free"]} for k in t["classes"]], hide_index=True)


def page_book():
    if not ss.user:
        st.warning("Please log in to book tickets."); st.button("Login / Register", on_click=go, args=("login",), type="primary"); return
    t = S.get_train(ss.train); ks = S.train_classes(t["id"], ss.jd)
    st.button("← Back to results", on_click=go, args=("results",))
    st.subheader(f"{t['name']} (#{t['number']})")
    cls = st.radio("Travel class", [k["cls"] for k in ks], horizontal=True, format_func=lambda x: f"{x} · ₹{next(k['fare'] for k in ks if k['cls']==x):.0f}")
    fare = next(k["fare"] for k in ks if k["cls"] == cls)
    if ss.sel_key != (t["id"], cls): ss.sel, ss.sel_key = [], (t["id"], cls)
    free, cap, taken = S.free_seats(t["id"], cls, ss.jd)
    left, right = st.columns([3, 2])
    with left, st.container(border=True):
        st.markdown("**Choose your seat** &nbsp; 🟩 Available &nbsp; 🟥 Booked &nbsp; 🟧 Selected")
        if not free: st.warning("All seats are booked. You can join the **waiting list** (FIFO order).")
        for row in range(0, cap, 4):
            cols = st.columns(4)
            for i, n in enumerate(range(row + 1, min(row + 5, cap + 1))):
                if n in taken: cols[i].button(f"🟥 {n}", key=f"s{n}", disabled=True, use_container_width=True)
                else:
                    sel = ss.sel == [n]
                    cols[i].button(f"{'🟧' if sel else '🟩'} {n}", key=f"s{n}", use_container_width=True,
                                   on_click=lambda n=n: ss.update(sel=[] if ss.sel == [n] else [n]))
    with right, st.container(border=True):
        st.markdown(f"**Passenger details**  \n{t['sn']} → {t['dn']} · {ss.jd:%d %b %Y} · {cls}")
        with st.form("pf"):
            nm = st.text_input("Passenger name"); ag = st.number_input("Age", 1, 120, 25)
            gd = st.selectbox("Gender", ["Male", "Female", "Other"]); mb = st.text_input("Mobile number")
            em = st.text_input("Email", value=ss.user and "")
            seat = ss.sel[0] if ss.sel else None
            st.info(f"Seat: **{seat if seat else ('Auto-assign' if free else 'Waiting list')}** · Fare: **₹{fare:.0f}**")
            if st.form_submit_button("Confirm Booking (simulated payment)", type="primary", use_container_width=True):
                errs = validate_passenger(nm, ag, mb, em)
                if errs: [st.error(e) for e in errs]
                else:
                    try:
                        pnr = S.book(ss.user["id"], t["id"], cls, ss.jd, dict(name=nm, age=ag, gender=gd, mobile=mb, email=em), seat)
                        ss.sel = []; go("ticket", pnr=pnr); st.rerun()
                    except ValueError as x: st.error(str(x))


def ticket_card(b):
    seat = f"Seat {b['seat_no']}" if b["seat_no"] else (f"WL #{b['wl_pos']}" if b["status"] == "WL" else "—")
    st.markdown(f"""<div class="ticket"><b style="color:#0b2a5b">🚆 Railway Journey Hub — E-Ticket</b> &nbsp; {badge(b['status'])}
    <h3>PNR: {b['pnr']}</h3><div class="tname">{b['train']} (#{b['number']})</div>
    <p>{b['src']} <b>{b['dep']}</b> → {b['dst']} <b>{b['arr']}</b> · {b['duration']} · {b['journey_date']}</p>
    <p>Passenger: <b>{b['pname']}</b> ({b['age']}, {b['gender']}) · Class {b['cls']} · <b>{seat}</b> · Coach 1</p>
    <p class="fare">Total fare ₹{b['fare']:.0f}</p>{'<p>🔔 '+b['note']+'</p>' if b['note'] else ''}</div>""", unsafe_allow_html=True)


def ticket_text(b):
    return (f"RAILWAY JOURNEY HUB - E-TICKET\nPNR: {b['pnr']}\nStatus: {b['status']}\nTrain: {b['train']} #{b['number']}\n"
            f"{b['src']} {b['dep']} -> {b['dst']} {b['arr']}\nDate: {b['journey_date']}\nPassenger: {b['pname']} ({b['age']}/{b['gender']})\n"
            f"Class: {b['cls']}  Seat: {b['seat_no'] or 'WL'}\nFare: Rs {b['fare']:.0f}\n(Demo project ticket)")


def page_ticket():
    b = S.pnr_status(ss.pnr)
    if b["status"] == "WL": st.warning(f"Seats are full. You are on the waiting list at position {b['wl_pos']}.")
    else: st.success("Booking confirmed! (Payment simulated)")
    ticket_card(b)
    c = st.columns(4)
    c[0].download_button("Download Ticket", ticket_text(b), f"{b['pnr']}.txt", use_container_width=True)
    with c[1]: components.html('<button onclick="window.parent.print()" style="padding:8px;width:100%;border-radius:8px;border:1px solid #ccc;background:#fff;cursor:pointer">Print Ticket</button>', height=45)
    c[2].button("My Bookings", on_click=go, args=("bookings",), use_container_width=True)
    c[3].button("Home", on_click=go, args=("home",), use_container_width=True)


def page_pnr():
    st.subheader("PNR Status")
    q = st.text_input("Enter PNR", value=ss.get("pnr", ""), placeholder="RJ0123456789")
    if q:
        b = S.pnr_status(q)
        if b: ticket_card(b)
        else: st.error("PNR not found.")


def page_bookings():
    if not ss.user:
        st.warning("Please log in."); st.button("Login", on_click=go, args=("login",), type="primary"); return
    st.subheader("My Bookings")
    bs = S.user_bookings(ss.user["id"]); today = str(dt.date.today())
    tabs = st.tabs(["Upcoming", "Previous", "Cancelled"])
    groups = [[b for b in bs if b["status"] != "CANCELLED" and b["journey_date"] >= today],
              [b for b in bs if b["status"] != "CANCELLED" and b["journey_date"] < today],
              [b for b in bs if b["status"] == "CANCELLED"]]
    for tab, g in zip(tabs, groups):
        with tab:
            if not g: st.caption("Nothing here yet.")
            for b in g:
                with st.container(border=True):
                    c = st.columns([4, 2, 2, 2])
                    c[0].markdown(f'**{b["train"]}** · {b["src"]} → {b["dst"]}  \n<span class="muted">{b["journey_date"]} · {b["cls"]} · PNR {b["pnr"]}</span>' + (f'  \n🔔 {b["note"]}' if b["note"] else ""), unsafe_allow_html=True)
                    c[1].markdown(badge(b["status"]) + (f' #{b["wl_pos"]}' if b["status"] == "WL" else ""), unsafe_allow_html=True)
                    c[2].button("View Ticket", key=f"v{b['pnr']}", on_click=go, args=("ticket",), kwargs={"pnr": b["pnr"]})
                    if b["status"] != "CANCELLED":
                        with c[3].popover("Cancel"):
                            st.write("Cancel this ticket? Refund: 80% of fare.")
                            if st.button("Yes, cancel", key=f"c{b['pnr']}", type="primary"):
                                try:
                                    p = S.cancel(b["pnr"], ss.user["id"]); st.success("Cancelled." + (f" Waiting-list ticket {p} promoted." if p else "")); st.rerun()
                                except ValueError as x: st.error(str(x))


def page_admin():
    if not (ss.user and ss.user["is_admin"]): st.error("Admin access only."); return
    s, df = S.admin_stats()
    st.subheader("Admin Dashboard")
    m = st.columns(6)
    for col, (l, v) in zip(m, [("Trains", s["trains"]), ("Passengers", s["passengers"]), ("Bookings", s["bookings"]), ("Confirmed", s["confirmed"]), ("Waiting", s["waiting"]), ("Cancelled", s["cancelled"])]):
        col.metric(l, v)
    st.metric("Revenue (confirmed)", f"₹{s['revenue']:.0f}")
    t1, t2, t3 = st.tabs(["Reports", "Bookings", "Manage Trains"])
    with t1:
        if df.empty: st.info("No bookings yet.")
        else:
            a, b = st.columns(2)
            a.markdown("**Status distribution**"); a.bar_chart(df.status.value_counts())
            b.markdown("**Daily bookings**"); b.line_chart(df.assign(d=df.created_at.str[:10]).groupby("d").size())
            st.markdown("**Train-wise reservations**"); st.bar_chart(df.groupby("train").size())
    with t2:
        q = st.text_input("Search by PNR or passenger name")
        v = df[df.pnr.str.contains(q.upper()) | df.pname.str.contains(q, case=False)] if q else df
        st.dataframe(v[["pnr", "pname", "train", "journey_date", "cls", "seat_no", "status", "fare"]], hide_index=True, use_container_width=True)
    with t3:
        st.dataframe(S.all_trains(), hide_index=True, use_container_width=True)
        with st.form("at"):
            st.markdown("**Add train**")
            c = st.columns(3); no = c[0].text_input("Number"); nm = c[1].text_input("Name"); du = c[2].text_input("Duration", "3h 00m")
            c = st.columns(4); sr = c[0].selectbox("From", NAMES); ds = c[1].selectbox("To", NAMES, index=1); dp = c[2].text_input("Departs", "08:00"); ar = c[3].text_input("Arrives", "11:00")
            c = st.columns(3); cl = {}
            for col, (k, f) in zip(c, [("SL", 350), ("3A", 900), ("2A", 1300)]):
                fr = col.number_input(f"{k} fare", 1, 20000, f); cp = col.number_input(f"{k} seats", 1, 100, 10); cl[k] = (fr, cp)
            if st.form_submit_button("Add train", type="primary"):
                try:
                    if sr == ds or not no or not nm: raise ValueError("Fill number, name and different stations.")
                    S.add_train(no, nm, ST[sr], ST[ds], dp, ar, du, cl); st.success("Train added."); st.rerun()
                except ValueError as x: st.error(str(x))
        tr = S.all_trains()
        d = st.selectbox("Delete train", tr.id, format_func=lambda i: tr[tr.id == i].name.iloc[0])
        if st.button("Delete selected train"): S.delete_train(d); st.rerun()


nav()
{"home": page_home, "login": page_login, "results": page_results, "book": page_book, "ticket": page_ticket,
 "pnr": page_pnr, "bookings": page_bookings, "admin": page_admin}[ss.page]()
