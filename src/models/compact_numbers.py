"""one-time repair -- compact patient file numbers.

Renumber alive patients 1..N preserving current order; soft-
deleted patients follow after (their rows/history stay). Every referencing column is
discovered from the schema (patient_file / patient_id), plus
import_ledger patient targets, synced sync_queue rows, image
file paths, and the XRAYS/<fid> + SCANS/<fid> folders (staged
renames, rolled back on failure). Refuses while sync changes are
pending: queued payloads embed patient_file and the server keys
patients by it, so renumbering under a pending queue would
corrupt sync. An automatic full backup is taken first; an
old->new mapping report lands in reports/.
"""
from datetime import datetime
from pathlib import Path

OFFSET = 10000000
from src.models.compact_helpers import (
    ref_columns as _ref_columns, remap_path as _remap_path,
    remap_sync as _remap_sync, stage_folders as _stage_folders)


def _tables(conn):
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")]


def _mapping(conn):
    alive = [r[0] for r in conn.execute(
        "SELECT file_number FROM patients "
        "WHERE COALESCE(deleted,0)=0 ORDER BY file_number")]
    gone = [r[0] for r in conn.execute(
        "SELECT file_number FROM patients "
        "WHERE COALESCE(deleted,0)<>0 ORDER BY file_number")]
    return {old: i + 1 for i, old in enumerate(alive + gone)}


def _pending_sync(conn):
    if "sync_queue" not in _tables(conn):
        return 0
    return conn.execute(
        "SELECT COUNT(*) FROM sync_queue WHERE synced=0"
    ).fetchone()[0]


def compact_preview():
    """{patients, deleted, max, contiguous, pending_sync}."""
    from src.models.database import get_connection, init_db
    init_db()
    conn = get_connection()
    try:
        m = _mapping(conn)
        return {"patients": len(m),
                "max": max(m) if m else 0,
                "contiguous": all(o == n for o, n in m.items()),
                "pending_sync": _pending_sync(conn)}
    finally:
        conn.close()


def _apply_db(conn, mapping):
    """One transaction: offset trick avoids PK collisions."""
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("BEGIN")
    try:
        for table, col in _ref_columns(conn):
            conn.execute(
                "UPDATE %s SET %s=%s+? WHERE %s IS NOT NULL"
                % (table, col, col, col), (OFFSET,))
            for old, new in mapping.items():
                conn.execute(
                    "UPDATE %s SET %s=? WHERE %s=?" % (table, col, col),
                    (new, old + OFFSET))
        if "import_ledger" in _tables(conn):
            conn.execute(
                "UPDATE import_ledger SET target_id=target_id+? "
                "WHERE target_table='patients'", (OFFSET,))
            for old, new in mapping.items():
                conn.execute(
                    "UPDATE import_ledger SET target_id=? WHERE "
                    "target_table='patients' AND target_id=?",
                    (new, old + OFFSET))
        for table in ("xrays", "patient_scans"):
            if table in _tables(conn):
                for rid, path in conn.execute(
                        "SELECT id, file_path FROM %s" % table):
                    new_path = _remap_path(path, mapping)
                    if new_path != path:
                        conn.execute(
                            "UPDATE %s SET file_path=? WHERE id=?"
                            % table, (new_path, rid))
        if "sync_queue" in _tables(conn):
            _remap_sync(conn, mapping)
        conn.execute(
            "UPDATE patients SET file_number=file_number+?",
            (OFFSET,))
        for old, new in mapping.items():
            conn.execute(
                "UPDATE patients SET file_number=? "
                "WHERE file_number=?", (new, old + OFFSET))
        from src.models.file_numbers import reset_sequence
        reset_sequence(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.execute("PRAGMA foreign_keys=ON")


def compact_file_numbers(lang="en"):
    """Run the repair. Returns status dict:
    ok / already / pending_sync (+ counts, backup, report)."""
    from src.config.settings import BACKUPS, DB, REPORTS
    from src.models.database import get_connection, init_db
    init_db()
    conn = get_connection()
    try:
        mapping = _mapping(conn)
        if all(o == n for o, n in mapping.items()):
            return {"status": "already", "patients": len(mapping)}
        pending = _pending_sync(conn)
        if pending:
            return {"status": "pending_sync", "pending": pending,
                    "patients": len(mapping)}
    finally:
        conn.close()
    from src.models.backup_validate import default_backup_name
    from src.models.full_backup import create_full_backup
    backup = BACKUPS / default_backup_name()
    create_full_backup(backup, DB)  # raises -> nothing changed
    # R78C: rename <fid> folders in the effective roots (chosen
    # image folder included) plus canonical leftovers. The full
    # backup above already refused if the chosen folder is
    # missing, so folders and DB paths cannot drift apart.
    from src.config import image_location as il
    _roots = list(il.image_roots(DB).values())
    for _r in il.canonical_roots().values():
        if _r.resolve() not in [x.resolve() for x in _roots]:
            _roots.append(_r)
    staged = _stage_folders(_roots, mapping)
    conn = get_connection()
    try:
        _apply_db(conn, mapping)
    except Exception:
        for tmp, _fin, src in reversed(staged):
            try:
                tmp.rename(src)
            except OSError:
                pass
        raise
    finally:
        conn.close()
    moved = 0
    for tmp, final, _src in staged:
        if final.exists():  # empty leftover folder of a gap number
            try:
                final.rmdir()
            except OSError:
                pass
        tmp.rename(final)
        moved += 1
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    REPORTS.mkdir(parents=True, exist_ok=True)
    report = REPORTS / ("compact_numbers_%s.txt" % ts)
    lines = ["ANADOCTORFADY compact file numbers", ts, "",
             "Patients renumbered: %d" % len(mapping),
             "Backup: %s" % backup, "", "old -> new"]
    lines += ["%d -> %d" % (o, mapping[o])
              for o in sorted(mapping)]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"status": "ok", "patients": len(mapping),
            "folders": moved, "backup": str(backup),
            "report": str(report)}
