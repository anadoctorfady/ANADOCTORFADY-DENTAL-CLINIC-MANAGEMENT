# Integration — FHIR, ICD, LOINC

Settings → Integration (admin). Everything here is **off by
default**; nothing is sent anywhere until the centre enables
it, sets a webhook URL, and presses Send.

## Supported, exactly

- **HL7 FHIR R4 JSON, file export/import** for one patient:
  a Bundle (`collection`) with Patient, Encounter (per visit
  date), Condition (diagnoses with ICD-10/ICD-11 codings when
  coded), Procedure, Observation (LOINC lab results) and
  MedicationRequest (prescription items, text only).
- Import creates a **new** patient file; it never overwrites
  or merges an existing patient. Unknown resources are ignored.
- **ICD-10 / ICD-11**: a searchable dental-relevant subset
  (plus common systemic conditions) in the Diagnosis codes
  dialog; any well-formed code can also be typed manually.
  Codes are stored on the diagnosis record.
- **LOINC**: a searchable subset of common lab tests in the
  Add lab result dialog; results are stored per patient and
  export as FHIR Observations.
- **Webhook hook** for external systems (e.g. Curasyr):
  manual Send posts `{"event": "patient.bundle", "data":
  <FHIR Bundle>}` as JSON to the configured URL, with an
  optional `Authorization: Bearer <API key>` header.

## Not supported

- No HL7 v2 messaging (no ADT/ORU/ORM segments).
- No FHIR server or REST API; files and the webhook only.
- Code subsets are chairside aids, not the full ICD/LOINC
  classifications.
- Lab results are stored locally; they travel by FHIR
  export/webhook, not by the multi-device sync.
