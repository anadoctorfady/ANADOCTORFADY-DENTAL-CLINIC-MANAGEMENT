"""user-chosen file number for a new patient.
EN/AR dicts merged into src.config.strings. Every key needs
EN + AR; EN has no Arabic, AR has no Latin words (placeholders
and digits are data)."""

EN = {
    "patient.file_number_choice": "File number:",
    "patient.free_numbers": "Free numbers: {numbers}",
    "patient.free_numbers_more": (
        "Free numbers: {numbers} and {more} more "
        "({total} in total)"),
    "patient.free_numbers_none": "No free numbers below {next}.",
    "patient.err_file_number_invalid": (
        "The file number must be a whole number greater than "
        "zero. Nothing was saved."),
    "patient.err_file_number_live": (
        "File number {n} already belongs to a current patient. "
        "Choose a free number, or keep the next number. "
        "Nothing was saved."),
    "patient.err_file_number_pending_sync": (
        "File number {n} belonged to a deleted patient and "
        "there are unsynced changes for it. Sync first, then "
        "try again. Nothing was saved."),
    "patient.err_file_number_folder_blocked": (
        "The images folder for file number {n} could not be "
        "moved safely, so the number was not reused. "
        "Nothing was saved."),
    "patient.err_file_number_folder_move_failed": (
        "The patient was saved with file number {n}, but the "
        "deleted patient's images folder could not be renamed. "
        "The images are safe in a temporary folder; please "
        "tell the developer before adding more images."),
}

AR = {
    "patient.file_number_choice": "رقم الملف:",
    "patient.free_numbers": "الأرقام الحرة: {numbers}",
    "patient.free_numbers_more": (
        "الأرقام الحرة: {numbers} و{more} أخرى "
        "({total} في المجموع)"),
    "patient.free_numbers_none": "لا توجد أرقام حرة دون {next}.",
    "patient.err_file_number_invalid": (
        "يجب أن يكون رقم الملف عدداً صحيحاً أكبر من الصفر. "
        "لم يُحفظ شيء."),
    "patient.err_file_number_live": (
        "رقم الملف {n} يخص مريضاً حالياً أصلاً. "
        "اختر رقماً حراً، أو أبقِ الرقم التالي. "
        "لم يُحفظ شيء."),
    "patient.err_file_number_pending_sync": (
        "رقم الملف {n} كان لمريض محذوف وتوجد تغييرات "
        "غير مزامَنة تخصه. زامِن أولاً ثم حاول مجدداً. "
        "لم يُحفظ شيء."),
    "patient.err_file_number_folder_blocked": (
        "تعذّر نقل مجلد صور رقم الملف {n} بأمان، "
        "لذلك لم يُعَد استعمال الرقم. لم يُحفظ شيء."),
    "patient.err_file_number_folder_move_failed": (
        "حُفظ المريض برقم الملف {n}، لكن تعذّرت إعادة "
        "تسمية مجلد صور المريض المحذوف. الصور آمنة في "
        "مجلد مؤقت؛ أخبر المطوّر قبل إضافة صور أخرى."),
}


def format_free_hint(free, next_number, lang="en", cap=20):
    """Bilingual hint listing free numbers, capped display with
    the total count when there are many."""
    if not free:
        return tr("patient.free_numbers_none", lang).format(
            next=next_number)
    shown = ", ".join(str(n) for n in free[:cap])
    if len(free) <= cap:
        return tr("patient.free_numbers", lang).format(
            numbers=shown)
    return tr("patient.free_numbers_more", lang).format(
        numbers=shown, more=len(free) - cap, total=len(free))


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    table = AR if lang == "ar" else EN
    if key in table:
        return table[key]
    from src.config.strings import t
    return t(key, lang)
