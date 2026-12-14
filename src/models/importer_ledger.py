"""Import ledger: makes re-importing a backup idempotent.

Every imported source row is recorded here, in the SAME
transaction as the import (caller-owned, never commits), under
a stable key: patient = id + normalised name + mobile (plus an
identity key without mobile and an id+mobile key, so a mobile
or name-spelling correction still resolves; both changed
together may still duplicate); treatment/payment = table +
source id + patient id; expense = table + source id (content
key only when id missing, old content key honoured as alias);
image = table + id + patient id + blob hash; template =
category + text. A repeat import skips recorded rows; a newer
backup imports only new rows; edited rows skip (balance check
flags them); identical twins both import (occurrence suffix);
a soft-deleted imported patient is NOT recreated; a duplicate
patient's rows attach to the existing patient. Local only,
not synced. `created` flag: see ensure_ledger.
"""
import hashlib

from src.models.patient_norms import (norm_name, normalize_phone,
                                      phones_match)

PROGRAM = "nawajidh"

def _s(value):
    return "" if value is None else str(value).strip()

def _key(*parts):
    raw = "\x1f".join(str(p) for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_ledger(conn):
    """Create the ledger if absent (no commit; the import
    transaction owns it). `created`: 1 = row created
    by that import, 0 = attached/aliased to a pre-existing
    record, NULL = pre-round-72 legacy row (undo infers)."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS import_ledger("
        "key TEXT, program TEXT, source_table TEXT, "
        "source_id TEXT, target_table TEXT, target_id INTEGER, "
        "imported_at TEXT, created INTEGER, "
        "PRIMARY KEY(key, target_table, target_id))")
    cols = [r[1] for r in conn.execute(
        "PRAGMA table_info(import_ledger)")]
    if "created" not in cols:
        conn.execute("ALTER TABLE import_ledger ADD COLUMN created INTEGER")


def record(conn, key, source_table, source_id, target_table,
           target_id, now, created=0):
    conn.execute(
        "INSERT OR IGNORE INTO import_ledger(key, program, "
        "source_table, source_id, target_table, target_id, "
        "imported_at, created) VALUES(?,?,?,?,?,?,?,?)",
        (key, PROGRAM, source_table, _s(source_id), target_table,
         target_id, now, 1 if created else 0))


def candidates(conn, key, target_table):
    """Target ids recorded under `key` (usually zero or one; a
    second clinic's backup reusing source ids adds its own)."""
    return [r[0] for r in conn.execute(
        "SELECT target_id FROM import_ledger "
        "WHERE key=? AND target_table=?", (key, target_table))]


def patient_keys(row):
    """(primary, identity, mobile) keys for one info row. The
    mobile key (id + mobile, no name) is None without a mobile;
    it is only ever matched when the mobile is present, so a
    name correction with the same mobile still resolves."""
    name = (norm_name(_s(row.get("fname"))),
            norm_name(_s(row.get("midname"))),
            norm_name(_s(row.get("lastname"))))
    pid = _s(row.get("id"))
    mobile = normalize_phone(_s(row.get("mobile")))
    return (_key(PROGRAM, "info", pid, *name, mobile),
            _key(PROGRAM, "info-id", pid, *name),
            _key(PROGRAM, "info-mobile", pid, mobile)
            if mobile else None)


def resolve_patient_state(conn, row):
    """("ok", fid) already imported and alive; ("deleted", fid)
    imported before but soft-deleted since (caller must NOT
    recreate the patient or their money); None never imported.
    Primary/mobile-key hits are conclusive; an identity-key hit
    also needs compatible phones, so another clinic's same-id
    same-name patient with a different mobile is not merged."""
    primary, identity, mobile_key = patient_keys(row)
    mobile = _s(row.get("mobile"))
    checks = [(primary, True), (identity, False)]
    if mobile_key:
        checks.append((mobile_key, True))
    deleted = None
    for key, conclusive in checks:
        for fid in candidates(conn, key, "patients"):
            got = conn.execute(
                "SELECT mobile1, mobile2, emergency_phone, "
                "COALESCE(deleted,0) FROM patients "
                "WHERE file_number=?", (fid,)).fetchone()
            if got is None:
                continue
            phones = [p for p in got[:3] if p]
            if not (conclusive or not mobile or not phones or
                    any(phones_match(mobile, p) for p in phones)):
                continue
            if got[3]:
                deleted = deleted or fid
                continue
            return "ok", fid
    return ("deleted", deleted) if deleted else None


def resolve_patient(conn, row):
    """Alive already-imported file number, or None."""
    state = resolve_patient_state(conn, row)
    return state[1] if state and state[0] == "ok" else None


def row_key(table, row, *identity):
    """Key for a treatment/payment row: source id + patient id
    when the id is present (fingerprint-guaranteed columns),
    else the row content, so a missing id never merges rows."""
    rid, pid = _s(row.get("id")), _s(row.get("pid"))
    if rid:
        return _key(PROGRAM, table, rid, pid)
    return _key(PROGRAM, table, "noid", pid,
                *[_s(v) for v in identity])


def expense_key(table, row, text_field):
    """Id present: identity is table+id only, so an edited amount
    skips instead of duplicating. No id: content is identity."""
    if _s(row.get("id")):
        return _key(PROGRAM, table, "id", _s(row.get("id")))
    return _key(PROGRAM, table, "", _s(row.get("date")),
                _s(row.get(text_field)), _s(row.get("price")))


def expense_legacy_key(table, row, text_field):
    """Pre-fix content key, honoured as an alias on upgrade."""
    return _key(PROGRAM, table, _s(row.get("id")),
                _s(row.get("date")), _s(row.get(text_field)),
                _s(row.get("price")))


def image_key(table, row, blob):
    digest = hashlib.sha256(bytes(blob)).hexdigest()[:24]
    return _key(PROGRAM, table, _s(row.get("id")),
                _s(row.get("pid")), digest)


def template_key(category, text):
    """Template identity; undo removes only added templates."""
    return _key(PROGRAM, "template", category, _s(text))


class Occurrences:
    """Suffix identical keys #0, #1,... in encounter order, so
    legitimately identical twin rows in one backup all import
    the first time and all skip on re-import (a newer backup
    with one more twin imports exactly that one)."""

    def __init__(self):
        self.seen = {}

    def next(self, key):
        n = self.seen.get(key, 0)
        self.seen[key] = n + 1
        return "%s#%d" % (key, n)


def existing_target(conn, key, target_table, patient_file=None):
    """Target id recorded under `key` that still exists (and, for
    patient-owned rows, belongs to this patient -- a target under
    another patient is a different clinic's row reusing the
    source id, so it imports), or None."""
    for tid in candidates(conn, key, target_table):
        if patient_file is None:
            got = conn.execute(
                "SELECT 1 FROM %s WHERE id=?" % target_table,
                (tid,)).fetchone()
        else:
            col = "patient_id" if target_table == "patient_scans" \
                else "patient_file"
            got = conn.execute(
                "SELECT 1 FROM %s WHERE id=? AND %s=?"
                % (target_table, col),
                (tid, patient_file)).fetchone()
        if got is not None:
            return tid
    return None


def already_imported(conn, key, target_table, patient_file=None):
    return existing_target(conn, key, target_table,
                           patient_file) is not None
