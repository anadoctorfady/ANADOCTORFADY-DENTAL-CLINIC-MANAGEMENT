"""compact patient file numbers (Settings,
admin only). EN/AR dicts merged into src.config.strings.
Every key needs EN + AR."""

EN = {
    "compact.button": "Compact file numbers...",
    "compact.confirm_title": "Compact file numbers?",
    "compact.confirm": "This renumbers all {patients} patients so file numbers run 1, 2, 3... with no gaps (highest number now {max}). Treatments, payments, images and history move with each patient. A full backup is taken automatically first. Continue?",
    "compact.already_title": "Already connected",
    "compact.already": "File numbers already run 1, 2, 3... with no gaps. Nothing was changed.",
    "compact.pending_title": "Sync pending",
    "compact.pending": "There are {pending} unsynced changes. Renumbering now would corrupt sync, so nothing was changed. Sync first, then try again.",
    "compact.done_title": "File numbers compacted",
    "compact.done": "Done: {patients} patients renumbered with no gaps. Backup saved to:\n{backup}\nOld-to-new mapping report:\n{report}",
    "compact.err_title": "Compact failed",
    "compact.err": "Nothing was renumbered. Error: {error}",
    "settings.header_line_logo": "Logo:",
    "settings.header_line_clinic": "Clinic name:",
    "settings.header_line_doctor": "Doctor name:",
    "settings.header_line_address": "Address:",
    "settings.header_line_phones": "Phones:",
    "settings.header_new_line": "New line",
    "settings.header_beside": "Beside previous",
}

AR = {
    "compact.button": "ضغط أرقام الملفات...",
    "compact.confirm_title": "ضغط أرقام الملفات؟",
    "compact.confirm": "سيُعاد ترقيم كل المرضى ({patients}) بحيث تسير أرقام الملفات 1، 2، 3... دون فجوات (أعلى رقم الآن {max}). المعالجات والدفعات والصور والسجل تنتقل مع كل مريض. وتؤخذ نسخة احتياطية كاملة تلقائياً أولاً. متابعة؟",
    "compact.already_title": "متصلة أصلاً",
    "compact.already": "أرقام الملفات تسير أصلاً 1، 2، 3... دون فجوات. لم يتغير شيء.",
    "compact.pending_title": "مزامنة معلّقة",
    "compact.pending": "يوجد {pending} تغيير غير مزامَن. إعادة الترقيم الآن تفسد المزامنة، فلم يتغير شيء. زامِن أولاً ثم حاول مجدداً.",
    "compact.done_title": "تم ضغط أرقام الملفات",
    "compact.done": "تم: أُعيد ترقيم {patients} مريضاً دون فجوات. النسخة الاحتياطية في:\n{backup}\nتقرير الربط بين القديم والجديد في:\n{report}",
    "compact.err_title": "فشل الضغط",
    "compact.err": "لم يُعاد ترقيم شيء. الخطأ: {error}",
    "settings.header_line_logo": "الشعار:",
    "settings.header_line_clinic": "اسم العيادة:",
    "settings.header_line_doctor": "اسم الطبيب:",
    "settings.header_line_address": "العنوان:",
    "settings.header_line_phones": "الهواتف:",
    "settings.header_new_line": "سطر جديد",
    "settings.header_beside": "بجانب السابق",
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    table = AR if lang == "ar" else EN
    if key in table:
        return table[key]
    from src.config.strings import t
    return t(key, lang)
