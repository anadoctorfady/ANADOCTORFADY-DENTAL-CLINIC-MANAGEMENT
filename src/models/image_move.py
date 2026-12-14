"""Move X-ray/image files to a chosen folder.
Copy -> verify (size + SHA-256) -> only then switch the
`images_dir` setting and rewrite stored file paths in ONE
transaction. Copies stage inside the target; old copies stay
untouched until the switch succeeds, then are removed (a
failed removal is reported, never fatal). Failure before the
switch removes only files this move created in the target and
leaves settings + paths as they were, so a retry works.
Sources = effective roots PLUS canonical data-folder roots
when they differ (legacy custom scans / orphaned defaults),
so no image is left untracked; a differing name collision in
the target refuses up front. Target = data folder itself is
back-to-default (`images_dir` cleared)."""
import hashlib, os, shutil, sqlite3
from pathlib import Path
from src.config import image_location as il
from src.config.data_location import folder_writable
STAGING = ".anadoctorfady_images_staging"
class ImageMoveRefused(Exception):
    # code: same|inside|not_folder|unwritable|source_missing|
    # collision|generic
    def __init__(self, code, detail=""):
        super().__init__(code); self.code, self.detail = code, detail
def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()
def _files(root):
    root = Path(root)
    if not root.is_dir(): return {}
    return {f.relative_to(root).as_posix(): f for f in
            sorted(root.rglob("*")) if f.is_file()}
def _plan(db_path, data, target):
    # [(kind, rel, source, dest)] + already-in-place list.
    # Differing collisions refuse; identical files are reused.
    effective = il.image_roots(db_path, data)
    canonical = il.canonical_roots(data)
    plan, in_place, seen = [], [], {}
    for kind in il.KINDS:
        roots = [effective[kind]] + ([canonical[kind]] if
            canonical[kind].resolve() != effective[kind].resolve() else [])
        for root in roots:
            for rel, src in _files(root).items():
                dest = target / kind / rel
                if src.resolve() == dest.resolve():
                    in_place.append((kind, rel, src, dest)); continue
                key = (kind, rel)
                if key in seen:  # same rel in two source roots
                    if _sha(seen[key]) == _sha(src):
                        plan.append((kind, rel, src, dest)); continue
                    base = str(Path(rel).with_name(Path(rel).stem))
                    n = 2
                    while (kind, "%s_%d%s" % (base, n,
                           Path(rel).suffix)) in seen:
                        n += 1
                    rel = "%s_%d%s" % (base, n, Path(rel).suffix)
                    dest, key = target / kind / rel, (kind, rel)
                seen[key] = src
                if dest.exists() and (not dest.is_file()
                                      or _sha(dest) != _sha(src)):
                    raise ImageMoveRefused("collision", rel)
                plan.append((kind, rel, src, dest))
    return plan, in_place, effective
def move_images(target, db_path=None, data_dir=None, progress=None):
    """Move all images under `target` (scans/ + xrays/ inside
    it) -> {path, files, kept_old, default}; raises
    ImageMoveRefused, old location still active. progress(done,
    total) fires per verified file."""
    db_path, data = il._defaults(db_path, data_dir)
    target = Path(target).expanduser()
    st = il.status(db_path, data)
    if st["state"] not in ("default", "ok", "legacy_missing"):
        raise ImageMoveRefused("source_missing", str(st["root"]))  # disk gone
    try:
        tgt_r, data_r = target.resolve(), data.resolve()
    except OSError as e:
        raise ImageMoveRefused("generic", str(e))
    current = il.images_root(db_path, data)
    if current is not None and tgt_r == current.resolve():
        raise ImageMoveRefused("same")  # already there
    if current is None and tgt_r == data_r and il.legacy_scans_root(db_path, data) is None:
        raise ImageMoveRefused("same")
    for root in list(st["roots"].values()) + [data]:
        r = root.resolve()
        if tgt_r != data_r and (tgt_r.is_relative_to(r)
                                or r.is_relative_to(tgt_r)):
            # Inside the data folder (not in scans/xrays) is
            # allowed; inside/around a live image root is not.
            if not (r == data_r and tgt_r.is_relative_to(data_r)
                    and tgt_r.name not in il.KINDS):
                raise ImageMoveRefused("inside", str(target))
    if target.exists() and not target.is_dir():
        raise ImageMoveRefused("not_folder", str(target))
    try: target.mkdir(parents=True, exist_ok=True)
    except OSError: raise ImageMoveRefused("unwritable", str(target))
    if not folder_writable(target):
        raise ImageMoveRefused("unwritable", str(target))
    plan, in_place, effective = _plan(db_path, data, target)
    staging = target / STAGING
    created = []  # dest files this move creates (rollback set)
    try:
        _stage_verify_place(plan, staging, created, progress)
        _switch_db(db_path, target, data, effective, plan, in_place)
    except ImageMoveRefused:
        _rollback(created, staging); raise
    except Exception as e:
        _rollback(created, staging)
        raise ImageMoveRefused("generic", str(e))
    shutil.rmtree(staging, ignore_errors=True)
    kept = _remove_old(plan)
    return {"path": str(target), "kept_old": kept,
            "files": len(plan) + len(in_place),
            "default": tgt_r == data_r}
def _stage_verify_place(plan, staging, created, progress):
    # Copy into staging, verify size + hash vs source, rename
    # into place, verify again. Old copies untouched here.
    if staging.exists(): shutil.rmtree(staging)  # interrupted-move leftover
    total = len(plan)
    for i, (kind, rel, src, dest) in enumerate(plan):
        staged = staging / kind / rel
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, staged)
        if staged.stat().st_size != src.stat().st_size or _sha(staged) != _sha(src):
            raise ImageMoveRefused("generic", "copy differs: %s" % rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():  # identical file already there (plan)
            staged.unlink()
        else:
            os.replace(staged, dest)
            created.append(dest)
            if _sha(dest) != _sha(src):
                raise ImageMoveRefused(
                    "generic", "placed differs: %s" % rel)
        if progress: progress(i + 1, total)
    for kind in il.KINDS:  # both folders exist even when empty
        (staging.parent / kind).mkdir(parents=True, exist_ok=True)
def _switch_db(db_path, target, data, effective, plan, in_place):
    # ONE transaction: images_dir (legacy scans_dir cleared) +
    # stored paths -> new home; exact per-file match first,
    # then old-root prefix (rows whose file was missing).
    dest_of = {}
    for _kind, _rel, src, dest in plan + in_place:
        dest_of[str(src)] = dest_of[str(src.resolve())] = str(dest)
    pairs = []
    for kind in il.KINDS:
        for old in (effective[kind], il.canonical_roots(data)[kind]):
            pairs.append((str(old), str(target / kind)))
    pairs.sort(key=lambda kv: -len(kv[0]))
    def remap(value):
        if not value: return value
        if str(value) in dest_of: return dest_of[str(value)]
        norm = str(value).replace("\\", "/")
        for old, new in pairs:
            o = old.replace("\\", "/").rstrip("/")
            if norm == o or norm.startswith(o + "/"):
                return str(Path(new) / norm[len(o):].lstrip("/"))
        return value
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS settings"
                     "(key TEXT PRIMARY KEY, value TEXT)")
        value = "" if target.resolve() == data.resolve() else str(target)
        for key, val in (("images_dir", value), ("scans_dir", "")):
            conn.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",
                         (key, val))
        for table in ("patient_scans", "xrays"):
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE "
                    "type='table' AND name=?", (table,)).fetchone():
                continue
            for rid, fp in conn.execute(
                    "SELECT id, file_path FROM %s" % table).fetchall():
                new = remap(fp)
                if new != fp:
                    conn.execute("UPDATE %s SET file_path=? WHERE id=?"
                                 % table, (new, rid))
        conn.commit()
    except Exception:
        conn.rollback(); raise
    finally: conn.close()
def _rollback(created, staging):
    # Remove only files this move created; old copies + DB
    # were never touched.
    for path in created:
        try: Path(path).unlink(missing_ok=True)
        except OSError: pass
    shutil.rmtree(staging, ignore_errors=True)
def _remove_old(plan):
    # After the switch: remove old copies whose verified twin
    # is in place; return how many could not be removed.
    kept = 0
    for _kind, _rel, src, dest in plan:
        try:
            if src.resolve() != dest.resolve() and _sha(src) == _sha(dest):
                src.unlink()
        except OSError: kept += 1
    return kept
