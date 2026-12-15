"""the user chooses a new patient's file number (form pre-fills
MAX+1, free = 1..MAX not held live: deleted-held plus gaps).
SAFETY: referencing tables key on the number, so reusing a
deleted (or orphan-referenced gap) number first moves the old
row, EVERY referencing row (schema discovery, as compact),
ledger target, sync rows, image paths and XRAYS/SCANS folders
to an ARCHIVED number = max(MAX, chosen)+1 in the caller's one
transaction -- a plain positive number, so compact/search/
balances/backup/sync/ledger survive unchanged; deleted
patient keeps his history there. Pending sync rows move with
the archive (record_id + payload refs remapped, same txn),
so reuse is NEVER refused for unsynced changes (every money
save queues a pending row; without a server it never drains
-- refusing blocked adding a patient forever, owner r87).
With sync configured, pending changes later push under the
archived number; nothing of his points at the new patient."""
import json
from datetime import datetime
MAX_CHOICE = 999999999  # 9 digits: far above any real clinic

class FileNumberError(Exception):
    """Chosen file number refused; `kind` names the bilingual
    message: invalid / live / folder_blocked /
    folder_move_failed (the last: patient saved, folder stuck)."""
    def __init__(self, kind, number=None):
        super().__init__("file number %s: %s" % (number, kind))
        self.kind, self.number = kind, number

def parse_file_number(value):
    """Chosen number -> int, or None for empty (= MAX+1 default).
    Arabic-Indic digits accepted; 0, negative, fractional,
    non-numeric or absurd values raise FileNumberError."""
    if value is None:
        return None
    if isinstance(value, bool): raise FileNumberError("invalid", value)
    if isinstance(value, int):
        number = value
    else:
        s = str(value).strip()
        if not s: return None
        s = "".join(str("٠١٢٣٤٥٦٧٨٩".index(c))
                    if c in "٠١٢٣٤٥٦٧٨٩" else c for c in s)
        if not s.isdigit(): raise FileNumberError("invalid", value)
        number = int(s)
    if number <= 0 or number > MAX_CHOICE:
        raise FileNumberError("invalid", value)  # noqa
    return number

def free_file_numbers(conn):
    """[1..MAX] minus live holders: deleted-held + gaps, sorted.
    Empty database -> [] (the next number, 1, is the default)."""
    live = {r[0] for r in conn.execute(
        "SELECT file_number FROM patients WHERE COALESCE(deleted,0)=0")}
    top = conn.execute("SELECT COALESCE(MAX(file_number),0) "
                       "FROM patients").fetchone()[0]
    return [n for n in range(1, int(top) + 1) if n not in live]

def number_options():
    """(next_number, free_numbers) for the new-patient form."""
    from src.models.database import get_connection, init_db
    from src.models.file_numbers import next_file_number
    init_db(); conn = get_connection()
    try: return next_file_number(conn), free_file_numbers(conn)
    finally: conn.close()

def _tables(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}

def _sync_refs(conn, number, pending_only):
    """sync_queue rows referencing `number`, mirroring
    compact_helpers.remap_sync's detection exactly."""
    if "sync_queue" not in _tables(conn): return 0
    count = 0
    for table, rec, payload, synced in conn.execute(
            "SELECT table_name, record_id, payload_json, synced FROM sync_queue"):
        if pending_only and synced: continue
        hit = table == "patients" and str(rec).isdigit() and int(rec) == number
        if not hit:
            try:
                data = json.loads(payload or "{}")
            except Exception:
                data = None
            if isinstance(data, dict):
                hit = any(str(data.get(k)).isdigit()
                          and int(data[k]) == number
                          for k in ("patient_file", "file_number",
                                    "patient_id"))
        count += 1 if hit else 0
    return count

def _roots():
    """Image roots exactly as compact computes them."""
    from src.config import image_location as il
    from src.config.settings import DB
    roots = list(il.image_roots(DB).values())
    for root in il.canonical_roots().values():
        if root.resolve() not in [r.resolve() for r in roots]:
            roots.append(root)
    return roots

def _folder_has_files(roots, number):
    return any((root / str(number)).is_dir()
               and any((root / str(number)).iterdir()) for root in roots)

def _has_refs(conn, number, roots):
    from src.models.compact_helpers import ref_columns
    for table, col in ref_columns(conn):
        if conn.execute("SELECT 1 FROM %s WHERE %s=? LIMIT 1"
                        % (table, col), (number,)).fetchone():
            return True
    if "import_ledger" in _tables(conn) and conn.execute(
            "SELECT 1 FROM import_ledger WHERE target_table='patients' "
            "AND target_id=? LIMIT 1", (number,)).fetchone():
        return True
    return (_sync_refs(conn, number, pending_only=False) > 0
            or _folder_has_files(roots, number))

def _archive(conn, chosen, archived, roots, has_row):
    """Move everything keyed by `chosen` to `archived` inside
    the caller's transaction; returns finish(ok) for folders."""
    from src.models.compact_helpers import (
        ref_columns, remap_path, remap_sync, stage_folders)
    if _folder_has_files(roots, archived):
        raise FileNumberError("folder_blocked", chosen)
    try:
        staged = stage_folders(roots, {chosen: archived})
    except Exception:
        raise FileNumberError("folder_blocked", chosen)
    try:
        conn.execute("PRAGMA foreign_keys=OFF")  # before any write
        for table, col in ref_columns(conn):
            conn.execute("UPDATE %s SET %s=? WHERE %s=?"
                         % (table, col, col), (archived, chosen))
        if "import_ledger" in _tables(conn):
            conn.execute("UPDATE import_ledger SET target_id=? WHERE "
                         "target_table='patients' AND target_id=?",
                         (archived, chosen))
        for table, col in (("xrays", "patient_file"),
                           ("patient_scans", "patient_id")):
            if table in _tables(conn):
                for rid, path in conn.execute(
                        "SELECT id, file_path FROM %s WHERE %s=?"
                        % (table, col), (archived,)):
                    new_path = remap_path(path, {chosen: archived})
                    if new_path != path:
                        conn.execute("UPDATE %s SET file_path=? WHERE id=?"
                                     % table, (new_path, rid))
        if "sync_queue" in _tables(conn):
            remap_sync(conn, {chosen: archived})
        if has_row:
            conn.execute("UPDATE patients SET file_number=?, updated_at=? "
                         "WHERE file_number=?",
                         (archived, datetime.now().isoformat(), chosen))
        from src.models.file_numbers import reset_sequence
        reset_sequence(conn)
    except Exception:
        for tmp, _fin, src in reversed(staged):
            try:
                tmp.rename(src)
            except OSError:
                pass
        raise
    def finish(ok):
        for tmp, final, src in reversed(staged):
            try:
                if ok:
                    if final.exists():  # empty leftover folder
                        final.rmdir()
                    tmp.rename(final)
                else:
                    tmp.rename(src)
            except OSError:
                if ok:  # DB already committed; say so plainly
                    raise FileNumberError("folder_move_failed", chosen)
    return finish

def claim_new_number(conn, chosen_raw):
    """Resolve the number for a NEW patient inside the caller's
    transaction. Returns (file_number, finish) -- call
    finish(True) after commit, finish(False) after rollback.
    Raises FileNumberError with nothing written on refusal."""
    from src.models.file_numbers import next_file_number
    chosen = parse_file_number(chosen_raw)
    if chosen is None:
        return next_file_number(conn), lambda ok: None
    row = conn.execute("SELECT COALESCE(deleted,0) FROM patients WHERE "
                       "file_number=?", (chosen,)).fetchone()
    if row is not None and not row[0]:
        raise FileNumberError("live", chosen)
    # Pending sync rows never block (r87): _archive remaps them.
    roots = _roots()
    if row is None and not _has_refs(conn, chosen, roots):
        return chosen, lambda ok: None  # clean gap / above MAX
    top = conn.execute("SELECT COALESCE(MAX(file_number),0) "
                       "FROM patients").fetchone()[0]
    archived = max(int(top), chosen) + 1
    while _has_refs(conn, archived, roots):  # orphan folder/refs
        archived += 1  # above MAX: skip to a truly clean number
    return chosen, _archive(conn, chosen, archived, roots, row is not None)
