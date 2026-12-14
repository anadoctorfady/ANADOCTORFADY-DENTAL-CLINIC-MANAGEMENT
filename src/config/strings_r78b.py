"""print-header images + specialty.

Syndicate prescription header image, name/specialty/certificates
image, specialty & certificates text line, and per-image stretch
(width/height in mm) in the Settings print-header designer.
EN/AR dicts merged into src.config.strings; the designer also
reads these dicts directly with a t fallback. Every key needs
EN + AR; Arabic values carry no Latin letters.
"""
EN = {
    "settings.header_line_syndicate":
        "Syndicate prescription header image:",
    "settings.header_line_specialty": "Specialty & certificates:",
    "settings.header_line_cert_image":
        "Name/specialty/certificates image:",
    "settings.header_image_none": "No image",
    "settings.header_image_add": "Add image…",
    "settings.header_image_change": "Change image…",
    "settings.header_image_remove": "Remove image",
    "settings.header_image_pick_title": "Choose header image",
    "settings.header_image_invalid_title": "Invalid image",
    "settings.header_image_invalid":
        "That file is not a valid image. Nothing was saved.",
    "settings.logo_stretch": "Logo stretch (mm):",
    "settings.syndicate_stretch": "Syndicate image stretch (mm):",
    "settings.cert_image_stretch": "Certificates image stretch (mm):",
    "settings.stretch_width": "Width",
    "settings.stretch_height": "Height",
    "settings.stretch_hint":
        "Leave width and height empty for the automatic size. "
        "Set width alone to stretch an image across the top; "
        "width up to 186 and height up to 80, larger values are "
        "reduced so nothing is ever cut off on the page.",
}
AR = {
    "settings.header_line_syndicate": "صورة ترويسة وصفة النقابة:",
    "settings.header_line_specialty": "الاختصاص والشهادات:",
    "settings.header_line_cert_image":
        "صورة الاسم والاختصاص والشهادات:",
    "settings.header_image_none": "لا توجد صورة",
    "settings.header_image_add": "إضافة صورة…",
    "settings.header_image_change": "تغيير الصورة…",
    "settings.header_image_remove": "إزالة الصورة",
    "settings.header_image_pick_title": "اختيار صورة الترويسة",
    "settings.header_image_invalid_title": "صورة غير صالحة",
    "settings.header_image_invalid":
        "هذا الملف ليس صورة صالحة. لم يتم حفظ أي شيء.",
    "settings.logo_stretch": "تمديد الشعار (ملليمتر):",
    "settings.syndicate_stretch": "تمديد صورة النقابة (ملليمتر):",
    "settings.cert_image_stretch": "تمديد صورة الشهادات (ملليمتر):",
    "settings.stretch_width": "العرض",
    "settings.stretch_height": "الارتفاع",
    "settings.stretch_hint":
        "اترك العرض والارتفاع فارغين للحجم التلقائي. حدّد العرض "
        "وحده لتمديد الصورة عبر أعلى الصفحة؛ العرض حتى 186 "
        "والارتفاع حتى 80، والقيم الأكبر تُخفَّض حتى لا يُقتطع "
        "شيء من الصفحة أبداً.",
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    table = AR if lang == "ar" else EN
    if key in table:
        return table[key]
    from src.config.strings import t
    return t(key, lang)
