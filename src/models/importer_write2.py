"""expenses / templates / images half of the النواجذ write
(split from importer_write.py, 200-line rule). Caller owns
the transaction. Ledger-guarded: re-import duplicates
neither expenses nor images; image upload_date is the
source date, never the import date."""
from datetime import datetime

from src.models import importer_ledger as ledger
from src.models.importer_core import money, parse_date
from src.models.importer_patient import _s


def _expense_seen(conn, occ, table, row, field, target):
    """(key, seen): new id-key, honouring the pre-fix content key
    as an alias so an upgrade re-import does not duplicate."""
    key = occ.next(ledger.expense_key(table, row, field))
    legacy = occ.next(ledger.expense_legacy_key(table, row, field))
    if ledger.already_imported(conn, key, target):
        return key, True
    tid = ledger.existing_target(conn, legacy, target)
    if tid is not None:
        # The alias joins the ORIGINAL batch: a fresh timestamp
        # would form a phantom latest batch (the undo target)
        # on an otherwise no-op re-import.
        got = conn.execute(
            "SELECT imported_at FROM import_ledger WHERE key=? "
            "AND target_table=? AND target_id=?",
            (legacy, target, tid)).fetchone()
        ledger.record(conn, key, table, row.get("id"), target, tid,
                      got[0] if got else
                      datetime.now().isoformat())
        return key, True
    return key, False


def write_expenses(conn, data, stats, today_iso, now, occ):
    cid_row = conn.execute(
        "SELECT value FROM settings WHERE key='sync_center_id'"
    ).fetchone()
    cid = cid_row[0] if cid_row else "main"
    for row in data.get("n_masrof_mat", []):
        lkey, seen = _expense_seen(conn, occ, "n_masrof_mat", row,
                                   "mat", "expenses")
        if seen:
            stats["already_expenses"] += 1
            continue
        date = parse_date(row.get("date"))
        if date is None:
            date = today_iso
            if _s(row.get("date")):
                stats["date_fallbacks"] += 1
        cur = conn.execute(
            "INSERT INTO expenses(date, category, description, "
            "amount, created_at, center_id, updated_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (date, "materials", _s(row.get("mat")),
             money(row.get("price")), now, cid, now))
        ledger.record(conn, lkey, "n_masrof_mat", row.get("id"),
                      "expenses", cur.lastrowid, now, created=1)
        stats["_sync"].append(("expenses", cur.lastrowid))
        stats["expenses"] += 1
    for row in data.get("n_masrofat_makh", []):
        lkey, seen = _expense_seen(conn, occ, "n_masrofat_makh",
                                   row, "job", "lab_costs")
        if seen:
            stats["already_lab_expenses"] += 1
            continue
        date = parse_date(row.get("date"))
        if date is None:
            date = today_iso
            if _s(row.get("date")):
                stats["date_fallbacks"] += 1
        cur = conn.execute(
            "INSERT INTO lab_costs(date, lab_name, patient_file, "
            "description, cost, center_id, updated_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (date, "", None, _s(row.get("job")),
             money(row.get("price")), cid, now))
        ledger.record(conn, lkey, "n_masrofat_makh",
                      row.get("id"), "lab_costs",
                      cur.lastrowid, now, created=1)
        stats["_sync"].append(("lab_costs", cur.lastrowid))
        stats["lab_expenses"] += 1


def write_templates(conn, data, stats, now):
    for lst in ("list1", "list2", "list3", "list4", "list5"):
        for row in data.get(lst, []):
            name = _s(row.get("name"))
            if not name:
                continue
            stats["price_lists"].append(
                (lst, name, money(row.get("price"))))
            cur = conn.execute(
                "INSERT OR IGNORE INTO reusable_phrases(category, "
                "text, usage_count, last_used, specialty) "
                "VALUES('service', ?, 1, ?, 'general')", (name, now))
            if cur.rowcount:
                stats["templates_added"] += 1
                # ledger-record added templates so
                # undo removes exactly these, never phrases
                # that already existed.
                ledger.record(
                    conn, ledger.template_key("service", name),
                    lst, row.get("id"), "reusable_phrases",
                    cur.lastrowid, now, created=1)
            else:
                stats["templates_skipped"] += 1


from src.models.importer_blob_images import write_images  # noqa: F401,E402

def balances(conn, data, stats, fid_by_pid, proposed, completed):
    names = {}
    for row in data.get("info", []):
        names[_s(row.get("id"))] = " ".join(
            p for p in (_s(row.get("fname")), _s(row.get("midname")),
                        _s(row.get("lastname"))) if p)
    for pid, fid in fid_by_pid.items():
        old = (sum(money(r.get("price"))
                   for r in proposed.get(pid, []))
               - sum(money(r.get("paid_amount"))
                     for r in completed.get(pid, [])))
        # Imported money only (ledger-linked rows): manual
        # entries made between imports must not break the
        # proof, and an edited source row skipped on re-import
        # shows up here as a mismatch instead of double money.
        row = conn.execute(
            "SELECT COALESCE(SUM(total_cost),0), "
            "COALESCE(SUM(paid_amount),0) FROM financials "
            "WHERE patient_file=? AND id IN (SELECT target_id "
            "FROM import_ledger WHERE target_table='financials')",
            (fid,)).fetchone()
        new = float(row[0]) - float(row[1])
        stats["balances"].append(
            {"pid": pid, "file": fid, "name": names.get(pid, ""),
             "old": old, "new": new, "ok": abs(old - new) < 0.005})
    stats["balance_ok"] = all(b["ok"] for b in stats["balances"])
    stats["balance_total_old"] = sum(b["old"]
                                     for b in stats["balances"])
    stats["balance_total_new"] = sum(b["new"]
                                     for b in stats["balances"])
