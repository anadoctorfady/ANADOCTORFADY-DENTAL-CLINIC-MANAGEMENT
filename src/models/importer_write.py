"""write النواجذ rows into ANADOCTORFADY (one transaction,
caller-owned; never commits here, so failure rolls all back).
Mapping info -> patients (grandfather empty,
age -> approx birth 1 Jan, linephone -> emergency_phone, health_st
-> diseases); Treatment (proposed) -> procedure + session row
total=price paid=0, note marks proposed; current_treat (completed)
-> standalone payment, note carries text + tooth. Balance stays
exactly sum(price) - sum(paid); report proves it per patient.
Duplicates (name + mobile) skipped; users never imported.
Re-import is idempotent via importer_ledger: already-imported
rows (phoneless patients included) skip, new rows import."""
from datetime import datetime

from src.config.strings import t
from src.models import importer_ledger as ledger
from src.models.importer_core import money, parse_date, parse_teeth
from src.models.importer_patient import _s, import_patients
from src.models.session_money import _insert_money


def write_nawajidh(conn, data, lang="en", entered_by="",
                   today=None, scans_dir=None, stats=None):
    """Insert everything on `conn` (no commit). Returns stats;
    a caller-supplied stats dict is filled in place so its _files
    list survives a mid-write failure for rollback cleanup."""
    today = today or datetime.now().date()
    today_iso = today.isoformat()
    now = datetime.now().isoformat()
    from src.models.currency import default_currency
    base = default_currency()
    stats = {} if stats is None else stats
    stats.update({"batch": now, "patients": 0, "skipped_duplicates": [],
             "sessions": 0, "payments": 0, "expenses": 0,
             "lab_expenses": 0, "templates_added": 0,
             "templates_skipped": 0, "images": 0,
             "images_unknown_format": 0, "approx_birth": 0,
             "date_fallbacks": 0, "invalid_teeth": 0,
             "proposed_dated_by_completed": 0,
             "proposed_dated_fallback": 0,
             "orphan_rows": 0, "price_lists": [],
             "balances": [], "_files": [], "_sync": [],
             "already_patients": 0, "already_sessions": 0,
             "already_payments": 0, "already_expenses": 0,
             "already_lab_expenses": 0, "already_images": 0,
             "duplicates_attached": 0,
             "deleted_patients_skipped": 0, "healed_sessions": 0,
             "sync_queue_failed": 0})
    ledger.ensure_ledger(conn)
    occ = ledger.Occurrences()
    proposed = {}
    for row in data.get("Treatment", []):
        proposed.setdefault(_s(row.get("pid")), []).append(row)
    completed = {}
    for row in data.get("current_treat", []):
        completed.setdefault(_s(row.get("pid")), []).append(row)

    # item E a proposed treatment has no
    # date of its own -- it is the per-tooth cost plan. Date it by
    # the patient's LATEST completed treat_date, never today when
    # completed work exists; visit_date, then import date, only
    # when the patient has no completed treatment.
    latest_done = {}
    for pid, rows in completed.items():
        dates = [d for d in (parse_date(r.get("treat_date"))
                             for r in rows) if d]
        if dates:
            latest_done[pid] = max(dates)

    fid_by_pid, visit_by_pid = import_patients(
        conn, data, stats, today, now)

    for pid, rows in proposed.items():
        fid = fid_by_pid.get(pid)
        if fid is None:
            stats["orphan_rows"] += len(rows)
            continue
        for row in rows:
            lkey = occ.next(ledger.row_key(
                "Treatment", row, row.get("tooth"),
                row.get("price"), row.get("treatment")))
            if ledger.already_imported(conn, lkey, "financials",
                                       fid):
                stats["already_sessions"] += 1
                continue
            codes, leftover = parse_teeth(row.get("tooth"))
            tooth = ",".join(str(c) for c in codes)
            if not codes and _s(row.get("tooth")):
                stats["invalid_teeth"] += 1
            if latest_done.get(pid):
                date = latest_done[pid]
                stats["proposed_dated_by_completed"] += 1
            else:
                date = visit_by_pid.get(pid) or today_iso
                stats["proposed_dated_fallback"] += 1
            text = _s(row.get("treatment"))
            note = t("import.proposed_note", lang)
            if _s(row.get("tooth")) and (not codes or leftover):
                # Raw value preserved when it held more than the
                # parsed codes (junk / odd leftover / no code).
                note += " (%s %s)" % (t("import.tooth_word", lang),
                                      _s(row.get("tooth")))
            # Heal check: a deleted financial row re-imports its
            # money, but the procedure must not duplicate.
            if ledger.existing_target(conn, lkey, "procedures",
                                      fid) is None:
                cur = conn.execute(
                    "INSERT INTO procedures(patient_file, "
                    "visit_date, tooth_number, procedure_done, "
                    "notes, author, created_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (fid, date, tooth, text, note,
                     entered_by, now))
                ledger.record(conn, lkey, "Treatment",
                              row.get("id"), "procedures",
                              cur.lastrowid, now, created=1)
            else:
                stats["healed_sessions"] += 1
            rid = _insert_money(conn, fid, date, tooth,
                          money(row.get("price")), 0.0, base, 1.0,
                          date, base, "", entered_by,
                          row_kind="session", note=note,
                          queue=False)
            ledger.record(conn, lkey, "Treatment", row.get("id"),
                          "financials", rid, now, created=1)
            stats["_sync"].append(("financials", rid))
            stats["sessions"] += 1

    for pid, rows in completed.items():
        fid = fid_by_pid.get(pid)
        if fid is None:
            stats["orphan_rows"] += len(rows)
            continue
        for row in rows:
            lkey = occ.next(ledger.row_key(
                "current_treat", row, row.get("treat_date"),
                row.get("tooth_number"),
                row.get("current_treat"),
                row.get("paid_amount")))
            if ledger.already_imported(conn, lkey, "financials",
                                       fid):
                stats["already_payments"] += 1
                continue
            codes, leftover = parse_teeth(row.get("tooth_number"))
            if not codes and _s(row.get("tooth_number")):
                stats["invalid_teeth"] += 1
            date = parse_date(row.get("treat_date"))
            if date is None:
                date = today_iso
                if _s(row.get("treat_date")):
                    # Only a non-empty unparseable date counts;
                    # an empty source date is not a failure.
                    stats["date_fallbacks"] += 1
            text = _s(row.get("current_treat"))
            note = t("import.completed_note", lang)
            if text:
                note = text + " — " + note
            if codes and not leftover:
                shown = ",".join(str(c) for c in codes)
            else:
                shown = _s(row.get("tooth_number"))
            if shown:
                note += " (%s %s)" % (t("import.tooth_word", lang),
                                      shown)
            rid = _insert_money(conn, fid, date, "", 0.0,
                          money(row.get("paid_amount")), base, 1.0,
                          date, base, "", entered_by,
                          row_kind="payment", note=note,
                          queue=False)
            ledger.record(conn, lkey, "current_treat",
                          row.get("id"), "financials", rid, now,
                          created=1)
            stats["_sync"].append(("financials", rid))
            stats["payments"] += 1

    from src.models import importer_write2 as _w2
    _w2.write_expenses(conn, data, stats, today_iso, now, occ)
    _w2.write_templates(conn, data, stats, now)
    _w2.write_images(conn, data, stats, fid_by_pid, lang,
                     entered_by, scans_dir, occ, now)
    _w2.balances(conn, data, stats, fid_by_pid, proposed,
                 completed)
    # sequence = new maximum, so the next patient (manual
    # or imported) continues contiguously even if undo cycles
    # had pushed the AUTOINCREMENT sequence far ahead.
    from src.models.file_numbers import reset_sequence
    reset_sequence(conn)
    return stats
