"""Batched procedure lookups for attendance (Round 51) + per-appointment
attribution (Round 64).

attendance_batch used to run one SQL query per (patient, day)
pair -- ~500 queries for one appointments-board load, ~1000 with
the duplicate day_attendance pass. proc_list_map answers for a
whole set of pairs with a handful of chunked queries instead
(files x days, chunked by 400 bind variables each).

Round 64: the day's FIRST procedure used to be applied to EVERY
appointment that patient had that day, so a procedure written for
one visit marked a second, missed appointment the same day
attended (procedure before it) or late (procedure >1h after it) --
the owner saw "late" for patients who never came. Now each
procedure is attributed to at most ONE appointment -- the nearest
that day (attribute_first) -- and an appointment is classified
from its EARLIEST attributed procedure. One appointment a day
behaves exactly as before (every procedure attributes to it).
No distance cap: a procedure hours BEFORE still counts (R18
case d) and a genuinely late arrival stays late however late.
first_proc_map is kept for the R51 contract (earliest per pair).
"""
_CHUNK = 400


def proc_list_map(cur, todo_values, proc_dt):
    """{(file_number, 'YYYY-MM-DD'): sorted [procedure datetimes]}
    for the requested pairs; pairs without a parseable procedure
    that day are absent from the result. todo_values items are
    (file_number, date_str, appointment_dt) triples as built by
    attendance_batch (the appointment time is not needed here)."""
    pairs = {(f, d) for f, d, _a in todo_values}
    if not pairs:
        return {}
    files = sorted({f for f, _d in pairs})
    days = sorted({d for _f, d in pairs})
    best = {}
    for i in range(0, len(files), _CHUNK):
        fpart = files[i:i + _CHUNK]
        fph = ",".join("?" * len(fpart))
        for j in range(0, len(days), _CHUNK):
            dpart = days[j:j + _CHUNK]
            dph = ",".join("?" * len(dpart))
            cur.execute(
                "SELECT patient_file, created_at FROM procedures"
                f" WHERE patient_file IN ({fph})"
                f" AND substr(created_at,1,10) IN ({dph})",
                (*fpart, *dpart))
            for f, ca in cur.fetchall():
                key = (f, str(ca)[:10])
                if key not in pairs:
                    continue
                dt = proc_dt(ca)
                if dt is not None:
                    best.setdefault(key, []).append(dt)
    return {k: sorted(v) for k, v in best.items()}


def first_proc_map(cur, todo_values, proc_dt):
    """{(file_number, 'YYYY-MM-DD'): earliest procedure datetime}
    for the requested pairs; pairs without a parseable procedure
    that day are absent from the result. Kept for the R51
    contract; attendance now uses proc_list_map (R64)."""
    return {k: v[0]
            for k, v in proc_list_map(cur, todo_values, proc_dt).items()}


def day_appts_map(cur, todo_values, appt_dt):
    """{(file_number, 'YYYY-MM-DD'): [(row_id, appt_dt)]} for every
    appointment of the requested (patient, day) pairs -- the
    caller's items may be a subset (adherence passes only the last
    3; the board caps at 500 rows), but a procedure belongs to the
    NEAREST appointment of the whole day. Same chunked files x
    days shape as proc_list_map; rows with an unparseable time
    are skipped (their own classification stays pending)."""
    pairs = {(f, d) for f, d, _a in todo_values}
    if not pairs:
        return {}
    files = sorted({f for f, _d in pairs})
    days = sorted({d for _f, d in pairs})
    out = {}
    for i in range(0, len(files), _CHUNK):
        fpart = files[i:i + _CHUNK]
        fph = ",".join("?" * len(fpart))
        for j in range(0, len(days), _CHUNK):
            dpart = days[j:j + _CHUNK]
            dph = ",".join("?" * len(dpart))
            cur.execute(
                "SELECT id, patient_file, appointment_date, appointment_time"
                " FROM appointments"
                f" WHERE patient_file IN ({fph})"
                f" AND substr(appointment_date,1,10) IN ({dph})"
                " ORDER BY appointment_time, id",
                (*fpart, *dpart))
            for rid, f, dstr, tm in cur.fetchall():
                key = (f, str(dstr)[:10])
                if key not in pairs:
                    continue
                dt = appt_dt(dstr, tm)
                if dt is not None:
                    out.setdefault(key, []).append((rid, dt))
    return out


def slots_for(db_slots, key, appt_dt):
    """([(slot_id, appt_dt)], answering slot_id) for one day: the
    DB row with that id -- or, for an id-less item, the row at the
    same time -- else a slot of its own. (A caller's item may not
    be a stored row, and the day fetch may hold rows the caller
    never passed; both still shape the attribution.)"""
    slots = list(db_slots)
    if isinstance(key, tuple):
        for rid, dt in db_slots:
            if dt == appt_dt:
                return slots, rid
    elif any(rid == key for rid, _dt in db_slots):
        return slots, key
    return slots + [(key, appt_dt)], key


def attribute_first(pairs, procs):
    """{slot_id: earliest attributed procedure or None} for one
    (patient, day). `pairs` = [(slot_id, appt_dt)] of EVERY
    appointment that day; each procedure goes to the NEAREST
    appointment (ties -> the earlier one, then the lower slot
    id), so one visit's procedure can no longer mark a second,
    missed appointment attended/late. An appointment is then
    classified from its EARLIEST attributed procedure."""
    ordered = sorted(pairs, key=lambda kp: (kp[1], str(kp[0])))
    owned = {k: [] for k, _a in ordered}
    for p in sorted(procs):
        if not ordered:
            break
        key, _a = min(ordered,
                      key=lambda kp: (abs(p - kp[1]), kp[1], str(kp[0])))
        owned[key].append(p)
    return {k: (min(v) if v else None) for k, v in owned.items()}


def attribute_for(cur, patient_file, date_str, time_str, appt_dt,
                  proc_dt, appt_parse, has_col):
    """First procedure attributed to ONE appointment (identified by
    its (file, date, time) triple) among the day's appointments,
    else None. Single-pair path (attendance_for); the batch path
    runs the same attribution over day_appts_map + proc_list_map
    directly, so the two agree (R51 pin)."""
    dstr = str(date_str)[:10]
    pair = [(patient_file, dstr, appt_dt)]
    slots, mine = slots_for(
        day_appts_map(cur, pair, appt_parse).get((patient_file, dstr), []),
        (patient_file, dstr, time_str), appt_dt)
    procs = proc_list_map(cur, pair, proc_dt).get(
        (patient_file, dstr), []) if has_col else []
    return attribute_first(slots, procs)[mine]
