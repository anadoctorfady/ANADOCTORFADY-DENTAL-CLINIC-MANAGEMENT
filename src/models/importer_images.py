"""item E: import X-ray images from a folder tree. One numeric
subfolder per source patient id (user: C:\\dent_pdfs),
resolved via the import ledger; unmatched folders counted,
never guessed. EVERY image file in a matched folder imports
whatever its filename. Original filename kept; files COPIED,
never moved at source; upload_date = file's real date.
Ledger + content dedupe: re-running adds zero. Records in
xrays + XRAYS/<fid>/. One transaction; copies removed on
failure. batch ties images to that import for one undo."""
import hashlib
import os
import shutil
from datetime import datetime
from pathlib import Path

from src.models import importer_ledger as ledger
from src.models.importer_core import image_ext, parse_teeth

DEFAULT_FOLDER = r"C:\dent_pdfs"
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif",
               ".tif", ".tiff", ".webp"}


def _key(pid, filename, digest):
    raw = "\x1f".join(("nawajidh", "images_folder", str(pid),
                       filename, digest))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _patient_map(conn):
    """source patient id (str) -> our file_number, alive only."""
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if "import_ledger" not in tables:
        return {}
    out = {}
    for pid, fid in conn.execute(
            "SELECT source_id, target_id FROM import_ledger "
            "WHERE source_table='info' "
            "AND target_table='patients'"):
        got = conn.execute(
            "SELECT COALESCE(deleted,0) FROM patients "
            "WHERE file_number=?", (fid,)).fetchone()
        if got is not None and not got[0]:
            out[str(pid)] = fid
    return out


def _scan(folder, pmap, stats):
    """[(pid, fid, path)] image files in matched folders."""
    jobs = []
    root = Path(folder)
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if entry.is_file():
            stats["unmatched_files"] += 1
            continue
        if not entry.is_dir():
            continue
        pid = entry.name.strip()
        fid = pmap.get(str(int(pid))) if pid.isdigit() else None
        if fid is None:
            stats["unmatched_folders"] += 1
            stats["unmatched_files"] += sum(
                1 for p in entry.rglob("*") if p.is_file())
            continue
        stats["matched_folders"] += 1
        for path in sorted(entry.rglob("*")):
            if path.is_file():
                jobs.append((str(int(pid)), fid, path))
    return jobs


def _hash_and_head(path):
    digest = hashlib.sha256()
    head = b""
    with open(path, "rb") as f:
        while True:
            chunk = f.read(262144)
            if not chunk:
                break
            if not head:
                head = chunk[:16]
            digest.update(chunk)
    return digest.hexdigest()[:24], head


def run_images_import(folder, lang="en", entered_by="",
                      batch=None, xrays_dir=None,
                      report_dir=None, progress=None):
    """Import images from `folder`. Returns stats + report."""
    from src.models.database import get_connection, init_db
    if not Path(folder).is_dir():
        raise ValueError("folder not found: %s" % folder)
    if xrays_dir is None:
        # R78C: chosen image folder; refuse when it is missing
        # instead of recreating an empty replacement.
        from src.config import image_location as il
        xrays_dir = il.require_available()["xrays"]
    init_db()
    stats = {"imported": 0, "already": 0, "unreadable": 0,
             "matched_folders": 0, "unmatched_folders": 0,
             "unmatched_files": 0}
    conn = get_connection()
    copied = []
    try:
        pmap = _patient_map(conn)
        jobs = _scan(folder, pmap, stats)
        ledger.ensure_ledger(conn)
        conn.commit()
        now = batch or datetime.now().isoformat()
        planned = []
        _known_hashes = {}
        for i, (pid, fid, path) in enumerate(jobs):
            if progress:
                progress(i + 1, len(jobs))
            try:
                digest, head = _hash_and_head(path)
            except OSError:
                stats["unreadable"] += 1
                continue
            if (path.suffix.lower() not in _IMAGE_EXTS
                    and image_ext(head) == ".bin"):
                stats["unreadable"] += 1
                continue
            key = _key(pid, path.name, digest)
            if ledger.already_imported(conn, key, "xrays", fid):
                stats["already"] += 1
                continue
            from src.models import image_dedupe
            known = _known_hashes.setdefault(
                fid, image_dedupe.patient_image_hashes(conn, fid))
            if image_dedupe.is_duplicate(conn, fid, path=path,
                                         known=known):
                stats["already"] += 1
                continue
            planned.append((pid, fid, path, key))
        # Copy first (source untouched); records in ONE
        # transaction after; failure removes the copies.
        ready = []
        for pid, fid, path, key in planned:
            dest_dir = Path(xrays_dir) / str(fid)
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / path.name
            n = 1
            while dest.exists():
                n += 1
                dest = dest_dir / ("%s_%d%s" % (
                    path.stem, n, path.suffix))
            try:
                shutil.copy2(path, dest)
            except OSError:
                stats["unreadable"] += 1
                continue
            copied.append(dest)
            codes, _left = parse_teeth(path.stem)
            desc = ",".join(str(c) for c in codes)
            # Displayed date = the file's real date (copy2
            # preserved its mtime), never the import date.
            stamp = datetime.fromtimestamp(
                dest.stat().st_mtime).isoformat(timespec="seconds")
            ready.append((pid, fid, path, key, dest, desc, stamp))
        planned = ready
        conn.execute("BEGIN")
        for pid, fid, path, key, dest, desc, stamp in planned:
            cur = conn.execute(
                "INSERT INTO xrays(patient_file, file_path, "
                "description, upload_date) VALUES(?,?,?,?)",
                (fid, str(dest), desc, stamp))
            ledger.record(conn, key, "images_folder",
                          "%s/%s" % (pid, path.name), "xrays",
                          cur.lastrowid, now, created=1)
            stats["imported"] += 1
        conn.commit()
    except Exception:
        conn.rollback()
        for dest in copied:
            try:
                os.unlink(dest)
            except OSError:
                pass
        raise
    finally:
        conn.close()
    from src.models.importer_diag import (images_report_text,
                                          save_images_report)
    report = images_report_text(stats, lang)
    try:
        path = save_images_report(report, report_dir)
    except Exception:
        path = ""
    return {"status": "ok", "stats": stats, "report": report,
            "report_path": path}


