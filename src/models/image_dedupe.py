"""Per-patient image content dedupe (owner bug 2026-12-14:
X-rays duplicating for the same patient). The same image CONTENT
for the same patient is never added twice, whatever the filename
or the path it arrives by (manual add, scans upload, sensor
capture, images-folder import). A different image, or the same
image for a different patient, is never blocked. <200 lines."""
import hashlib
from pathlib import Path


def content_hash(path):
    """SHA-256 hex of a file's bytes (None when unreadable)."""
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(262144), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def bytes_hash(data):
    return hashlib.sha256(data or b"").hexdigest()


def patient_image_hashes(conn, patient_file):
    """{content_hash} of every image already stored for this
    patient (xrays + patient_scans rows whose file exists)."""
    out = set()
    for sql in ("SELECT file_path FROM xrays WHERE patient_file=?",
                "SELECT file_path FROM patient_scans "
                "WHERE patient_id=?"):
        try:
            rows = conn.execute(sql, (patient_file,)).fetchall()
        except Exception:
            continue
        for (raw,) in rows:
            from src.config import image_location as il
            try:
                path = il.resolve_stored_path(raw)
            except Exception:
                path = raw
            digest = content_hash(path)
            if digest:
                out.add(digest)
    return out


def is_duplicate(conn, patient_file, path=None, data=None,
                 known=None):
    """True when this exact content already belongs to the patient.
    `known` = a precomputed hash set to extend during a batch."""
    digest = bytes_hash(data) if data is not None else \
        content_hash(path)
    if not digest:
        return False
    hashes = known if known is not None else \
        patient_image_hashes(conn, patient_file)
    if digest in hashes:
        return True
    hashes.add(digest)
    return False
