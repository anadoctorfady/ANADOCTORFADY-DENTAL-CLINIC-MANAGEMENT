"""HL7 FHIR R4 JSON export/import (round 88).

SUPPORTED, exactly: a FHIR R4 Bundle (type "collection") for
ONE patient with Patient, Encounter (one per visit date),
Condition (diagnoses, ICD-10/ICD-11 codings when coded),
Procedure (procedures done), Observation (LOINC lab results)
and MedicationRequest (prescription items, text only).
Import (fhir_import.import_bundle, re-exported here) creates
a NEW patient from such a Bundle, never overwriting. This is
NOT HL7 v2 messaging and NOT a FHIR server/REST API."""
import json
from datetime import datetime

from src.models.codes_data import SYSTEM_URIS
from src.models.database import get_connection, init_db

FHIR_VERSION = "4.0.1"


def _coding(system, code, display=""):
    c = {"system": SYSTEM_URIS[system], "code": code}
    if display:
        c["display"] = display
    return c


def _rows(conn, table, fid):
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM %s WHERE patient_file=? ORDER BY id"
            % table, (fid,))]
    except Exception:
        return []


def export_patient_bundle(fid):
    """FHIR R4 Bundle dict for patient `fid`.
    LookupError: no such patient."""
    from src.models.clinical_codes import display_for
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM patients WHERE file_number=?",
            (fid,)).fetchone()
        if row is None:
            raise LookupError("patient %s not found" % fid)
        p = dict(row)
        complaints = _rows(conn, "complaints", fid)
        diagnoses = _rows(conn, "diagnoses", fid)
        procedures = _rows(conn, "procedures", fid)
        labs = _rows(conn, "lab_results", fid)
        rx = []
        try:
            rx = [dict(r) for r in conn.execute(
                "SELECT pi.*, pr.date AS rx_date FROM"
                " prescription_items pi JOIN prescriptions pr"
                " ON pr.id=pi.prescription_id"
                " WHERE pr.patient_file=? ORDER BY pi.id", (fid,))]
        except Exception:
            rx = []
    finally:
        conn.close()
    pref = {"reference": "Patient/%s" % fid}
    patient = {"resourceType": "Patient", "id": str(fid),
               "identifier": [{"system": "urn:anadoctorfady:file",
                               "value": str(fid)}],
               "active": not p.get("deleted"),
               "name": [{"text": p.get("full_name") or "",
                         "family": p.get("last_name") or "",
                         "given": [x for x in (p.get("first_name"),
                                    p.get("father_name")) if x]}]}
    if p.get("birth_date_greg"):
        patient["birthDate"] = str(p["birth_date_greg"])[:10]
    telecom = [{"system": "phone", "value": p[k]}
               for k in ("mobile1", "mobile2") if p.get(k)]
    if telecom:
        patient["telecom"] = telecom
    if p.get("address"):
        patient["address"] = [{"text": p["address"]}]
    entries = [{"resource": patient}]
    dates = sorted({(r.get("visit_date") or "")[:10]
                    for r in complaints + diagnoses + procedures
                    if r.get("visit_date")})
    enc_id = {}
    for i, d in enumerate(dates):
        eid = "enc-%d" % (i + 1)
        enc_id[d] = eid
        entries.append({"resource": {
            "resourceType": "Encounter", "id": eid,
            "status": "finished",
            "class": {"system":
                      "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                      "code": "AMB", "display": "ambulatory"},
            "subject": pref, "period": {"start": d}}})
    for r in diagnoses:
        codings = []
        for system, key in (("icd10", "icd10_code"),
                            ("icd11", "icd11_code")):
            if r.get(key):
                codings.append(_coding(
                    system, r[key], display_for(system, r[key])))
        cond = {"resourceType": "Condition",
                "id": "cond-%s" % r["id"], "subject": pref,
                "code": {"text": r.get("diagnosis") or ""}}
        if codings:
            cond["code"]["coding"] = codings
        if r.get("tooth_number"):
            cond["bodySite"] = [{"text": "tooth %s"
                                 % r["tooth_number"]}]
        d = (r.get("visit_date") or "")[:10]
        if d:
            cond["recordedDate"] = d
            if d in enc_id:
                cond["encounter"] = {"reference":
                                     "Encounter/%s" % enc_id[d]}
        entries.append({"resource": cond})
    for r in procedures:
        proc = {"resourceType": "Procedure",
                "id": "proc-%s" % r["id"], "status": "completed",
                "subject": pref,
                "code": {"text": r.get("procedure_done") or ""}}
        if r.get("tooth_number"):
            proc["bodySite"] = [{"text": "tooth %s"
                                 % r["tooth_number"]}]
        d = (r.get("visit_date") or "")[:10]
        if d:
            proc["performedDateTime"] = d
        entries.append({"resource": proc})
    for r in labs:
        obs = {"resourceType": "Observation",
               "id": "obs-%s" % r["id"], "status": "final",
               "subject": pref,
               "code": {"coding": [_coding(
                   "loinc", r.get("loinc_code") or "",
                   r.get("test_name") or "")],
                   "text": r.get("test_name") or ""}}
        if r.get("date"):
            obs["effectiveDateTime"] = str(r["date"])[:10]
        try:
            obs["valueQuantity"] = {
                "value": float(r.get("value")),
                "unit": r.get("unit") or ""}
        except (TypeError, ValueError):
            obs["valueString"] = str(r.get("value") or "")
        entries.append({"resource": obs})
    for r in rx:
        entries.append({"resource": {
            "resourceType": "MedicationRequest",
            "id": "med-%s" % r["id"], "status": "completed",
            "intent": "order", "subject": pref,
            "medicationCodeableConcept": {
                "text": r.get("generic") or r.get("brand") or ""},
            "authoredOn": (r.get("rx_date") or "")[:10] or None}})
    return {"resourceType": "Bundle", "type": "collection",
            "meta": {"profile": ["http://hl7.org/fhir/R4/Bundle"]},
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "entry": entries}


def bundle_to_json(bundle):
    return json.dumps(bundle, ensure_ascii=False, indent=2)



from src.models.fhir_import import import_bundle  # noqa: E402,F401
