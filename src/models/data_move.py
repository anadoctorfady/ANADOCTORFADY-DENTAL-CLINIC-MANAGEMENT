"""Move the whole data folder to another drive/folder.
Copy -> verify (integrity + counts + hashes) -> only then switch
the pointer. The old copy is NEVER deleted; failure before the
switch leaves the old location active and removes only files this
move created in the target, so a retry works. A custom folder set
in Settings but missing refuses up front; a canonical/custom name
collision keeps both files (_custom suffix)."""
import shutil
import sqlite3
from pathlib import Path
from src.config.data_location import (default_data_dir, ro_uri,
                                      valid_clinic_db, write_pointer)
from src.models import full_backup as fb
from src.models.full_restore import rewrite_db_paths
from src.models.restore_swap import _sha, merge_tree
SKIP_NAMES = {"clinic.db", "clinic.db-wal", "clinic.db-shm",
              "data_location.json", "data_location.json.tmp"}
class MoveRefused(Exception):
    """code: same|inside|not_empty|not_folder|unwritable|custom_missing|generic."""
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail
def _counts(db_path):
    conn = sqlite3.connect(ro_uri(db_path), uri=True)
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'")]
        return {t: conn.execute(
            f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            for t in tables}
    finally:
        conn.close()
def _files(root):
    root = Path(root)
    if not root.is_dir():
        return {}
    return {f.relative_to(root).as_posix(): f
            for f in sorted(root.rglob("*")) if f.is_file()}
def normalize_target(chosen):
    """A drive root / non-empty generic folder gets an
    ANADOCTORFADY subfolder; an empty folder is used as-is."""
    chosen = Path(chosen).expanduser()
    if chosen.parent == chosen:  # drive root, e.g. D:\\
        return chosen / "ANADOCTORFADY"
    if chosen.is_dir() and any(chosen.iterdir()) and \
            chosen.name != "ANADOCTORFADY":
        return chosen / "ANADOCTORFADY"
    return chosen
def move_data_folder(source, target, lang="en", default_dir=None):
    """Copy + verify + switch pointer. Returns info dict with
    collisions; raises MoveRefused (old location stays active)."""
    source, target = Path(source), Path(target).expanduser()
    try:
        src_r, tgt_r = source.resolve(), target.resolve()
    except OSError as e:
        raise MoveRefused("generic", str(e))
    if src_r == tgt_r:
        raise MoveRefused("same")
    if tgt_r.is_relative_to(src_r) or src_r.is_relative_to(tgt_r):
        raise MoveRefused("inside")
    if target.exists() and not target.is_dir():
        raise MoveRefused("not_folder", str(target))
    if target.exists() and any(target.iterdir()):
        raise MoveRefused("not_empty")
    # Writable probe BEFORE copying anything.
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".anadoctorfady_write_test"
        probe.write_bytes(b"ok")
        probe.unlink()
    except OSError:
        raise MoveRefused("unwritable")
    created = []  # files/dirs this move creates, for cleanup
    try:
        return _copy_verify_switch(source, target, lang, default_dir,
                                   created)
    except MoveRefused:
        _cleanup_created(created)
        raise
    except Exception as e:
        _cleanup_created(created)
        raise MoveRefused("generic", str(e))
def _cleanup_created(created):
    """Remove only what this move created (target was empty or
    nonexistent before); pre-existing content is never touched."""
    for path in created:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass
    dirs = sorted({str(Path(p).parent) for p in created}, key=len,
                  reverse=True)
    for d in dirs:
        try:
            Path(d).rmdir()  # only succeeds when empty
        except OSError:
            pass
def _copy_verify_switch(source, target, lang, default_dir, created):
    src_db, dst_db = source / "clinic.db", target / "clinic.db"
    if not valid_clinic_db(src_db):
        raise MoveRefused("generic", "source database invalid")
    # Custom roots join the canonical subfolders; a custom root
    # set but missing refuses BEFORE copying (never orphaned).
    try:
        _data, roots = fb._roots(src_db, source)
    except ValueError as e:
        raise MoveRefused("custom_missing", str(e))
    copied = {}  # relpath in target -> (copied path, real source)
    for rel, f in _files(source).items():
        if Path(rel).name in SKIP_NAMES and "/" not in rel:
            continue
        out = target / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out)
        created.append(out)
        copied[rel] = (out, f)
    # R78C: a chosen images folder stays where it is (only the
    # data folder moves; images_dir in the copied DB is kept).
    # Legacy custom scans merge into the new canonical scans;
    # canonical roots were already copied with the tree above.
    from src.config import image_location as il
    images_chosen = il.images_root(src_db, source)
    merge_specs = [("custom_reports", "reports")]
    if images_chosen is None and roots["scans"].resolve() != \
            (source / "scans").resolve():
        merge_specs.append(("scans", "scans"))
    collisions = 0
    for kind, canon in merge_specs:
        root = roots.get(kind)
        if not root:
            continue
        merged = []
        collisions += merge_tree(root, target / canon, merged)
        for out, src in merged:
            created.append(out)
            copied[out.relative_to(target).as_posix()] = (out, src)
    for sub in ("reports", "backups", "xrays", "scans"):
        (target / sub).mkdir(parents=True, exist_ok=True)
    # Database via the backup API: consistent even while WAL is hot.
    created.append(dst_db)
    src = sqlite3.connect(str(src_db))
    try:
        dst = sqlite3.connect(str(dst_db))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    # Counts verified before copied settings are touched.
    if _counts(src_db) != _counts(dst_db):
        raise MoveRefused("generic", "table counts differ")
    # Point copied settings + stored image paths at the new home.
    manifest = {"source_data_dir": str(source),
                "source_roots": {k: str(v) for k, v in roots.items()}}
    targets = {"reports": target / "reports",
               "custom_reports": target / "reports",
               "scans": target / "scans",
               "custom_scans": target / "scans",
               "xrays": target / "xrays",
               "custom_xrays": target / "xrays"}
    if images_chosen is not None:
        # Stored paths under the chosen folder keep pointing
        # there; only canonical orphans move with the data.
        targets["scans"] = roots["scans"]
        targets["xrays"] = roots["xrays"]
    rewrite_db_paths(dst_db, manifest, targets)
    conn = sqlite3.connect(str(dst_db))
    try:
        for key in ("reports_dir", "scans_dir"):
            conn.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",
                         (key, ""))
        backup_dir = fb._setting(src_db, "backup_dir")
        if backup_dir and Path(backup_dir).resolve().is_relative_to(source.resolve()):
            conn.execute(
                "INSERT OR REPLACE INTO settings VALUES(?,?)",
                ("backup_dir", str(target / "backups")))
        conn.commit()
    finally:
        conn.close()
    # Every copied file identical to its REAL source.
    if not valid_clinic_db(dst_db):
        raise MoveRefused("generic", "copied database invalid")
    for rel, (out, original) in copied.items():
        if not Path(original).exists() or \
                _sha(original) != _sha(out):
            raise MoveRefused("generic", f"file differs: {rel}")
    images = sum(1 for rel in copied
                 if rel.split("/")[0] in ("scans", "xrays"))
    patients = _counts(dst_db).get("patients", 0)
    # Switch LAST; old copy stays untouched.
    write_pointer(target, lang=lang,
                  default_dir=default_dir or default_data_dir())
    return {"path": str(target), "old": str(source),
            "patients": patients, "images": images,
            "files": len(copied), "collisions": collisions}
