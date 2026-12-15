"""undo the most recent import batch. The ledger knows which
rows each import created (`created=1`); attached/aliased rows
(`created=0`) are NEVER deleted -- the pre-existing patient
stays, only attached rows are removed. Legacy batches
(created NULL) are inferred: non-patient targets were
created by it; a patient only when patients.created_at
equals the batch time; legacy templates are service phrases
with last_used = batch time and usage_count 1. One
transaction; image files unlink after commit; the batch's
ledger rows are removed so re-importing imports fully again."""
import os


# Ledger target table -> stats key.
_TARGETS = {"procedures": "procedures", "financials": "financials",
            "expenses": "expenses", "lab_costs": "lab_expenses",
            "patient_scans": "images", "xrays": "images",
            "reusable_phrases": "templates"}


def _tables(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}


def _plan(conn):
    """Deletion plan for the latest batch, or None. Read-only."""
    if "import_ledger" not in _tables(conn):
        return None
    batch = conn.execute(
        "SELECT MAX(imported_at) FROM import_ledger").fetchone()[0]
    if not batch:
        return None
    cols = [r[1] for r in conn.execute(
        "PRAGMA table_info(import_ledger)")]
    created_expr = "created" if "created" in cols else "NULL"
    rows = conn.execute(
        "SELECT target_table, target_id, %s FROM import_ledger "
        "WHERE imported_at=?" % created_expr, (batch,)).fetchall()
    plan = {"batch": batch, "patients": set(), "kept_patients": set(),
            "ids": {k: set() for k in _TARGETS}}
    for table, tid, created in rows:
        if table == "patients":
            got = conn.execute(
                "SELECT created_at FROM patients "
                "WHERE file_number=?", (tid,)).fetchone()
            if got is None:
                continue
            if created == 1 or (created is None
                                and got[0] == batch):
                plan["patients"].add(tid)
            else:
                plan["kept_patients"].add(tid)
        elif table in _TARGETS and created != 0:
            # created=1, or legacy NULL (created by that batch).
            plan["ids"][table].add(tid)
    plan["kept_patients"] -= plan["patients"]  # alias of created
    # Legacy templates: not ledger-recorded before.
    if "reusable_phrases" in _tables(conn):
        for (tid,) in conn.execute(
                "SELECT id FROM reusable_phrases WHERE "
                "category='service' AND last_used=? "
                "AND usage_count=1", (batch,)):
            plan["ids"]["reusable_phrases"].add(tid)
    return plan


def undo_preview():
    """Counts for the confirm dialog, or None when there is no
    import to undo. Never alters the database."""
    from src.models.database import get_connection, init_db
    init_db()
    conn = get_connection()
    try:
        plan = _plan(conn)
    finally:
        conn.close()
    if plan is None:
        return None
    out = {"batch": plan["batch"],
           "patients": len(plan["patients"]),
           "kept_patients": len(plan["kept_patients"])}
    for table, key in _TARGETS.items():
        out[key] = out.get(key, 0) + len(plan["ids"][table])
    return out


def undo_last_import(lang="en", report_dir=None):
    """Delete the latest import batch in one transaction.
    Returns {"status": "none"} or {"status": "ok",...}."""
    from src.models.database import get_connection, init_db
    init_db()
    conn = get_connection()
    files = []
    try:
        plan = _plan(conn)
        if plan is None:
            return {"status": "none"}
        stats = {"batch": plan["batch"], "patients": 0,
                 "kept_patients": len(plan["kept_patients"])}
        tables = _tables(conn)
        conn.execute("BEGIN")
        # Image files first (paths), rows below; files unlink
        # only after the commit succeeds.
        if "patient_scans" in tables:
            ids = plan["ids"]["patient_scans"]
            marks = ",".join("?" * len(ids)) or "NULL"
            q = ("SELECT file_path FROM patient_scans "
                 "WHERE id IN (%s)" % marks)
            args = list(ids)
            if plan["patients"]:
                q += " OR patient_id IN (%s)" % ",".join(
                    "?" * len(plan["patients"]))
                args += list(plan["patients"])
            files = [r[0] for r in conn.execute(q, args) if r[0]]
        if "xrays" in tables:
            ids = plan["ids"]["xrays"]
            marks = ",".join("?" * len(ids)) or "NULL"
            q = ("SELECT file_path FROM xrays WHERE id IN (%s)"
                 % marks)
            args = list(ids)
            if plan["patients"]:
                q += " OR patient_file IN (%s)" % ",".join(
                    "?" * len(plan["patients"]))
                args += list(plan["patients"])
            files += [r[0] for r in conn.execute(q, args) if r[0]]
        for key in set(_TARGETS.values()):
            stats[key] = 0
        for table, key in _TARGETS.items():
            if table not in tables or not plan["ids"][table]:
                continue
            marks = ",".join("?" * len(plan["ids"][table]))
            cur = conn.execute(
                "DELETE FROM %s WHERE id IN (%s)" % (table, marks),
                list(plan["ids"][table]))
            stats[key] += cur.rowcount
        # Non-FK children of created patients (FK tables cascade
        # with the patient delete below).
        if plan["patients"]:
            marks = ",".join("?" * len(plan["patients"]))
            args = list(plan["patients"])
            for table, col in (("patient_scans", "patient_id"),
                               ("patient_notes", "patient_id"),
                               ("referrals", "patient_id"),
                               ("lab_costs", "patient_file")):
                if table in tables:
                    conn.execute(
                        "DELETE FROM %s WHERE %s IN (%s)"
                        % (table, col, marks), args)
            cur = conn.execute(
                "DELETE FROM patients WHERE file_number IN (%s)"
                % marks, args)
            stats["patients"] = cur.rowcount
        if "sync_queue" in tables:
            # Queue record ids are "table:id"; a stale entry
            # would push the deleted row back on sync and
            # duplicate it, so remove exactly the deleted ids
            # (both id spellings, every deleted table).
            for table, ids in list(plan["ids"].items()) + [
                    ("patients", plan["patients"])]:
                if ids:
                    marks = ",".join("?" * len(ids))
                    for fmt in ("%s:%s", "%s"):
                        conn.execute(
                            "DELETE FROM sync_queue WHERE "
                            "table_name=? AND record_id IN (%s)"
                            % marks,
                            [table] + [(fmt % (table, i)
                                        if ":" in fmt
                                        else fmt % i)
                                       for i in ids])
        conn.execute("DELETE FROM import_ledger "
                     "WHERE imported_at=?", (plan["batch"],))
        # sequence back to the remaining maximum, so a
        # re-import starts right after the last existing patient.
        from src.models.file_numbers import reset_sequence
        reset_sequence(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    for path in files:
        try:
            os.unlink(path)
        except OSError:
            pass
    from src.models.importer_diag import (save_undo_report,
                                          undo_report_text)
    report = undo_report_text(stats, lang)
    try:
        path = save_undo_report(report, report_dir)
    except Exception:
        path = ""
    return {"status": "ok", "stats": stats, "report": report,
            "report_path": path}


