"""import orchestration + reconciliation report.
run_import is reader-agnostic (SqlcmdReader in production, fake
reader in tests). Outcomes: {"status": "ok",...} or
{"status": "unknown", "schema_export":...} (never guessed).
A failed import rolls back and removes its image files; failures
AFTER the commit (sync queue, report save) never do either."""
import os
from datetime import datetime
from pathlib import Path

from src.config.strings import t
from src.models.importer_core import (NAWAJIDH_OPTIONAL, detect_program,
                                      schema_export_text)

_TABLES = ("info", "Treatment", "current_treat") + NAWAJIDH_OPTIONAL


def can_import(role):
    """Admin only."""
    return role == "admin"


def run_import(reader, lang="en", entered_by="", today=None,
               scans_dir=None, report_dir=None, progress=None):
    progress = progress or (lambda stage: None)
    schema = reader.schema()
    if detect_program(schema) is None:
        return {"status": "unknown", "schema_export": schema_export_text(
                    schema, reader.row_counts())}
    have = {name.lower() for name in schema}
    data = {}
    for table in _TABLES:
        data[table] = reader.rows(table) \
            if table.lower() in have else []
    progress("importing")
    from src.models.database import get_connection, init_db
    from src.models.importer_write import write_nawajidh
    init_db()
    conn = get_connection()
    stats = {}
    try:
        conn.execute("BEGIN")
        write_nawajidh(conn, data, lang=lang, entered_by=entered_by, today=today,
                       scans_dir=scans_dir, stats=stats)
        conn.commit()
    except Exception:
        # Commit never happened: roll back and remove image files
        # written for rows that do not exist.
        conn.rollback()
        for path in stats.get("_files", []):
            try:
                os.unlink(path)
            except OSError:
                pass
        raise
    finally:
        conn.close()
    # Past the commit the import HAS happened: a sync-queue (or
    # report-save) failure must never delete imported images or
    # report the import as failed.
    try:
        _queue_sync(stats)  # deferred: queue_change commits
    except Exception:
        stats["sync_queue_failed"] = stats.get(
            "sync_queue_failed", 0) + 1
    report = render_report(stats, lang)
    try:
        path = _save_report(report, report_dir)
    except Exception:
        path = ""
        stats["report_save_failed"] = 1
    return {"status": "ok", "stats": stats, "report": report, "report_path": path}


from src.models.importer_diag import run_import_from_bak  # noqa: E402,F401


def _save_report(report, report_dir):
    if report_dir is None:
        from src.config.settings import REPORTS
        report_dir = REPORTS
    folder = Path(report_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = "import_report_%s.txt" % datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S")
    path = folder / name
    path.write_text(report, encoding="utf-8")
    return str(path)


def render_report(stats, lang="en"):
    """Reconciliation report text in the chosen language."""
    ar = lang == "ar"
    L = []
    L.append(t("import.report_title", lang))
    L.append(datetime.now().strftime("%Y-%m-%d %H:%M"))
    L.append("")
    raw = [
        ("المرضى المستوردون", "Patients imported", stats["patients"]),
        ("المتخطون للتكرار", "Skipped as duplicates", len(stats["skipped_duplicates"])),
        ("المعالجات المقترحة (خطة بلا تاريخ في البرنامج السابق)",
         "Proposed treatments (undated plan, as in the previous program)", stats["sessions"]),
        ("المعالجات المنجزة (مراحل مؤرخة بدفعاتها)",
         "Completed treatments (dated stages with their payments)", stats["payments"]),
        ("مصروفات المواد", "Material expenses", stats["expenses"]),
        ("مصروفات المخبر", "Lab expenses", stats["lab_expenses"]),
        ("قوالب الأسعار المضافة", "Price templates added", stats["templates_added"]),
        ("قوالب موجودة أصلاً", "Templates already present", stats["templates_skipped"]),
        ("الصور", "Images", stats["images"]),
        ("صور بصيغة غير معروفة", "Images with unknown format", stats["images_unknown_format"]),
        ("تواريخ ولادة تقريبية من العمر",
         "Approximate birth dates from age", stats["approx_birth"]),
        ("تواريخ غير مقروءة استُبدلت بتاريخ الزيارة", "Unreadable dates replaced by the visit date",
         stats["date_fallbacks"]),
        ("أرقام أسنان غير صالحة", "Invalid tooth numbers", stats["invalid_teeth"]),
        ("معالجات مقترحة بلا تاريخ (لا تاريخ لها في البرنامج السابق)",
         "Proposed treatments with no date (none recorded in the previous program)",
         stats.get("proposed_undated", 0)),
        ("أرقام أسنان غير واضحة نُقلت كما هي مسجلة",
         "Unclear tooth values kept exactly as recorded",
         stats.get("raw_teeth_preserved", 0)),
        ("مراحل منجزة قديمة أُكملت تفاصيلها",
         "Earlier completed stages completed with their details",
         stats.get("completed_converted", 0)),
        ("معالجات منجزة بوقت العمل الدقيق كما هو مسجل",
         "Completed treatments with their exact recorded work time",
         stats.get("completed_times", 0)),
        ("سجلات بلا مريض", "Rows with no patient", stats["orphan_rows"]),
        ("مرضى مستوردون سابقاً (تُخطوا)", "Patients already imported (skipped)",
         stats.get("already_patients", 0)),
        ("معالجات/دفعات مستوردة سابقاً (تُخطيت)", "Treatments/payments already imported (skipped)",
         stats.get("already_sessions", 0)
         + stats.get("already_payments", 0)),
        ("مصروفات مستوردة سابقاً (تُخطيت)", "Expenses already imported (skipped)",
         stats.get("already_expenses", 0)
         + stats.get("already_lab_expenses", 0)),
        ("صور مستوردة سابقاً (تُخطيت)", "Images already imported (skipped)",
         stats.get("already_images", 0)),
        ("مرضى مكررون أُلحقت سجلاتهم بالمريض الموجود", "Duplicates attached to existing patient",
         stats.get("duplicates_attached", 0)),
        ("مرضى محذوفون لم يُعاد إنشاؤهم", "Deleted patients not recreated",
         stats.get("deleted_patients_skipped", 0)),
        ("صفوف فشل إدراجها في قائمة المزامنة", "Rows that failed sync queueing",
         stats.get("sync_queue_failed", 0)),
    ]
    rows = [(a if ar else e, v) for a, e, v in raw]
    for label, value in rows:
        L.append("%s: %s" % (label, value))
    if stats["skipped_duplicates"]:
        L.append("")
        L.append("المتخطون:" if ar else "Skipped duplicates:")
        L.extend("  " + n for n in stats["skipped_duplicates"])
    if stats["price_lists"]:
        L.append("")
        L.append("قوائم الأسعار المستوردة:" if ar
                 else "Imported price lists:")
        for lst, name, price in stats["price_lists"]:
            L.append("  %s | %s | %g" % (lst, name, price))
    L.append("")
    L.append("مطابقة الأرصدة (القديم = المقترح - المدفوع):" if ar
             else "Balance check (old = proposed - paid):")
    for b in stats["balances"]:
        L.append("  #%s %s | %g -> %g | %s"
                 % (b["file"], b["name"], b["old"], b["new"], "OK" if b["ok"] else "MISMATCH"))
    L.append("%s: %g -> %g | %s" % (
        "المجموع" if ar else "Total",
        stats["balance_total_old"], stats["balance_total_new"],
        "OK" if stats["balance_ok"] else "MISMATCH"))
    return "\n".join(L) + "\n"


def _queue_sync(stats):
    """Queue imported money rows for sync AFTER the commit
    (queue_change commits per row). Failures are counted in
    stats, never raised into the committed import."""
    pending = stats.pop("_sync", [])
    if not pending:
        return
    from src.models.database import get_connection
    from src.models.finance_sync import queue_synced_row
    conn = get_connection()
    failed = 0
    try:
        for table, rid in pending:
            try:
                queue_synced_row(conn, table, rid)
            except Exception:
                failed += 1  # import already committed; keep going
    finally:
        conn.close()
    if failed:
        stats["sync_queue_failed"] = stats.get(
            "sync_queue_failed", 0) + failed
