"""expenses / price-list templates / images half of
the النواجذ write (split from importer_write.py, 200-line
rule). Same contract: caller owns the transaction. Expenses
and images are ledger-guarded like patients/payments, so a
re-import duplicates neither (templates already were, via
UNIQUE(category, text) + INSERT OR IGNORE)."""
import re
from datetime import datetime
from pathlib import Path

from src.config.strings import t
from src.models import importer_ledger as ledger
from src.models.importer_core import (image_ext, money,
                                      parse_date)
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
        ledger.record(conn, key, table, row.get("id"), target, tid,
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


def write_images(conn, data, stats, fid_by_pid, lang,
                  entered_by, scans_dir, occ, now):
    if scans_dir is None:
        from src.config import image_location as il
        scans_dir = il.require_available()["scans"]  # R78C
    # Inline DDL, no commit: scans.ensure_tables commits, which
    # would break the import transaction (all-or-nothing).
    conn.execute("CREATE TABLE IF NOT EXISTS patient_scans("
                 "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                 "patient_id INT, scan_type TEXT, "
                 "file_path TEXT, description TEXT, "
                 "upload_date TEXT, uploaded_by TEXT)")
    for table in ("personal_images", "xrayimage"):
        for row in data.get(table, []):
            fid = fid_by_pid.get(_s(row.get("pid")))
            blob = row.get("images")
            if fid is None or not blob:
                stats["orphan_rows"] += 1
                continue
            if isinstance(blob, str):
                blob = blob.encode("latin-1", "replace")
            lkey = occ.next(ledger.image_key(table, row, blob))
            if ledger.already_imported(conn, lkey,
                                       "patient_scans", fid):
                stats["already_images"] += 1
                continue
            ext = image_ext(blob)
            if ext == ".bin":
                stats["images_unknown_format"] += 1
            folder = Path(scans_dir) / str(fid)
            folder.mkdir(parents=True, exist_ok=True)
            # Source id is untrusted text: keep filename-safe
            # characters only, so it can never traverse folders.
            safe_id = re.sub(r"[^A-Za-z0-9_-]", "_",
                             _s(row.get("id"))) or "x"
            path = folder / ("imported_%s_%s%s"
                             % (table, safe_id, ext))
            n = 1
            while path.exists():
                n += 1
                path = folder / ("imported_%s_%s_%d%s"
                                 % (table, safe_id, n, ext))
            path.write_bytes(blob)
            stats["_files"].append(str(path))
            date = parse_date(row.get("date")) or ""
            desc = t("import.image_desc", lang)
            if date:
                desc += " " + date
            cur = conn.execute(
                "INSERT INTO patient_scans(patient_id, scan_type, "
                "file_path, description, upload_date, uploaded_by) "
                "VALUES(?,?,?,?,?,?)",
                (fid, "image2d" if ext != ".bin" else "other",
                 str(path), desc,
                 datetime.now().isoformat(timespec="seconds"),
                 entered_by))
            ledger.record(conn, lkey, table, row.get("id"),
                          "patient_scans", cur.lastrowid, now,
                          created=1)
            stats["images"] += 1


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
