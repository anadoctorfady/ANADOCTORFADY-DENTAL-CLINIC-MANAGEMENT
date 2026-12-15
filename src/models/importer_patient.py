"""Patient half of the النواجذ import write: source row ->
patients-table row, the pre-existing-patient index behind the
name+mobile duplicate rule, and the patient import loop (already-
imported / soft-deleted / duplicate-attach / new). Split from
importer_write.py for the 200-line rule."""
from src.models import importer_ledger as ledger
from src.models.importer_core import parse_date
from src.models.patient_norms import (norm_name, phones_match,
                                      refresh_norms)


def _s(value):
    return "" if value is None else str(value).strip()  # clean text


def _existing_index(conn):
    """name key -> [(file_number, [phones])] for alive patients."""
    idx = {}
    for r in conn.execute(
            "SELECT file_number, first_name, father_name, last_name,"
            " mobile1, mobile2, emergency_phone FROM patients "
            "WHERE COALESCE(deleted,0)=0"):
        key = (norm_name(r[1]), norm_name(r[2]), norm_name(r[3]))
        idx.setdefault(key, []).append(
            (r[0], [p for p in r[4:7] if p]))
    return idx


def _duplicate_fid(idx, first, father, last, mobile):
    """Existing patient with same name + matching mobile, or None.
    First match wins when several share name+mobile (documented:
    the duplicate rule already treats them as the same person)."""
    if not mobile:
        return None
    key = (norm_name(first), norm_name(father), norm_name(last))
    for fid, phones in idx.get(key, []):
        if any(phones_match(mobile, p) for p in phones):
            return fid
    return None


def _is_duplicate(idx, first, father, last, mobile):
    return _duplicate_fid(idx, first, father, last, mobile) is not None


def _record_keys(conn, keys, pid, fid, now, created=0):
    for key in keys:
        if key:
            ledger.record(conn, key, "info", pid, "patients", fid,
                          now, created=created)


def _orig_batch(conn, fid, fallback):
    """Original import batch of an already-imported patient, so
    a newly-seen key variant (e.g. a mobile that appeared in a
    newer backup) joins that batch instead of forming a phantom
    latest batch on a no-op re-import."""
    got = conn.execute(
        "SELECT MIN(imported_at) FROM import_ledger WHERE "
        "target_table='patients' AND target_id=?",
        (fid,)).fetchone()
    return got[0] if got and got[0] else fallback


def import_patients(conn, data, stats, today, now):
    """Resolve/create every info patient. Returns (fid_by_pid,
    visit_by_pid); pids absent from the map have their money rows
    counted as orphans by the caller (soft-deleted imports)."""
    from src.utils.nationalities import default_nationality_en
    idx = _existing_index(conn)
    from src.models.file_numbers import next_file_number
    next_fid = next_file_number(conn)  # contiguous numbers
    fid_by_pid, visit_by_pid = {}, {}
    for row in data.get("info", []):
        pid = _s(row.get("id"))
        first = _s(row.get("fname"))
        father, last = _s(row.get("midname")), _s(row.get("lastname"))
        mobile = _s(row.get("mobile"))
        keys = ledger.patient_keys(row)
        state = ledger.resolve_patient_state(conn, row)
        if state and state[0] == "deleted":
            # Imported before, soft-deleted since: recreating
            # would duplicate their money. Count and move on;
            # treatments/payments stay unimported (orphan count).
            stats["already_patients"] += 1
            stats["deleted_patients_skipped"] += 1
            continue
        if state:  # already imported: attach new rows here
            fid = state[1]
            fid_by_pid[pid] = fid
            visit_by_pid[pid] = parse_date(row.get("visit_date"))
            _record_keys(conn, keys, pid, fid,
                         _orig_batch(conn, fid, now))
            if mobile:
                cur = conn.execute(
                    "UPDATE patients SET mobile1=? WHERE "
                    "file_number=? AND COALESCE(mobile1,'')=''",
                    (mobile, fid))
                if cur.rowcount:
                    refresh_norms(conn, fid)
            stats["already_patients"] += 1
            continue
        dup = _duplicate_fid(idx, first, father, last, mobile)
        if dup is not None:
            # Pre-existing patient (never imported): attach their
            # treatments/payments/images to them instead of
            # orphaning the money forever; ledger-recorded, so a
            # re-import resolves here directly.
            fid_by_pid[pid] = dup
            visit_by_pid[pid] = parse_date(row.get("visit_date"))
            _record_keys(conn, keys, pid, dup, now)
            stats["skipped_duplicates"].append(
                " ".join(p for p in (first, father, last) if p))
            stats["duplicates_attached"] += 1
            continue
        pdata, approx = _patient_row(
            row, today, default_nationality_en())
        if approx:
            stats["approx_birth"] += 1
        cols = list(pdata)
        fid = next_fid; next_fid += 1
        conn.execute(
            "INSERT INTO patients(file_number, %s, created_at, "
            "updated_at) VALUES(%s)" % (
                ", ".join(cols),
                ", ".join("?" * (len(cols) + 3))),
            [fid] + [pdata[c] for c in cols] + [now, now])
        refresh_norms(conn, fid)
        _record_keys(conn, keys, pid, fid, now, created=1)
        fid_by_pid[pid] = fid
        visit_by_pid[pid] = parse_date(row.get("visit_date"))
        key = (norm_name(first), norm_name(father), norm_name(last))
        idx.setdefault(key, []).append((fid, [mobile] if mobile else []))
        stats["patients"] += 1
    return fid_by_pid, visit_by_pid


def _patient_row(row, today, nationality):
    first, father = _s(row.get("fname")), _s(row.get("midname"))
    last = _s(row.get("lastname"))
    birth, approx = "", False
    try:
        age = int(float(row.get("age")))
    except (TypeError, ValueError):
        age = None
    if age is not None and 0 <= age <= 120:
        birth = "%04d-01-01" % (today.year - age)
        approx = True
    ages = {"birth_date_hijri": "", "age_years": 0, "age_months": 0,
            "age_days": 0, "age_total_days": 0, "age_hijri_years": 0,
            "age_hijri_months": 0, "age_hijri_days": 0}
    if birth:
        try:
            from src.utils.hijri_age import get_all_ages
            info = get_all_ages(birth)
            g, h = info["greg_age"], info["hijri_age"]
            ages = {"birth_date_hijri": info["hijri_formatted"],
                    "age_years": g["years"], "age_months": g["months"],
                    "age_days": g["days"],
                    "age_total_days": g["total_days"],
                    "age_hijri_years": h["years"],
                    "age_hijri_months": h["months"],
                    "age_hijri_days": h["days"]}
        except Exception:
            pass
    data = {"first_name": first, "father_name": father,
            "grand_name": "", "last_name": last,
            "full_name": " ".join(p for p in (first, father, last)
                                  if p),
            "birth_date_greg": birth,
            "mobile1": _s(row.get("mobile")), "mobile2": "",
            "emergency_phone": _s(row.get("linephone")),
            "address": _s(row.get("address")),
            "nationality": nationality,
            "current_medications": "", "allergies": "",
            "diseases": _s(row.get("health_st"))}
    data.update(ages)
    return data, approx
