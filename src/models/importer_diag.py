"""importer production route + failure diagnostics.

the user's first real import failed with the sqlcmd error detail
swallowed, leaving nothing to debug from. Every sqlcmd-stage
failure now writes reports/import_error_<timestamp>.txt holding
the stage, instance, backup path and the sqlcmd error text, and
the error dialog shows a short detail line plus that log path so
the user can send the file. NO patient data ever goes in: only
paths, the stage, and sqlcmd's own error messages."""
from datetime import datetime
from pathlib import Path


def write_import_error_log(err, bak_path, reader=None,
                           report_dir=None):
    """Save the diagnostic log; return its path or "" (a log
    failure must never mask the real import error)."""
    try:
        if report_dir is None:
            from src.config.settings import REPORTS
            report_dir = REPORTS
        folder = Path(report_dir)
        folder.mkdir(parents=True, exist_ok=True)
        name = "import_error_%s.txt" % datetime.now().strftime(
            "%Y-%m-%d_%H-%M-%S")
        lines = [
            "ANADOCTORFADY import error log",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "stage: %s" % (getattr(err, "stage", "") or "?"),
            "code: %s" % getattr(err, "code", "?"),
            "backup file: %s" % bak_path,
            "sqlcmd: %s" % (getattr(reader, "sqlcmd", None) or "?"),
            "instance: %s" % (getattr(reader, "instance", None)
                              or "?"),
        ]
        for attempt in getattr(reader, "attempts", []) or []:
            lines.append("attempt: %s" % attempt)
        lines += ["", "sqlcmd error detail:",
                  str(getattr(err, "detail", "") or "(none)")]
        path = folder / name
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return str(path)
    except Exception:
        return ""


def run_import_from_bak(bak_path, lang="en", entered_by="",
                        progress=None, report_dir=None, reader=None):
    """Production route: sqlcmd restore-to-temp + import. Any
    failure writes a diagnostic log (stage, instance, backup
    path, sqlcmd detail -- no patient data) beside the import
    reports and carries its path on the error for the dialog."""
    from src.models.importer_core import ImporterError
    from src.models.importer_run import run_import
    from src.models.importer_sqlcmd import SqlcmdReader
    reader = reader or SqlcmdReader(bak_path, progress=progress)

    def _progress(stage):
        reader.stage = stage
        if progress:
            progress(stage)

    reader.progress = _progress
    try:
        with reader:
            return run_import(reader, lang=lang,
                              entered_by=entered_by,
                              progress=_progress,
                              report_dir=report_dir)
    except ImporterError as e:
        if not e.stage:
            e.stage = getattr(reader, "stage", "") or "importing"
        e.log_path = write_import_error_log(
            e, bak_path, reader=reader, report_dir=report_dir)
        raise
    except Exception as e:
        err = ImporterError("generic", str(e),
                            stage=getattr(reader, "stage", "")
                            or "importing")
        err.log_path = write_import_error_log(
            err, bak_path, reader=reader, report_dir=report_dir)
        raise err

def undo_report_text(stats, lang):
    from src.config.strings import t
    ar = lang == "ar"
    rows = [
        ("تاريخ الاستيراد المتراجع عنه", "Import batch undone",
         stats["batch"]),
        ("مرضى أُزيلوا (أنشأهم الاستيراد)",
         "Patients removed (created by the import)",
         stats["patients"]),
        ("مرضى موجودون أصلاً بقوا",
         "Pre-existing patients kept", stats["kept_patients"]),
        ("معالجات أُزيلت", "Procedures removed",
         stats["procedures"]),
        ("سجلات مالية أُزيلت", "Financial records removed",
         stats["financials"]),
        ("مصروفات أُزيلت", "Expenses removed", stats["expenses"]),
        ("مصروفات مخبر أُزيلت", "Lab expenses removed",
         stats["lab_expenses"]),
        ("قوالب أسعار أُزيلت", "Price templates removed",
         stats["templates"]),
        ("صور أُزيلت", "Images removed", stats["images"]),
    ]
    lines = [t("import.undo_report_title", lang),
             datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    lines += ["%s: %s" % (a if ar else e, v) for a, e, v in rows]
    return "\n".join(lines) + "\n"


def save_undo_report(report, report_dir):
    if report_dir is None:
        from src.config.settings import REPORTS
        report_dir = REPORTS
    folder = Path(report_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = "import_undo_report_%s.txt" % datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S")
    path = folder / name
    path.write_text(report, encoding="utf-8")
    return str(path)

def images_report_text(stats, lang):
    from src.config.strings import t
    ar = lang == "ar"
    rows = [
        ("صور مستوردة", "Images imported", stats["imported"]),
        ("صور موجودة أصلاً (تُخطيت)",
         "Images already present (skipped)", stats["already"]),
        ("مجلدات مرضى مطابقة", "Matched patient folders",
         stats["matched_folders"]),
        ("مجلدات غير مطابقة", "Unmatched folders",
         stats["unmatched_folders"]),
        ("ملفات في مجلدات غير مطابقة",
         "Files in unmatched folders", stats["unmatched_files"]),
        ("ملفات غير مقروءة", "Unreadable files",
         stats["unreadable"]),
    ]
    lines = [t("import.images_report_title", lang),
             datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    lines += ["%s: %s" % (a if ar else e, v) for a, e, v in rows]
    return "\n".join(lines) + "\n"


def save_images_report(report, report_dir):
    if report_dir is None:
        from src.config.settings import REPORTS
        report_dir = REPORTS
    folder = Path(report_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = "images_import_report_%s.txt" % datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S")
    path = folder / name
    path.write_text(report, encoding="utf-8")
    return str(path)
