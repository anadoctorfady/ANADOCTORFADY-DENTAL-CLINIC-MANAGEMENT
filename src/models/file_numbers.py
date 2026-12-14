"""contiguous patient file numbers.

patients.file_number is AUTOINCREMENT, so SQLite never reuses a
number: import -> undo -> re-import cycles pushed the sequence
far past the last real patient (user: last patient 49, imported
patients started near 590). New patients -- imported or manual --
now take MAX(file_number)+1 explicitly, and undo/compact reset
the AUTOINCREMENT sequence to the remaining maximum, so numbers
stay connected. Soft-deleted patients keep their row (and number);
since the user may explicitly reuse a deleted number
for a new patient, which first archives the deleted holder and
all his references above MAX (src/models/file_number_choice.py).
The automatic default remains MAX+1, never a gap.
"""


def next_file_number(conn):
    """MAX(file_number)+1, or 1 when there are no patients."""
    row = conn.execute(
        "SELECT COALESCE(MAX(file_number), 0) FROM patients"
    ).fetchone()
    return int(row[0]) + 1


def reset_sequence(conn):
    """Point sqlite_sequence at the current patient maximum so
    the next AUTOINCREMENT insert continues contiguously. No
    commit: the caller's transaction owns it."""
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if "sqlite_sequence" not in tables:
        return
    row = conn.execute(
        "SELECT COALESCE(MAX(file_number), 0) FROM patients"
    ).fetchone()
    top = int(row[0])
    if top <= 0:
        conn.execute("DELETE FROM sqlite_sequence "
                     "WHERE name='patients'")
    else:
        cur = conn.execute(
            "UPDATE sqlite_sequence SET seq=? WHERE name='patients'",
            (top,))
        if cur.rowcount == 0:
            conn.execute(
                "INSERT INTO sqlite_sequence(name, seq) "
                "VALUES('patients', ?)", (top,))
