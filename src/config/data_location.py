"""Data-folder location: default folder + optional pointer.

No pointer + no database = NORMAL fresh first run in the default
folder. Pointer present but target unavailable = startup must stop
with a clear message, never silently create a fresh empty DB.
One explicit exception: the user may confirm "start empty in this
folder" (start_empty_in); only then a pointer with "fresh": true is
written and resolve accepts it without a DB so the caller creates
one there. Once a valid clinic.db exists the flag is cleared, so a
later disappearance is again a hard refusal.
"""
import json
import os
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

APP_NAME = "ANADOCTORFADY"
POINTER_NAME = "data_location.json"
SQLITE_HEADER = b"SQLite format 3\x00"


class DataLocationUnavailable(Exception):
    """Pointer exists but its folder/database cannot be used."""

    def __init__(self, path, lang="en", reason="missing"):
        super().__init__(str(path))
        self.path = str(path)
        self.lang = lang if lang in ("en", "ar") else "en"
        self.reason = reason


def ro_uri(path):
    """Read-only SQLite URI with the path escaped, so a folder name
    containing ? or # cannot corrupt the URI parameters."""
    return "file:" + quote(str(path), safe="/:") + "?mode=ro"


def default_data_dir():
    """Fixed per-user folder, independent of where the EXE sits."""
    appdata = os.environ.get("APPDATA")  # Windows Roaming profile
    if appdata:
        return Path(appdata) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support" / APP_NAME
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / APP_NAME


def pointer_path(default_dir=None):
    base = Path(default_dir) if default_dir else default_data_dir()
    return base / POINTER_NAME


def read_pointer_full(default_dir=None):
    """{path, lang, fresh} or None. A malformed pointer raises
    unavailable: it proves data was moved, never reads as fresh."""
    p = pointer_path(default_dir)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        target = str(data["path"]).strip()
        if not target:
            raise ValueError("empty path")
        lang = data.get("lang") if data.get("lang") in (
            "en", "ar") else "en"
        return {"path": Path(target).expanduser(), "lang": lang,
                "fresh": bool(data.get("fresh"))}
    except Exception:
        raise DataLocationUnavailable(p, reason="bad_pointer")


def read_pointer(default_dir=None):
    """(path, lang) or None when no pointer."""
    got = read_pointer_full(default_dir)
    return None if got is None else (got["path"], got["lang"])


def write_pointer(target, lang="en", default_dir=None, fresh=False):
    """Atomically point the default folder at `target`. Writing the
    default folder itself removes the pointer (back to normal)."""
    base = Path(default_dir) if default_dir else default_data_dir()
    base.mkdir(parents=True, exist_ok=True)
    p = pointer_path(base)
    target = Path(target).expanduser()
    try:
        same = target.resolve() == base.resolve()
    except OSError:
        same = str(target) == str(base)
    if same:
        p.unlink(missing_ok=True)
        return None
    payload = {"path": str(target),
               "lang": lang if lang in ("en", "ar") else "en"}
    if fresh:
        payload["fresh"] = True
    tmp = base / (POINTER_NAME + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False),
                   encoding="utf-8")
    os.replace(tmp, p)
    return p


def folder_writable(folder):
    """Probe with a real file: os.access alone lies on Windows ACLs
    and network drives. Never raises."""
    probe = Path(folder) / (".anadoctorfady_write_test_%d" % os.getpid())
    try:
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except OSError:
        try:
            probe.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def valid_clinic_db(path):
    """Header + integrity + patients table. Read-only first; a hot
    WAL whose -shm is missing cannot be read read-only, so fall
    back to a read-write open, which recovers the WAL in place."""
    p = Path(path)
    try:
        if not p.is_file() or p.stat().st_size < 100:
            return False
        with open(p, "rb") as f:
            if f.read(16) != SQLITE_HEADER:
                return False
    except OSError:
        return False
    for opener in (lambda: sqlite3.connect(ro_uri(p), uri=True),
                   lambda: sqlite3.connect(str(p))):
        try:
            conn = opener()
            try:
                ok = conn.execute(
                    "PRAGMA integrity_check").fetchone()[0] == "ok"
                has = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE "
                    "type='table' AND name='patients'").fetchone()
                return bool(ok and has)
            finally:
                conn.close()
        except sqlite3.Error:
            continue
    return False


def start_empty_in(dest, lang="en", default_dir=None):
    """User-confirmed fresh start in `dest` (H3). Folder is created
    and proven writable BEFORE the pointer is touched, so failure
    leaves the original pointer exactly as it was. Refuses when a
    clinic.db already exists there (never an overwrite)."""
    dest = Path(dest).expanduser()
    if (dest / "clinic.db").exists():
        raise ValueError("folder already holds a database")
    dest.mkdir(parents=True, exist_ok=True)
    if not folder_writable(dest):
        raise OSError("folder is not writable: %s" % dest)
    write_pointer(dest, lang=lang, default_dir=default_dir, fresh=True)
    return dest


def resolve_data_dir(default_dir=None):
    """Effective data folder. Env override wins. No pointer ->
    default. Pointer -> target only if writable and holding a
    valid clinic.db (or a confirmed fresh start with no DB yet);
    otherwise raise unavailable and create nothing."""
    if default_dir is None:
        override = os.environ.get("ANADOCTORFADY_DATA_DIR")
        if override:
            return Path(override).expanduser()
    base = Path(default_dir) if default_dir else default_data_dir()
    pointed = read_pointer_full(base)
    if pointed is None:
        return base
    target, lang = pointed["path"], pointed["lang"]
    if not target.is_dir():
        raise DataLocationUnavailable(target, lang, "missing")
    if not folder_writable(target):
        raise DataLocationUnavailable(target, lang, "readonly")
    if valid_clinic_db(target / "clinic.db"):
        if pointed["fresh"]:
            # The confirmed fresh database now exists: clear the
            # flag so a later disappearance refuses again.
            try:
                write_pointer(target, lang=lang, default_dir=base)
            except OSError:
                pass
        return target
    if pointed["fresh"] and not (target / "clinic.db").exists():
        return target  # confirmed empty start; caller creates DB
    raise DataLocationUnavailable(target, lang, "no_database")
