"""Full backup archive: clinic.db + images + reports in ONE
.bak file (a zip container; the name/extension stay as before).
Old db-only.bak/.db backups and.sql dumps still restore through
backup_validate. Validation/extraction live in archive_validate.py
(re-exported here); an archive is validated completely before
anything live is touched."""
import hashlib
import json
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from src.config.data_location import ro_uri
from src.models.archive_validate import (FORMAT, REQUIRED,  # noqa: F401
                                         extract_archive,  # noqa: F401
                                         is_archive,  # noqa: F401
                                         validate_archive)  # noqa: F401

IMAGE_KINDS = ("scans", "xrays", "custom_scans", "custom_xrays")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _setting(db_path, key):
    """One settings value, "" when the setting (or the whole
    settings table / database file) is absent. An UNREADABLE
    database raises instead of returning "": silently treating a
    custom reports/scans folder as unset would omit its images
    from a backup, or blank the setting on restore. Callers let
    the raise refuse the operation before live data is touched."""
    if not Path(db_path).exists():
        return ""
    last = None
    # Read-only first; a hot WAL without -shm needs a read-write
    # open to recover (same fallback as valid_clinic_db).
    for opener in (lambda: sqlite3.connect(ro_uri(db_path), uri=True),
                   lambda: sqlite3.connect(str(db_path))):
        try:
            conn = opener()
            try:
                if not conn.execute(
                        "SELECT 1 FROM sqlite_master WHERE "
                        "type='table' AND name='settings'"
                ).fetchone():
                    return ""
                row = conn.execute(
                    "SELECT value FROM settings WHERE key=?",
                    (key,)).fetchone()
                return (row[0] or "").strip() if row else ""
            finally:
                conn.close()
        except sqlite3.Error as e:
            last = e
    raise last


def _roots(db_path, data_dir):
    """Canonical roots + custom roots from settings. A custom root
    that is set but missing on disk RAISES: the archive must not
    look complete while silently omitting that folder's images."""
    data = Path(data_dir) if data_dir else Path(db_path).parent
    # R78C: scans/xrays roots come from the one image-location
    # helper (chosen folder on another disk, legacy scans_dir,
    # or default). A chosen/legacy folder set but missing
    # RAISES, so the archive never looks complete while its
    # images are silently omitted. Canonical data-folder roots
    # that differ from the effective ones ride along as
    # custom_* so orphaned default images are included too.
    from src.config import image_location as il
    roots = {"reports": data / "reports"}
    roots.update(il.image_roots(db_path, data))
    chosen = il.images_root(db_path, data) or \
        il.legacy_scans_root(db_path, data)
    if chosen is not None and not chosen.is_dir():
        raise ValueError(
            "image folder set in Settings is missing, backup "
            "refused so images are not silently omitted: %s"
            % chosen)
    for kind, canon in il.canonical_roots(data).items():
        if canon.resolve() != roots[kind].resolve():
            roots["custom_" + kind] = canon
    custom = _setting(db_path, "reports_dir")
    if custom and Path(custom).resolve() != \
            roots["reports"].resolve():
        if not Path(custom).is_dir():
            raise ValueError(
                "custom folder set in Settings is missing, backup "
                "refused so images are not silently omitted: %s"
                % custom)
        roots["custom_reports"] = Path(custom)
    return data, roots


def _check_dest(dest, db_path, roots):
    """Refuse a destination that would destroy live data or be
    archived into itself: the live clinic.db itself, or anywhere
    inside a folder being archived (reports/scans/xrays/custom).
    The backups folder is NOT archived, so saving there (the
    default, and the auto-backup) stays allowed."""
    dest_r = dest.resolve()
    if dest_r == Path(db_path).resolve():
        raise ValueError(
            "backup destination is the live database file; "
            "choose another name or folder")
    for kind, root in roots.items():
        if dest_r.is_relative_to(root.resolve()):
            raise ValueError(
                "backup destination is inside the %s folder being "
                "backed up; choose a folder outside it" % kind)


def create_full_backup(dest, db_path, data_dir=None):
    """Write the archive atomically. Returns info dict with
    path/images/files. Raises on failure (dest untouched)."""
    dest, db_path = Path(dest), Path(db_path)
    data, roots = _roots(db_path, data_dir)
    _check_dest(dest, db_path, roots)
    dest.parent.mkdir(parents=True, exist_ok=True)
    entries = []  # (arcname, source path, kind)
    for kind, root in roots.items():
        if root.is_dir():
            for f in sorted(root.rglob("*")):
                if f.is_file():
                    entries.append((f"{kind}/" + f.relative_to(
                        root).as_posix(), f, kind))
    # Header images live
    # in the data folder and travel with the full backup.
    for pattern in ("centre_logo.*", "syndicate_header.*",
                    "certificates_image.*"):
        for logo in sorted(data.glob(pattern)):
            if logo.is_file():
                entries.append((logo.name, logo, "logo"))
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "clinic.db"
        src = sqlite3.connect(str(db_path))
        try:
            dst = sqlite3.connect(str(snap))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        files = [{"arc": "clinic.db", "kind": "database",
                  "size": snap.stat().st_size, "sha256": _sha(snap)}]
        for arc, f, kind in entries:
            files.append({"arc": arc, "kind": kind,
                          "size": f.stat().st_size,
                          "sha256": _sha(f)})
        manifest = {
            "format": FORMAT, "version": 1,
            "created": datetime.now().isoformat(timespec="seconds"),
            "source_data_dir": str(data),
            "source_roots": {k: str(v) for k, v in roots.items()},
            "image_count": sum(1 for e in files
                               if e["kind"] in IMAGE_KINDS),
            "files": files}
        tmp = dest.with_name(dest.name + ".tmp")
        try:
            with zipfile.ZipFile(tmp, "w",
                                 zipfile.ZIP_DEFLATED) as z:
                z.writestr("manifest.json", json.dumps(
                    manifest, ensure_ascii=False, indent=1))
                z.write(snap, "clinic.db")
                for arc, f, _kind in entries:
                    z.write(f, arc)
            tmp.replace(dest)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
    return {"path": str(dest), "images": manifest["image_count"],
            "files": len(files)}
