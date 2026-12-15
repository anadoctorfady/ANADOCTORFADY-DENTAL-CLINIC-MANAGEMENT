"""Validate / extract a full-backup archive (split from
full_backup.py, 200-line rule). Validation is complete -- manifest,
every file's size + sha256 (streamed, never whole-entry in RAM),
clinic schema, integrity -- before anything live is touched, so a
corrupt/truncated/tampered file is refused with nothing changed.
Case-insensitive duplicate arcnames are rejected: on Windows they
would overwrite each other during extraction."""
import hashlib
import json
import os
import shutil
import time
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from src.config.data_location import ro_uri

FORMAT = "ANADOCTORFADY_FULL_BACKUP"
REQUIRED = {"file_number", "first_name", "full_name", "mobile1",
            "mobile2", "emergency_phone", "birth_date_greg"}


def is_archive(path):
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except OSError:
        return False


def _safe_arc(name):
    p = Path(name)
    return (not p.is_absolute() and ".." not in p.parts
            and "\\" not in name and name not in ("", "manifest.json"))


def _stream_check(z, entry, sink=None):
    """Hash one zip entry in chunks; optionally copy it to sink."""
    h, total = hashlib.sha256(), 0
    with z.open(entry["arc"]) as src:
        while True:
            chunk = src.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
            if sink is not None:
                sink.write(chunk)
    return total == entry["size"] and h.hexdigest() == entry["sha256"]


def validate_archive(path):
    """(ok, manifest). Full check; never raises for a bad file."""
    try:
        if not is_archive(path):
            return False, None
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            lowered = [n.lower() for n in names]
            if len(set(lowered)) != len(lowered):
                return False, None  # duplicate arcname (any case)
            if z.testzip() is not None:
                return False, None
            manifest = json.loads(z.read("manifest.json"))
            if manifest.get("format") != FORMAT:
                return False, None
            files = manifest["files"]
            arcs = [e["arc"] for e in files]
            if len({a.lower() for a in arcs}) != len(arcs):
                return False, None
            if set(names) != {"manifest.json"} | set(arcs):
                return False, None
            if "clinic.db" not in arcs:
                return False, None
            with tempfile.TemporaryDirectory() as td:
                db = Path(td) / "clinic.db"
                for e in files:
                    if not _safe_arc(e["arc"]):
                        return False, None
                    if e["arc"] == "clinic.db":
                        with open(db, "wb") as sink:
                            good = _stream_check(z, e, sink)
                    else:
                        good = _stream_check(z, e)
                    if not good:
                        return False, None
                conn = sqlite3.connect(ro_uri(db), uri=True)
                try:
                    cols = {r[1] for r in conn.execute(
                        "PRAGMA table_info(patients)")}
                    ok = REQUIRED <= cols and conn.execute(
                        "PRAGMA integrity_check"
                    ).fetchone()[0] == "ok"
                finally:
                    conn.close()
        return (True, manifest) if ok else (False, None)
    except Exception:
        return False, None


def extract_archive(path, staging):
    """Extract a validated archive under staging; returns manifest.
    Streamed copy, so a large image never sits whole in RAM."""
    staging = Path(staging)
    staging.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("manifest.json"))
        for e in manifest["files"]:
            if not _safe_arc(e["arc"]):
                raise ValueError("unsafe archive entry: %s" % e["arc"])
            out = staging / e["arc"]
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(e["arc"]) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            # Keep the file's real date, not the restore date.
            try:
                stamp = time.mktime(
                    z.getinfo(e["arc"]).date_time + (0, 0, -1))
                os.utime(out, (stamp, stamp))
            except Exception:
                pass
    return manifest
