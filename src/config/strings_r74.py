"""print header designer (doctor name, logo
position + size, live preview) in Settings.

EN/AR dicts merged into src.config.strings (same pattern as
strings_r73); settings_print_header also reads these dicts
directly with a t fallback, so the designer stays bilingual
either way. Every key needs EN + AR.
"""
EN = {
    "settings.print_header_title": "Print header (all printouts):",
    "settings.doctor_name": "Doctor name:",
    "settings.header_position": "Header position:",
    "settings.header_pos_left": "Top left",
    "settings.header_pos_center": "Top centre",
    "settings.header_pos_right": "Top right",
    "settings.logo_size": "Logo size:",
    "settings.logo_size_small": "Small",
    "settings.logo_size_medium": "Medium",
    "settings.logo_size_large": "Large",
    "settings.header_preview": "Preview:",
    "settings.header_hint": "The doctor name, address, phones and logo above appear on every printout (report, prescription, invoice, referral) at the chosen position and size.",
}
AR = {
    "settings.print_header_title": "ترويسة الطباعة (كل المطبوعات):",
    "settings.doctor_name": "اسم الطبيب:",
    "settings.header_position": "موضع الترويسة:",
    "settings.header_pos_left": "أعلى اليسار",
    "settings.header_pos_center": "أعلى الوسط",
    "settings.header_pos_right": "أعلى اليمين",
    "settings.logo_size": "حجم الشعار:",
    "settings.logo_size_small": "صغير",
    "settings.logo_size_medium": "متوسط",
    "settings.logo_size_large": "كبير",
    "settings.header_preview": "معاينة:",
    "settings.header_hint": "اسم الطبيب والعنوان والهواتف والشعار أعلاه تظهر على كل مطبوعة (التقرير والوصفة والفاتورة والإحالة) بالموضع والحجم المختارين.",
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    d = AR if lang == "ar" else EN
    if key in d:
        return d[key]
    from src.config.strings import t
    return t(key, lang)
