"""Filesystem primitives for archive restore (split from
full_restore.py, 200-line rule): WAL-safe database replacement,
folder swap-in with pre-registered rollback state, collision-safe
merge, and recovery preservation so a failed rollback never
deletes the only copy of the pre-restore files."""
import hashlib
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


def checkpoint_db(db_path):
    """Checkpoint WAL (TRUNCATE) via a fresh connection. Raises if
    another connection keeps the WAL busy, so the caller refuses
    before replacing the file instead of unlinking -wal/-shm under
    a live connection. Remaining risk, unavoidable here: another
    PROCESS holding the DB open could still write after the swap;
    the app itself uses short-lived connections, and restore is a
    deliberate admin action."""
    db_path = Path(db_path)
    if not db_path.exists():
        return
    conn = sqlite3.connect(str(db_path), timeout=5)
    try:
        row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        conn.close()
    if row and row[0]:
        raise ValueError(
            "database is busy (open connection); close other "
            "copies of the app and retry the restore")


def snapshot_db(db_path, snap_path):
    """Consistent copy of the live DB via the SQLite backup API
    (a plain file copy can miss uncheckpointed WAL frames)."""
    src = sqlite3.connect(str(db_path))
    try:
        dst = sqlite3.connect(str(snap_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def replace_db_file(src_path, db_path):
    """Replace the live DB file with src_path, WAL-safely: the WAL
    is checkpointed first (refusing while busy), and only then are
    the now-empty -wal/-shm sidecars removed."""
    checkpoint_db(db_path)
    for suf in ("-wal", "-shm"):
        Path(str(db_path) + suf).unlink(missing_ok=True)
    shutil.copy2(src_path, db_path)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def merge_tree(src, target, collect=None):
    """Copy src files into target without ever silently losing a
    collision: same relpath + same content is skipped; same
    relpath + different content keeps BOTH, the incoming copy
    renamed with a _custom suffix. Returns collision count."""
    collisions = 0
    for f in sorted(Path(src).rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(src)
        out = Path(target) / rel
        if out.exists():
            if out.is_file() and _sha(out) == _sha(f):
                continue
            stem, suf = out.stem, out.suffix
            n = 1
            while out.exists():
                tag = "_custom" if n == 1 else "_custom%d" % n
                out = out.with_name(stem + tag + suf)
                n += 1
            collisions += 1
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, out)
        if collect is not None:
            collect.append((out, f))
    return collisions


def swap_in(staged_root, entry):
    """Replace entry['target'] with staged content. The entry was
    registered in the rollback list BEFORE this ran; flags record
    exactly how far it got, so rollback knows whether the target
    is still the original, already moved aside, or newly created."""
    target, aside = entry["target"], entry["aside"]
    if entry["had"]:
        aside.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(target), str(aside))
        entry["moved"] = True
    entry["created"] = True
    target.parent.mkdir(parents=True, exist_ok=True)
    if Path(staged_root).is_dir():
        shutil.copytree(staged_root, target)
    else:
        target.mkdir(parents=True, exist_ok=True)


def preserve(path, data_dir, label, recovery):
    """Move `path` into data/_restore_recovery_<timestamp>/<label>
    instead of deleting it. Appends the recovery folder to the
    `recovery` list. Returns True when preserved (or absent)."""
    path = Path(path)
    if not path.exists():
        return True
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = Path(data_dir) / ("_restore_recovery_" + stamp)
    dest = folder / label
    try:
        folder.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dest))
    except OSError:
        try:
            if path.is_dir():
                shutil.copytree(path, dest)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
        except OSError:
            return False
    recovery.append(str(folder))
    return True


def rollback_entry(entry, data_dir, recovery):
    """Undo one swap. Never deletes an aside that failed to move
    back: it is preserved in a recovery folder instead, and if
    even that fails, returns False so the caller keeps staging."""
    target, aside = entry["target"], entry["aside"]
    if entry["moved"] and aside.exists():
        shutil.rmtree(target, ignore_errors=True)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(aside), str(target))
            return True
        except OSError:
            return preserve(aside, data_dir,
                            "folder_" + target.name, recovery)
    if not entry["had"] and entry["created"]:
        shutil.rmtree(target, ignore_errors=True)
        return True
    # Move-aside never completed: target may be the untouched
    # original (keep it) and aside a partial copy (preserve it,
    # never delete). If the target vanished mid-move, put the
    # aside back.
    if aside.exists() and not target.exists():
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(aside), str(target))
            return True
        except OSError:
            return preserve(aside, data_dir,
                            "folder_" + target.name, recovery)
    if aside.exists():
        return preserve(aside, data_dir,
                        "partial_" + target.name, recovery)
    return True
