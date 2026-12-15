"""Image-blob half of the النواجذ write (split from
importer_write2.py, 200-line rule). Same contract: caller
owns the transaction. Ledger + per-patient content-hash
guarded, so re-import duplicates no image however its
source id changed; upload_date and file mtime carry the
source date, never the import/restore date; a lost file
for an already-imported image heals in place."""
import os
import re
from datetime import datetime
from pathlib import Path

from src.config.strings import t
from src.models import importer_ledger as ledger
from src.models.importer_core import image_ext, parse_date
from src.models.importer_patient import _s


def write_images(conn, data, stats, fid_by_pid, lang,
                  entered_by, scans_dir, occ, now):
    if scans_dir is None:
        from src.config import image_location as il
        scans_dir = il.require_available()["scans"]  # R78C
    # Inline DDL, no commit: scans.ensure_tables commits, which
    # would break the import transaction (all-or-nothing).
    conn.execute("CREATE TABLE IF NOT EXISTS patient_scans("
                 "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                 "patient_id INT, scan_type TEXT, "
                 "file_path TEXT, description TEXT, "
                 "upload_date TEXT, uploaded_by TEXT)")
    from src.models import image_dedupe
    known = {}  # fid -> content hashes already stored
    for table in ("personal_images", "xrayimage"):
        for row in data.get(table, []):
            fid = fid_by_pid.get(_s(row.get("pid")))
            blob = row.get("images")
            if fid is None or not blob:
                stats["orphan_rows"] += 1
                continue
            if isinstance(blob, str):
                blob = blob.encode("latin-1", "replace")
            lkey = occ.next(ledger.image_key(table, row, blob))
            tid = ledger.existing_target(conn, lkey,
                                         "patient_scans", fid)
            if tid is not None:
                # Already imported: heal a lost file in place,
                # never a second row for the same image.
                got = conn.execute(
                    "SELECT file_path FROM patient_scans "
                    "WHERE id=?", (tid,)).fetchone()
                from src.config import image_location as il
                dest = il.resolve_stored_path(got[0]) if got else ""
                if dest and not Path(dest).exists():
                    Path(dest).parent.mkdir(parents=True,
                                            exist_ok=True)
                    Path(dest).write_bytes(blob)
                    stats["_files"].append(str(dest))
                    stats["images"] += 1
                else:
                    stats["already_images"] += 1
                continue
            # Same content under a different source id (or added
            # manually before) is still the same image: skip.
            hashes = known.setdefault(
                fid, image_dedupe.patient_image_hashes(conn, fid))
            if image_dedupe.is_duplicate(conn, fid, data=blob,
                                         known=hashes):
                stats["already_images"] += 1
                continue
            ext = image_ext(blob)
            if ext == ".bin":
                stats["images_unknown_format"] += 1
            folder = Path(scans_dir) / str(fid)
            folder.mkdir(parents=True, exist_ok=True)
            # Source id is untrusted text: keep filename-safe
            # characters only, so it can never traverse folders.
            safe_id = re.sub(r"[^A-Za-z0-9_-]", "_",
                             _s(row.get("id"))) or "x"
            path = folder / ("imported_%s_%s%s"
                             % (table, safe_id, ext))
            n = 1
            while path.exists():
                n += 1
                path = folder / ("imported_%s_%s_%d%s"
                                 % (table, safe_id, n, ext))
            path.write_bytes(blob)
            stats["_files"].append(str(path))
            date = parse_date(row.get("date")) or ""
            desc = t("import.image_desc", lang)
            if date:
                desc += " " + date
                # Real original date on the file too, not the
                # import/restore date.
                stamp = datetime.fromisoformat(date).timestamp()
                try:
                    os.utime(path, (stamp, stamp))
                except OSError:
                    pass
            cur = conn.execute(
                "INSERT INTO patient_scans(patient_id, scan_type, "
                "file_path, description, upload_date, uploaded_by) "
                "VALUES(?,?,?,?,?,?)",
                (fid, "image2d" if ext != ".bin" else "other",
                 str(path), desc,
                 # Displayed date = source date when it exists.
                 date or datetime.now().isoformat(
                     timespec="seconds"),
                 entered_by))
            ledger.record(conn, lkey, table, row.get("id"),
                          "patient_scans", cur.lastrowid, now,
                          created=1)
            stats["images"] += 1


