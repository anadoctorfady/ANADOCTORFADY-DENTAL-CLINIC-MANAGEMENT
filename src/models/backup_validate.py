"""Backup / restore validation (Item 9; full backup ). New
backups are ONE.bak archive (DB + images + reports); old db-only
.bak/.db and.sql still restore. Validates FIRST, touches live
data only after: corrupt files refused with nothing changed,
current state auto-backed-up before any restore, archive restore
swaps DB + folders together and rolls back on failure."""
import sqlite3
from datetime import datetime
from pathlib import Path

from src.config.data_location import ro_uri
from src.models import full_backup as _fb
from src.models import restore_swap as _rs
from src.models.database import DB, init_db, restore_db

# messages are SINGLE-language; BAD_MSG/OK_MSG are legacy
# bilingual compat only. bad_msg/ok_msg take lang (None = app lang).
BAD_MSG = ("Invalid backup file / ملف النسخة الاحتياطية غير صالح:\n"
           "This file is not an ANADOCTORFADY backup and cannot be restored. "
           "Nothing was changed.\n"
           "هذا الملف ليس نسخة احتياطية من ANADOCTORFADY ولا يمكن استعادته. "
           "لم يتغير أي شيء.")
_BAD = {"en": "Invalid backup file:\nThis file is not an ANADOCTORFADY backup "
              "and cannot be restored. Nothing was changed.",
        "ar": "ملف النسخة الاحتياطية غير صالح:\nهذا الملف ليس نسخة احتياطية "
              "من ANADOCTORFADY ولا يمكن استعادته. لم يتغير أي شيء."}
_OK = {"en": "Restored successfully.\nA backup of the previous database was saved first.",
       "ar": "تمت الاستعادة بنجاح.\nتم حفظ نسخة احتياطية من قاعدة البيانات السابقة أولاً."}
def _lang(lang):
    if lang in ("en", "ar"):
        return lang
    try:
        from src.models.database import get_setting
        return "ar" if (get_setting("language", "en") or "en") == "ar" else "en"
    except Exception:
        return "en"
def bad_msg(lang=None):
    return _BAD[_lang(lang)]
def ok_msg(lang=None):
    return _OK[_lang(lang)]
# init_db indexes these columns, so a foreign "patients" table
# without them would break mid-restore: refused up front.
REQUIRED_PATIENT_COLUMNS = {"file_number", "first_name", "full_name",
                            "mobile1", "mobile2", "emergency_phone",
                            "birth_date_greg"}
OK_MSG = _OK["en"] + " / " + _OK["ar"]  # legacy bilingual, compat only


def validate_backup_file(path, lang=None):
    """(ok, message): True only for a clinic-schema DB / archive /
    .sql dump mentioning patients. Never raises for a bad file."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return False, (("الملف غير موجود: " if _lang(lang) == "ar" else "File not found: ") + str(p))
    if p.suffix.lower() == ".sql":
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return False, bad_msg(lang)
        if "patients" in text and "CREATE TABLE" in text:
            return True, ""
        return False, bad_msg(lang)
    if _fb.is_archive(p):
        ok, _manifest = _fb.validate_archive(p)
        return (True, "") if ok else (False, bad_msg(lang))
    if p.suffix.lower() not in (".db", ".bak"):
        return False, bad_msg(lang)
    for opener in (lambda: sqlite3.connect(ro_uri(p), uri=True),
                   lambda: sqlite3.connect(str(p))):
        try:
            conn = opener()
            try:
                cols = {r[1] for r in conn.execute(
                    "PRAGMA table_info(patients)")}
                if not REQUIRED_PATIENT_COLUMNS <= cols:
                    return False, bad_msg(lang)
                if conn.execute("PRAGMA integrity_check"
                                ).fetchone()[0] != "ok":
                    return False, bad_msg(lang)
                return True, ""
            finally:
                conn.close()
        except Exception:
            continue  # hot WAL without -shm: retry read-write
    return False, bad_msg(lang)


def restore_backup_safe(path, lang=None):
    """Validate -> auto-backup -> restore. (ok, msg, auto_backup).
    Invalid file: (False, bad_msg, None), live DB untouched."""
    ok, msg = validate_backup_file(path, lang)
    if not ok:
        return False, msg, None
    if _fb.is_archive(Path(path)):
        # Refuse dangerous targets / unreadable settings before
        # the auto-backup and any change (M4/H5).
        try:
            from src.models.full_restore import (
                _machine_settings, check_restore_targets)
            check_restore_targets(DB)
            _machine_settings(DB)
        except Exception as e:
            _m = ("تم رفض الاستعادة: " if _lang(lang) == "ar"
                  else "Restore refused: ")
            return False, _m + str(e), None
    try:
        auto = _auto_backup()
    except Exception as e:
        # Current DB cannot be backed up (locked/corrupt): refuse the
        # restore rather than risk losing it. Nothing is changed.
        _m = ("تعذر نسخ قاعدة البيانات الحالية احتياطياً، تم رفض الاستعادة: " if _lang(lang) == "ar"
              else "Cannot back up the current database, restore refused: ")
        return False, (_m + str(e)), None
    p = Path(path)
    try:
        if _fb.is_archive(p):
            from src.models.full_restore import restore_archive
            restore_archive(p, DB, init_db)
        elif p.suffix.lower() == ".sql":
            _rs.checkpoint_db(DB)  # refuse while WAL busy (H4)
            restore_db(p)
        else:
            # Checkpoint first; sidecars removed only once empty,
            # never unlinked blindly under a live connection.
            _rs.replace_db_file(p, DB)
            init_db()
        # Safety net: a.bak copied while its source had uncheckpointed
        # WAL frames can be corrupt — verify, and roll back to the
        # auto-backup instead of leaving a broken live database.
        chk = sqlite3.connect(str(DB))
        try:
            good = chk.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            chk.close()
        if not good:
            raise ValueError("restored database failed integrity_check")
    except Exception as e:
        try:
            _restore_db_from_auto(auto)
            init_db()
        except Exception:
            pass
        _m = ("فشلت الاستعادة: " if _lang(lang) == "ar" else "Restore failed: ") + str(e)
        _m += ("\nتم نسخ قاعدة البيانات السابقة احتياطياً إلى:\n" if _lang(lang) == "ar"
               else "\nYour previous database was backed up to:\n") + auto
        return False, _m, auto
    return True, ok_msg(lang), auto


def default_backup_name(now=None):
    """pre-filled save-dialog name with date+time.
    `now` is injectable for tests."""
    moment = now if now is not None else datetime.now()
    return moment.strftime("ANADOCTORFADY_backup_%Y-%m-%d_%H-%M-%S.bak")


def _auto_backup():
    """Full archive of the current state in BACKUPS; returns path."""
    from src.models import database as _dbmod
    backups = _dbmod.BACKUPS
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime(
        "auto_backup_%Y-%m-%d_%H-%M-%S_%f")
    dest = backups / (stamp + ".bak")
    n = 1
    while dest.exists():  # same instant: never overwrite
        n += 1
        dest = backups / ("%s_%d.bak" % (stamp, n))
    return _fb.create_full_backup(dest, DB)["path"]


def _restore_db_from_auto(auto):
    if _fb.is_archive(auto):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _fb.extract_archive(auto, td)
            _rs.replace_db_file(Path(td) / "clinic.db", DB)
    else:
        _rs.replace_db_file(auto, DB)


def export_backup_info(dest_path):
    """Full backup (DB + images + reports) to dest. Info dict."""
    dest = Path(dest_path)
    if dest.suffix.lower() not in (".bak", ".db"):
        dest = dest.with_suffix(".bak")
    return _fb.create_full_backup(dest, DB)


def export_backup(dest_path):
    """Full backup to dest (.bak archive). Returns the path str."""
    return export_backup_info(dest_path)["path"]
