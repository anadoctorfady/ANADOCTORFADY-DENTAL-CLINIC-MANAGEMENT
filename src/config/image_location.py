"""X-ray/image storage location: ONE helper for every
scans/xrays path in the app.

Design: setting `images_dir` names a chosen root folder (e.g.
on another disk) holding `scans/` + `xrays/` subfolders, one
`<file_number>/` folder per patient inside each -- exactly the
layout the data folder uses by default. Empty/absent (fresh
install) = images under the data folder, unchanged. The older
`scans_dir` setting is still honoured when
`images_dir` is empty, so existing custom scans keep working;
choosing an images folder gathers both kinds there and clears
`scans_dir`.

A chosen root that is missing (disk unplugged) is NEVER
recreated silently and never falls back to an empty folder:
status reports it, require_available refuses saves, and
stored paths still point at the missing disk, so reconnecting
it makes everything visible again. The setting lives in the
database, so a backup restored on another PC is reconciled by
full_restore (this machine's choice wins; see there) and
startup never depends on the chosen disk existing.
"""
import sqlite3
from pathlib import Path

from src.config.data_location import folder_writable, ro_uri

KINDS = ("scans", "xrays")


class ImageLocationUnavailable(Exception):
    """Chosen image folder missing/unwritable; `path` names it."""

    def __init__(self, path, code="missing"):
        super().__init__(str(path))
        self.path = str(path)
        self.code = code


def _defaults(db_path, data_dir):
    if db_path is None:
        # The database module owns the live DB path (tests patch
        # it); settings.DB is the same file in production.
        try:
            from src.models import database
            db_path = database.DB
        except Exception:
            from src.config import settings
            db_path = settings.DB
    if data_dir is None:
        from src.config import settings
        data_dir = settings.DATA_DIR
    return Path(db_path), Path(data_dir)


def setting_value(db_path, key):
    """One settings value read straight from a DB file, "" when
    absent (no settings table / no file). An unreadable DB
    raises, like full_backup._setting: guessing "" could point
    image paths at the wrong folder."""
    if not Path(db_path).exists():
        return ""
    last = None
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


def images_root(db_path=None, data_dir=None):
    """Chosen images root Path, or None for the default."""
    db_path, _data = _defaults(db_path, data_dir)
    chosen = setting_value(db_path, "images_dir")
    return Path(chosen).expanduser() if chosen else None


def legacy_scans_root(db_path=None, data_dir=None):
    """custom scans folder, or None."""
    db_path, _data = _defaults(db_path, data_dir)
    chosen = setting_value(db_path, "scans_dir")
    return Path(chosen).expanduser() if chosen else None


def canonical_roots(data_dir=None):
    """Default roots inside the data folder."""
    _db, data = _defaults(None, data_dir)
    return {kind: data / kind for kind in KINDS}


def image_roots(db_path=None, data_dir=None):
    """Effective {"scans": Path, "xrays": Path} for reading and
    saving. Pure path maths: creates nothing."""
    db_path, data = _defaults(db_path, data_dir)
    root = images_root(db_path, data)
    if root is not None:
        return {kind: root / kind for kind in KINDS}
    roots = canonical_roots(data)
    legacy = legacy_scans_root(db_path, data)
    if legacy is not None:
        roots["scans"] = legacy
    return roots


def scans_dir(db_path=None, data_dir=None):
    return image_roots(db_path, data_dir)["scans"]


def xrays_dir(db_path=None, data_dir=None):
    return image_roots(db_path, data_dir)["xrays"]


def patient_dir(kind, file_number, db_path=None, data_dir=None):
    """<root>/<kind>/<file_number> for one patient."""
    if kind not in KINDS:
        raise ValueError("kind must be one of %r" % (KINDS,))
    return image_roots(db_path, data_dir)[kind] / str(file_number)


def status(db_path=None, data_dir=None):
    """{state, root, roots}: state is default|ok|missing|legacy_missing|
    not_folder|unwritable. `root` is the chosen folder (or the
    legacy scans folder) whose absence matters, else None.
    Never creates anything."""
    db_path, data = _defaults(db_path, data_dir)
    roots = image_roots(db_path, data)
    root = images_root(db_path, data)
    if root is None:
        root = legacy_scans_root(db_path, data)
        if root is None:
            return {"state": "default", "root": None,
                    "roots": roots}
        if not root.exists():
            # Legacy scans_dir: the folder was created on
            # first save, so missing is not a lost disk. Only a
            # chosen images_dir missing means disk gone.
            return {"state": "legacy_missing", "root": root,
                    "roots": roots}
    if not root.exists():
        state = "missing"
    elif not root.is_dir():
        state = "not_folder"
    elif not folder_writable(root):
        state = "unwritable"
    else:
        state = "ok"
    return {"state": state, "root": root, "roots": roots}


def require_available(db_path=None, data_dir=None):
    """Refuse a save when the chosen folder is unavailable, so
    no caller mkdirs an empty replacement on a missing disk.
    Returns the effective roots when saving may proceed."""
    st = status(db_path, data_dir)
    if st["state"] not in ("default", "ok", "legacy_missing"):
        raise ImageLocationUnavailable(st["root"], st["state"])
    return st["roots"]


def resolve_stored_path(path, db_path=None, data_dir=None):
    """Path to open for a stored file_path. Existing files open
    as stored. A stale path (backup restored on another PC,
    folder moved) is remapped onto the current root for its
    kind when that file exists there; otherwise the stored
    path is returned unchanged, so a missing disk stays
    honestly missing instead of pointing at an empty folder."""
    if not path:
        return path
    p = Path(path)
    if p.exists():
        return str(p)
    norm = str(path).replace("\\", "/")
    roots = image_roots(db_path, data_dir)
    for kind in KINDS:
        marker = "/" + kind + "/"
        if marker in norm:
            cand = roots[kind] / norm.split(marker, 1)[1]
            if cand.exists():
                return str(cand)
    return str(path)
