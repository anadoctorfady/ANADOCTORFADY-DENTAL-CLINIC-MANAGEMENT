"""Show-all-patients model.

Every non-deleted patient ordered by file_number ASC, with NO
row cap: the search list's silent LIMIT 500 must never hide
patients here, so gaps and duplicate file numbers (data
problems the ) stay visible in order. One
indexed scan; the UI inserts in chunks so ~200k rows never
freeze the window. <200 lines.
"""
from src.models.database import get_connection, init_db


def all_patients():
    """[{file_number, full_name, mobile1}] for every live
    patient, file_number ASC (ties by rowid, so duplicates sit
    side by side). No LIMIT -- len is the true count."""
    init_db()
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT file_number, full_name, mobile1 FROM patients"
                " WHERE COALESCE(deleted, 0) = 0"
                " ORDER BY file_number ASC, rowid ASC")
    out = [{"file_number": r[0], "full_name": r[1],
            "mobile1": r[2] or ""} for r in cur.fetchall()]
    conn.close()
    return out
