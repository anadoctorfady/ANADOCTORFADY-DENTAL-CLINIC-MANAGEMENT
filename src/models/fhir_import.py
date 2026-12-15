"""FHIR R4 Bundle import (round 88; see fhir.py for the exact
supported resources). Creates a NEW patient; existing files
are never overwritten or merged; unknown resources ignored."""
import json
from datetime import datetime

from src.models.codes_data import SYSTEM_URIS
from src.models.database import get_connection, init_db


def _code_of(concept, system):
    for c in (concept or {}).get("coding") or []:
        if c.get("system") == SYSTEM_URIS[system]:
            return c.get("code") or ""
    return ""


def _tooth(resource):
    for site in resource.get("bodySite") or []:
        text = site.get("text") or ""
        if text.lower().startswith("tooth "):
            return text[6:].strip()
    return ""


def import_bundle(data):
    """Create a NEW patient from a FHIR R4 Bundle (dict or JSON
    text). Returns {"file_number": n, "counts": {...}}.
    ValueError: not a Bundle / no Patient resource. Existing
    patients are never overwritten or merged."""
    if isinstance(data, (str, bytes)):
        data = json.loads(data)
    if not isinstance(data, dict) or \
            data.get("resourceType") != "Bundle":
        raise ValueError("not a FHIR Bundle")
    resources = [e.get("resource") or {}
                 for e in data.get("entry") or []]
    patient = next((r for r in resources
                    if r.get("resourceType") == "Patient"), None)
    if patient is None:
        raise ValueError("Bundle has no Patient resource")
    name = (patient.get("name") or [{}])[0]
    given = name.get("given") or []
    first = given[0] if given else ""
    father = given[1] if len(given) > 1 else ""
    last = name.get("family") or ""
    full = name.get("text") or " ".join(
        x for x in (first, father, last) if x)
    phones = [t.get("value") or "" for t in
              patient.get("telecom") or []
              if t.get("system") == "phone"]
    address = ((patient.get("address") or [{}])[0].get("text")
               or "")
    now = datetime.now().isoformat()
    counts = {"Encounter": 0, "Condition": 0, "Procedure": 0,
              "Observation": 0, "ignored": 0}
    init_db()
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO patients(first_name, father_name, last_name,"
            " full_name, birth_date_greg, mobile1, mobile2, address,"
            " deleted, created_at, updated_at)"
            " VALUES(?,?,?,?,?,?,?,?,0,?,?)",
            (first, father, last, full,
             (patient.get("birthDate") or "")[:10] or None,
             phones[0] if phones else "",
             phones[1] if len(phones) > 1 else "",
             address, now, now))
        fid = cur.lastrowid
        for r in resources:
            kind = r.get("resourceType")
            if kind == "Patient":
                continue
            if kind == "Encounter":
                d = ((r.get("period") or {}).get("start") or "")[:10]
                if d:
                    conn.execute(
                        "INSERT INTO complaints(patient_file,"
                        " visit_date, complaint, symptoms, author,"
                        " created_at) VALUES(?,?,?,?,?,?)",
                        (fid, d, "", "", "fhir-import", now))
                    counts[kind] += 1
            elif kind == "Condition":
                conn.execute(
                    "INSERT INTO diagnoses(patient_file, visit_date,"
                    " tooth_number, diagnosis, icd10_code, icd11_code,"
                    " author, created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (fid, (r.get("recordedDate") or "")[:10],
                     _tooth(r),
                     (r.get("code") or {}).get("text") or "",
                     _code_of(r.get("code"), "icd10"),
                     _code_of(r.get("code"), "icd11"),
                     "fhir-import", now))
                counts[kind] += 1
            elif kind == "Procedure":
                conn.execute(
                    "INSERT INTO procedures(patient_file, visit_date,"
                    " tooth_number, procedure_done, author, created_at)"
                    " VALUES(?,?,?,?,?,?)",
                    (fid, (r.get("performedDateTime") or "")[:10],
                     _tooth(r),
                     (r.get("code") or {}).get("text") or "",
                     "fhir-import", now))
                counts[kind] += 1
            elif kind == "Observation":
                vq = r.get("valueQuantity") or {}
                value = vq.get("value", r.get("valueString", ""))
                conn.execute(
                    "INSERT INTO lab_results(patient_file, date,"
                    " loinc_code, test_name, value, unit, note,"
                    " author, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (fid, (r.get("effectiveDateTime") or "")[:10],
                     _code_of(r.get("code"), "loinc"),
                     (r.get("code") or {}).get("text") or "",
                     str(value), vq.get("unit") or "", "",
                     "fhir-import", now))
                counts[kind] += 1
            else:
                counts["ignored"] += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"file_number": fid, "counts": counts}
