"""Restore a full backup archive: staged, swapped, rolled
back on any failure so DB and images never end up half-restored.
Current state is auto-backed-up (full archive) by the caller first;
folder swaps additionally keep the moved-aside originals until the
restored database passes integrity, then they are removed (the
auto-backup archive still holds them). Every swap is registered
for rollback BEFORE it runs, and a rollback that cannot move an
original back preserves it in data/_restore_recovery_<timestamp>
instead of deleting it (path surfaced in the raised error)."""
import shutil
import sqlite3
import tempfile
from pathlib import Path
from src.models import full_backup as fb
from src.models import restore_swap as rs
from src.models.restore_paths import rewrite_db_paths  # noqa: F401
def _targets(db_path):
    """Where each archive bucket lands on THIS machine:
    scans/xrays (and their custom_* buckets, merged in) go to
    this machine's effective image roots -- the chosen folder
    when one is set here, else the data folder. A backup made
    on another PC therefore restores into this PC's layout and
    its stored paths are rewritten to match; the other PC's
    images_dir never survives (machine settings below), so a
    missing foreign disk cannot break startup."""
    data = Path(db_path).parent
    reports = fb._setting(db_path, "reports_dir")
    from src.config import image_location as il
    roots = il.image_roots(db_path, data)
    return {
        "reports": Path(reports) if reports else data / "reports",
        "custom_reports": Path(reports) if reports
        else data / "reports",
        "scans": roots["scans"], "custom_scans": roots["scans"],
        "xrays": roots["xrays"], "custom_xrays": roots["xrays"]}
def _unique_targets(targets):
    seen = {}
    for kind in ("reports", "scans", "xrays", "custom_reports",
                 "custom_scans", "custom_xrays"):
        seen.setdefault(str(targets[kind].resolve()), []).append(kind)
    return [(targets[kinds[0]], kinds) for kinds in seen.values()]
def check_restore_targets(db_path):
    """Refuse dangerous restore targets BEFORE the auto-backup or
    any change (M4): a custom folder pointing at the data folder,
    its parent, the backups folder, a staging folder, another
    target's inside, or containing the database would let the
    folder swap delete live data. Returns the targets dict.
    Reading settings may raise on an unreadable DB (H5) -- that
    also refuses the restore with nothing changed."""
    db_path = Path(db_path)
    data = db_path.parent
    # Chosen image folder missing here (disk unplugged): refuse
    # before anything changes instead of recreating an empty
    # replacement; reconnect it or change it in Settings.
    from src.config import image_location as il
    st = il.status(db_path, data)
    if st["state"] not in ("default", "ok", "legacy_missing"):
        raise ValueError(
            "the X-ray/image folder chosen in Settings is not "
            "available (%s); reconnect its disk or change the "
            "folder in Settings, then restore again" % st["root"])
    targets = _targets(db_path)
    uniq = [t.resolve() for t, _k in _unique_targets(targets)]
    forbidden = {data.resolve(), data.parent.resolve(),
                 (data / "backups").resolve()}
    for t in uniq:
        if t in forbidden or db_path.resolve().is_relative_to(t) \
                or any(part.startswith(".restore_staging_")
                       for part in t.parts):
            raise ValueError(
                "a custom folder in Settings points at a place "
                "that cannot be restored over safely: %s" % t)
    for i, a in enumerate(uniq):
        for b in uniq[i + 1:]:
            if a.is_relative_to(b) or b.is_relative_to(a):
                raise ValueError(
                    "custom folders in Settings overlap (%s / %s); "
                    "restore refused" % (a, b))
    return targets
def _machine_settings(db_path):
    # Raises on an unreadable DB (H5): restore is refused rather
    # than blanking folder settings afterwards. images_dir is
    # this machine's choice: kept, never imported.
    return {k: fb._setting(db_path, k) for k in
            ("reports_dir", "scans_dir", "backup_dir", "images_dir")}
def _apply_machine_settings(db_path, keep):
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS settings"
                     "(key TEXT PRIMARY KEY, value TEXT)")
        for k, v in keep.items():
            conn.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",
                         (k, v))
        conn.commit()
    finally:
        conn.close()
# Header images.
_HEADER_IMAGES = ("centre_logo.*", "syndicate_header.*",
                  "certificates_image.*")
def _header_files(folder):
    return [p for pat in _HEADER_IMAGES for p in folder.glob(pat)
            if p.is_file()]
def _swap_logos(staging_new, data, logo_backup):
    """Back current header images up, then hold exactly the
    archive's -- none when it has none, so no stale image prints
    under the restored centre name (rollback: logo_backup)."""
    logo_backup.mkdir(parents=True, exist_ok=True)
    for logo in _header_files(data):
        shutil.copy2(logo, logo_backup / logo.name)
    for logo in _header_files(data):
        logo.unlink()
    for logo in _header_files(staging_new):
        shutil.copy2(logo, data / logo.name)
def _rollback_logos(data, logo_backup, recovery):
    ok = True
    for logo in _header_files(data):
        logo.unlink(missing_ok=True)
    if logo_backup.is_dir():
        for logo in _header_files(logo_backup):
            try:
                shutil.copy2(logo, data / logo.name)
            except OSError:
                ok = rs.preserve(logo, data, logo.name,
                                 recovery) and ok
    return ok
def restore_archive(path, db_path, init_db):
    """Restore validated archive. Raises on failure after rolling
    DB + folders + logos back to the pre-restore state. Caller
    must have taken the auto-backup already (and should call
    check_restore_targets before it; repeated here as defence)."""
    db_path = Path(db_path)
    data = db_path.parent
    targets = check_restore_targets(db_path)
    keep = _machine_settings(db_path)
    staging = Path(tempfile.mkdtemp(prefix=".restore_staging_",
                                     dir=str(data)))
    swapped = []  # rollback entries, registered BEFORE each swap
    old_db = staging / "_old_clinic.db"
    logo_backup = staging / "_logo_backup"
    logos_touched = False
    try:
        manifest = fb.extract_archive(path, staging / "new")
        if db_path.exists():
            rs.snapshot_db(db_path, old_db)  # backup API, not copy
        collisions = 0
        for target, kinds in _unique_targets(targets):
            entry = {"target": target,
                     "aside": staging / "_aside" / kinds[0],
                     "had": target.exists(), "moved": False,
                     "created": False}
            swapped.append(entry)  # BEFORE the swap runs (H1)
            rs.swap_in(staging / "new" / kinds[0], entry)
            for extra in kinds[1:]:  # merge custom into same root
                src = staging / "new" / extra
                if src.is_dir():
                    collisions += rs.merge_tree(src, target)
        logos_touched = True
        _swap_logos(staging / "new", data, logo_backup)
        rs.replace_db_file(staging / "new" / "clinic.db", db_path)
        init_db()
        rewrite_db_paths(db_path, manifest, targets)
        _apply_machine_settings(db_path, keep)
        conn = sqlite3.connect(str(db_path))
        try:
            good = conn.execute(
                "PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            conn.close()
        if not good:
            raise ValueError("restored database failed integrity")
        manifest["collisions"] = collisions
        return manifest
    except Exception as err:
        recovery, keep_staging = [], False
        for entry in reversed(swapped):
            if not rs.rollback_entry(entry, data, recovery):
                keep_staging = True
        if logos_touched and not _rollback_logos(
                data, logo_backup, recovery):
            keep_staging = True
        if old_db.exists():
            try:
                rs.replace_db_file(old_db, db_path)
                init_db()
            except Exception:
                if not rs.preserve(old_db, data, "clinic.db",
                                   recovery):
                    keep_staging = True
        if recovery or keep_staging:
            where = recovery[0] if recovery else str(staging)
            raise RuntimeError(
                "%s\nPre-restore files that could not be put back "
                "were preserved in: %s" % (err, where)) from err
        raise
    finally:
        # Staging (with any un-preserved aside) is kept only when
        # rollback could not put everything back or preserve it.
        if not locals().get("keep_staging"):
            shutil.rmtree(staging, ignore_errors=True)
