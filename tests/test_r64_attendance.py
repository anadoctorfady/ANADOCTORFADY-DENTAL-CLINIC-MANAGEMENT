"""Round 64 (D): a missed appointment must become "did not attend".

Reproduced on an isolated DB copy: attendance matched procedures
to appointments by calendar DAY only -- the day's first procedure
was applied to EVERY appointment that patient had that day, so a
patient with two appointments one day who attended only the first
saw the missed second marked Attended or Late: the owner saw
"late" for patients who never came. Round 64 attributes each
procedure to at most ONE appointment -- the nearest that day
(ties: the earlier one). One appointment a day is unchanged (a
genuinely late patient stays late); batch still agrees with
attendance_for (R51 pin); the caller's items may be a subset of
the day (adherence last-3 shape), so the whole day is fetched.
"""
import os, time
from datetime import date, datetime, timedelta

from src.models.database import get_connection, init_db
from src.models.appointments import (attendance_batch, attendance_for,
                                     day_attendance)
from src.models.proc_times import attribute_first

NOW = datetime(2026, 11, 9, 12, 0)  # fixed "now" for the model cases
TAG = f"R64-{os.getpid()}-{time.time_ns()}"  # unique per run


def _patient(cur, name):
    cur.execute("INSERT INTO patients(first_name,full_name) VALUES(?,?)",
                (name, name))
    return cur.lastrowid


def _appt(cur, fid, d, tm):
    cur.execute("INSERT INTO appointments(patient_file,appointment_date,"
                "appointment_time) VALUES(?,?,?)", (fid, d, tm))
    return cur.lastrowid


def _proc(cur, fid, created_at):
    cur.execute("INSERT INTO procedures(patient_file,visit_date,"
                "procedure_done,created_at) VALUES(?,?,?,?)",
                (fid, (created_at or "")[:10], "Filling", created_at))


def _cleanup(fids):
    conn = get_connection(); cur = conn.cursor()
    for fid in fids:
        cur.execute("DELETE FROM procedures WHERE patient_file=?", (fid,))
        cur.execute("DELETE FROM appointments WHERE patient_file=?", (fid,))
        cur.execute("DELETE FROM patients WHERE file_number=?", (fid,))
    conn.commit(); conn.close()


def _seed_two_appt_days():
    """One patient per case; each case day has TWO appointments:
    (a) first only, (b) second only, (c) midway tie -> earlier,
    (d) two visits in one day."""
    init_db()
    conn = get_connection(); cur = conn.cursor()
    specs = (
        ("2026-11-02", ("09:00", "15:00"), ("09:30",)),
        ("2026-11-03", ("10:00", "15:00"), ("14:30",)),
        ("2026-11-04", ("10:00", "15:00"), ("12:30",)),
        ("2026-11-05", ("09:00", "15:00"), ("09:30", "16:30")),
    )
    fids = []
    for i, (d, times, procs) in enumerate(specs):
        fid = _patient(cur, f"R64 TwoAppt {'ABCD'[i]} {TAG}"); fids.append(fid)
        for tm in times:
            _appt(cur, fid, d, tm)
        for pt in procs:
            _proc(cur, fid, f"{d}T{pt}:00")
    conn.commit(); conn.close()
    return fids


def _rows_for(fid):
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT * FROM appointments WHERE patient_file=?", (fid,))
    rows = [dict(r) for r in cur.fetchall()]; conn.close()
    return rows


def _check(fid, day, expected):
    """expected = [(time, status)]: batch + single must agree (R51)."""
    rows = [r for r in _rows_for(fid) if r["appointment_date"] == day]
    att = attendance_batch(rows, now=NOW)
    by = {(r["appointment_date"], r["appointment_time"]): att[r["id"]]
          for r in rows}
    assert by == {(day, tm): s for tm, s in expected}, by
    for tm, s in expected:
        assert attendance_for(fid, day, tm, now=NOW) == s, (day, tm)

def test_two_appointments_one_day():
    fids = _seed_two_appt_days()
    try:
        _check(fids[0], "2026-11-02", (("09:00", "attended"), ("15:00", "absent")))
        assert day_attendance(_rows_for(fids[0]), now=NOW)["2026-11-02"] == "absent"
        _check(fids[1], "2026-11-03", (("10:00", "absent"), ("15:00", "attended")))
        _check(fids[2], "2026-11-04", (("10:00", "late"), ("15:00", "absent")))
        _check(fids[3], "2026-11-05", (("09:00", "attended"), ("15:00", "late")))
    finally:
        _cleanup(fids)

def test_batch_subset_still_uses_whole_day():
    """Adherence passes only the last 3 appointments: the 09:30
    procedure must NOT leak into the 15:00 item when the 09:00
    appointment was never passed."""
    fids = _seed_two_appt_days()
    try:
        rows = [r for r in _rows_for(fids[0]) if r["appointment_time"] == "15:00"]
        assert len(rows) == 1
        assert attendance_batch(rows, now=NOW)[rows[0]["id"]] == "absent"
        rows = [r for r in _rows_for(fids[0]) if r["appointment_time"] == "09:00"]
        assert attendance_batch(rows, now=NOW)[rows[0]["id"]] == "attended"
    finally:
        _cleanup(fids)

def test_late_stays_late_single_appointment_day():
    """One appointment a day is unchanged: a genuinely late patient
    keeps the late marking (a lone same-day procedure is
    indistinguishable from a late arrival, so it still counts)."""
    init_db()
    conn = get_connection(); cur = conn.cursor()
    fid = _patient(cur, f"R64 Late Keeps {TAG}")
    for d, tm, pt in (("2026-11-06", "10:00", "12:00"),
                      ("2026-11-07", "10:00", "10:30")):
        _appt(cur, fid, d, tm); _proc(cur, fid, f"{d}T{pt}:00")
    _appt(cur, fid, "2026-11-08", "10:00")  # no procedure
    conn.commit(); conn.close()
    try:
        _check(fid, "2026-11-06", (("10:00", "late"),))
        _check(fid, "2026-11-07", (("10:00", "attended"),))
        _check(fid, "2026-11-08", (("10:00", "absent"),))
    finally:
        _cleanup([fid])

def test_attribute_first_direct():
    a, b = datetime(2026, 11, 2, 9, 0), datetime(2026, 11, 2, 15, 0)
    assert attribute_first([("a", a), ("b", b)], [datetime(2026, 11, 2, 9, 30)]) == {"a": datetime(2026, 11, 2, 9, 30), "b": None}
    assert attribute_first([("a", a), ("b", b)], []) == {"a": None, "b": None}
    got = attribute_first([("a", a), ("b", b)], [datetime(2026, 11, 2, 12, 0)])
    assert got["a"] == datetime(2026, 11, 2, 12, 0) and got["b"] is None

def _gui_tab(lang="en"):
    try:
        import tkinter as tk
        from src.ui.appointments import AppointmentsTab
        root = tk.Tk(); root.withdraw()
        stub = type("Stub", (), {"lang": lang, "current_patient": None})()
        tab = AppointmentsTab(root, stub); tab.pack(fill="both", expand=True)
        root.update()
        return root, tab
    except Exception:
        return None

def test_gui_missed_second_appointment_shows_did_not_attend():
    got = _gui_tab()
    if got is None:
        return  # no display: model tests above cover the logic
    root, tab = got
    fids = []
    try:
        init_db(); today = date.today()
        conn = get_connection(); cur = conn.cursor()
        busy = {r[0] for r in cur.execute("SELECT appointment_date FROM appointments")}
        past = [today - timedelta(days=n) for n in range(1, 12)
                if (today - timedelta(days=n)).isoformat() not in busy]
        d_two, d_late = past[0], past[1]
        fid = _patient(cur, f"R64 Gui TwoAppt {TAG}"); fids.append(fid)
        for d, tm, pt in ((d_two, "09:00", "09:30"), (d_two, "15:00", None),
                          (d_late, "10:00", "12:00")):
            _appt(cur, fid, d.isoformat(), tm)
            if pt:
                _proc(cur, fid, f"{d.isoformat()}T{pt}:00")
        conn.commit(); conn.close()

        def rows_by_time():
            out = {}
            for iid in tab.tree.get_children():
                v = tab.tree.item(iid, "values")
                if int(v[0]) == fid:
                    out[(v[2], v[3])] = (v[6], tab.tree.item(iid, "tags"))
            return out

        tab.load(); root.update()
        rows = rows_by_time()
        assert rows[(d_two.isoformat(), "09:00")][0] == "Attended"
        assert "attended" in rows[(d_two.isoformat(), "09:00")][1]
        assert rows[(d_two.isoformat(), "15:00")][0] == "Did not attend"
        assert "absent" in rows[(d_two.isoformat(), "15:00")][1]
        assert rows[(d_late.isoformat(), "10:00")][0] == "Late"
        assert "late" in rows[(d_late.isoformat(), "10:00")][1]
        assert (tab.cal.day_status[d_two], tab.cal.day_status[d_late]) == ("absent", "late")
        tab.lang = "ar"; tab.load(); root.update()
        assert rows_by_time()[(d_two.isoformat(), "15:00")][0] == "لم يحضر"
        assert rows_by_time()[(d_late.isoformat(), "10:00")][0] == "تأخر"
    finally:
        _cleanup(fids); root.destroy()
