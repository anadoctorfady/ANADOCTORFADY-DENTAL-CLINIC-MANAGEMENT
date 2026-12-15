"""write النواجذ rows into ANADOCTORFADY (one transaction,
caller-owned; never commits here, so failure rolls all back).
Mapping info -> patients (grandfather empty, age -> approx
birth 1 Jan, linephone -> emergency_phone, health_st ->
diseases). Treatment (proposed) and current_treat (completed)
both become real history stages via importer_stages: completed
stages carry their real treat_date, tooth and procedure text
exactly as recorded with the payment attached; proposed rows
are the undated plan (the source has no date for them, so none
is invented) with price as the session total. Balance stays
exactly sum(price) - sum(paid); the report proves it per
patient. Duplicates (name + mobile) skipped; users never
imported. Re-import is idempotent via importer_ledger:
already-imported rows (phoneless patients included) skip,
new rows import, deleted halves heal."""
from datetime import datetime

from src.models import importer_ledger as ledger
from src.models import importer_stages as stages
from src.models.importer_patient import _s, import_patients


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
             "proposed_undated": 0, "raw_teeth_preserved": 0,
             "completed_converted": 0, "completed_times": 0,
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

    fid_by_pid, visit_by_pid = import_patients(
        conn, data, stats, today, now)

    for pid, rows in proposed.items():
        fid = fid_by_pid.get(pid)
        if fid is None:
            stats["orphan_rows"] += len(rows)
            continue
        stages.write_proposed(conn, fid, rows, stats, occ, lang,
                              entered_by, now, base)

    for pid, rows in completed.items():
        fid = fid_by_pid.get(pid)
        if fid is None:
            stats["orphan_rows"] += len(rows)
            continue
        stages.write_completed(conn, fid, rows, stats, occ, lang,
                               entered_by, now, base,
                               visit_by_pid.get(pid), today_iso)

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
