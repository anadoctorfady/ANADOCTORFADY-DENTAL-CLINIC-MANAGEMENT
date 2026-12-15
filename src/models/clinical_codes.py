"""Diagnosis/lab coding (round 88): search the curated
ICD-10 / ICD-11 / LOINC subsets (codes_data), validate typed
codes by format, store ICD codes on a diagnosis row and LOINC
lab results per patient. Subsets are chairside aids, not the
full classifications; a well-formed code outside the subset is
accepted as typed. <200 lines."""
import re
from datetime import datetime

from src.models.codes_data import SYSTEMS
from src.models.database import get_connection, init_db

_FORMATS = {
    # ICD-10: letter + 2 digits, optional . + up to 4 alnum
    "icd10": re.compile(r"^[A-Z][0-9]{2}(\.[0-9A-Z]{1,4})?$"),
    # ICD-11 stem: alnum, 2nd char letter, 3rd digit, opt .suffix
    "icd11": re.compile(r"^[0-9A-Z][A-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?$"),
    # LOINC: digits, hyphen, check digit
    "loinc": re.compile(r"^[0-9]{1,6}-[0-9]$"),
}


def search_codes(system, query="", limit=60):
    """[(code, display, unit_or_None)] from the subset whose
    code or display contains `query` (case-insensitive; empty
    query = whole subset, capped at `limit`)."""
    rows = SYSTEMS.get(system) or []
    q = (query or "").strip().lower()
    out = []
    for row in rows:
        code, display = row[0], row[1]
        if q and q not in code.lower() and q not in display.lower():
            continue
        out.append((code, display, row[2] if len(row) > 2 else None))
        if len(out) >= limit:
            break
    return out


def valid_code(system, code):
    """True when `code` is well-formed for `system` (subset
    membership NOT required). Empty code is valid (= clear)."""
    code = (code or "").strip().upper()
    if not code:
        return True
    fmt = _FORMATS.get(system)
    return bool(fmt and fmt.match(code))


def display_for(system, code):
    """Subset display for `code`, or '' when not in the subset."""
    code = (code or "").strip().upper()
    for row in SYSTEMS.get(system) or []:
        if row[0].upper() == code:
            return row[1]
    return ""


def set_diagnosis_codes(diagnosis_id, icd10="", icd11=""):
    """Store ICD-10/ICD-11 codes on one diagnoses row (empty
    clears). ValueError: malformed code. LookupError: no row."""
    icd10 = (icd10 or "").strip().upper()
    icd11 = (icd11 or "").strip().upper()
    if not valid_code("icd10", icd10):
        raise ValueError("malformed ICD-10 code: %s" % icd10)
    if not valid_code("icd11", icd11):
        raise ValueError("malformed ICD-11 code: %s" % icd11)
    init_db()
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE diagnoses SET icd10_code=?, icd11_code=?"
            " WHERE id=?", (icd10, icd11, diagnosis_id))
        if cur.rowcount == 0:
            raise LookupError("diagnosis %s not found" % diagnosis_id)
        conn.commit()
    finally:
        conn.close()


def patient_diagnoses(fid):
    """Diagnosis rows for the coding dialog, newest first."""
    if not fid:
        return []
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM diagnoses WHERE patient_file=?"
            " ORDER BY visit_date DESC, id DESC", (fid,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def add_lab_result(fid, loinc_code, value, unit="", date=None,
                   test_name="", note="", author=""):
    """Record one LOINC-coded lab result; returns its id.
    ValueError: malformed LOINC code or empty value."""
    code = (loinc_code or "").strip()
    if not code or not valid_code("loinc", code):
        raise ValueError("malformed LOINC code: %s" % code)
    if value is None or str(value).strip() == "":
        raise ValueError("lab value is empty")
    init_db()
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO lab_results(patient_file, date, loinc_code,"
            " test_name, value, unit, note, author, created_at)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (fid, date or datetime.now().strftime("%Y-%m-%d"), code,
             test_name or display_for("loinc", code),
             str(value).strip(), (unit or "").strip(),
             (note or "").strip(), author,
             datetime.now().isoformat()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def patient_lab_results(fid):
    """Lab results for one patient, newest first."""
    if not fid:
        return []
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM lab_results WHERE patient_file=?"
            " ORDER BY date DESC, id DESC", (fid,)).fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []  # pre-r88 DB without the table
    finally:
        conn.close()
