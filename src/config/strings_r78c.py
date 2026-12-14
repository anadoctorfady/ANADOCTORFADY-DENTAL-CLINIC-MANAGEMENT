"""X-ray/image storage folder (off drive C).

EN/AR dicts merged into src.config.strings. Every key needs
EN + AR; Arabic values carry no Latin letters (placeholders
are data)."""
EN = {
    "settings.images_dir": "X-ray and image folder:",
    # Overrides the note: reports still stay put, images move.
    "settings.storage_note": (
        "The reports folder is used from now on; existing "
        "reports are NOT moved automatically. Choosing an "
        "X-ray and image folder moves the existing images "
        "there safely (copied and verified first)."),
    "settings.images_note": (
        "X-rays, scans and sensor images can live in a folder "
        "on another disk. Choosing a folder moves the existing "
        "images there safely (copied and verified first); new "
        "images are then saved there. Use default moves them "
        "back beside the database."),
    "settings.images_pick_title": "Choose the X-ray and image folder",
    "settings.images_confirm_title": "Move images?",
    "settings.images_confirm": (
        "Move all existing X-ray and image files to:\n{path}\n\n"
        "They are copied and verified before anything changes. "
        "If anything fails, the images stay where they are."),
    "settings.images_reset_confirm": (
        "Move all X-ray and image files back to the default "
        "folder beside the database?\n\nThey are copied and "
        "verified before anything changes."),
    "settings.images_progress_title": "Moving images",
    "settings.images_progress": "Copying and verifying: {done} of {total}",
    "settings.images_done_title": "Images moved",
    "settings.images_done": (
        "{n} image file(s) are now in:\n{path}\n\n"
        "New X-rays, scans and sensor images will be saved there."),
    "settings.images_kept_old": (
        "{n} old copy/copies could not be removed and were kept "
        "in the previous folder; nothing was lost."),
    "settings.images_err_title": "Images not moved",
    "settings.images_err_same": "That is already the image folder.",
    "settings.images_err_inside": (
        "Choose a folder outside the current image and data "
        "folders."),
    "settings.images_err_not_folder": "That path is not a folder.",
    "settings.images_err_unwritable": (
        "That folder cannot be written to. Choose another folder."),
    "settings.images_err_source_missing": (
        "The current image folder is missing, so the images "
        "cannot be moved. Reconnect its disk first; nothing "
        "was changed."),
    "settings.images_err_collision": (
        "The chosen folder already holds a different file with "
        "the same name ({detail}). Nothing was changed; choose "
        "an empty folder."),
    "settings.images_err_generic": (
        "Moving the images failed ({detail}). The images stay "
        "in the previous folder; nothing was lost."),
    "settings.images_missing_title": "Image folder missing",
    "settings.images_missing": (
        "The chosen X-ray and image folder is not available:\n"
        "{path}\n\nIts disk may be disconnected. Existing "
        "images cannot be shown or saved until it is back. "
        "No replacement folder was created and nothing was "
        "deleted. Reconnect the disk, or change the folder "
        "in Settings."),
    "settings.images_clear_missing_confirm": (
        "The image folder is missing, so its images cannot be "
        "moved back. Use the default folder for new images "
        "instead?\n\nThe images on the missing disk are not "
        "deleted; they will simply not be shown until that "
        "folder is chosen again."),
    "settings.images_cleared": (
        "New images will be saved in the default folder. The "
        "images on the missing disk were not touched."),
    "settings.image_file_missing_title": "Image file missing",
    "settings.image_file_missing": (
        "This image file is not available ({name}). Its disk "
        "may be disconnected; reconnect it and try again."),
}
AR = {
    "settings.images_dir": "مجلد الأشعة والصور:",
    "settings.storage_note": (
        "مجلد التقارير يُستخدم من الآن فصاعداً؛ والتقارير "
        "الحالية لا تُنقل تلقائياً. أما اختيار مجلد للأشعة "
        "والصور فينقل الصور الموجودة إليه بأمان (تُنسخ "
        "وتُتحقق أولاً)."),
    "settings.images_note": (
        "يمكن حفظ الأشعة والمسوحات وصور الحساس في مجلد على "
        "قرص آخر. اختيار مجلد ينقل الصور الموجودة إليه بأمان "
        "(تُنسخ وتُتحقق أولاً)، ثم تُحفظ الصور الجديدة هناك. "
        "واستخدام الافتراضي يعيدها بجانب قاعدة البيانات."),
    "settings.images_pick_title": "اختيار مجلد الأشعة والصور",
    "settings.images_confirm_title": "نقل الصور؟",
    "settings.images_confirm": (
        "نقل كل ملفات الأشعة والصور الموجودة إلى:\n{path}\n\n"
        "تُنسخ وتُتحقق قبل تغيير أي شيء. وإن فشل أي شيء تبقى "
        "الصور حيث هي."),
    "settings.images_reset_confirm": (
        "إعادة كل ملفات الأشعة والصور إلى المجلد الافتراضي "
        "بجانب قاعدة البيانات؟\n\nتُنسخ وتُتحقق قبل تغيير "
        "أي شيء."),
    "settings.images_progress_title": "نقل الصور",
    "settings.images_progress": "النسخ والتحقق: {done} من {total}",
    "settings.images_done_title": "تم نقل الصور",
    "settings.images_done": (
        "أصبح {n} ملف صورة الآن في:\n{path}\n\n"
        "وستُحفظ الأشعة والمسوحات وصور الحساس الجديدة هناك."),
    "settings.images_kept_old": (
        "تعذّرت إزالة {n} نسخة قديمة فبقيت في المجلد السابق؛ "
        "ولم يضع شيء."),
    "settings.images_err_title": "لم تُنقل الصور",
    "settings.images_err_same": "هذا هو مجلد الصور الحالي أصلاً.",
    "settings.images_err_inside": (
        "اختر مجلداً خارج مجلدَي الصور والبيانات الحاليين."),
    "settings.images_err_not_folder": "هذا المسار ليس مجلداً.",
    "settings.images_err_unwritable": (
        "لا يمكن الكتابة في ذلك المجلد. اختر مجلداً آخر."),
    "settings.images_err_source_missing": (
        "مجلد الصور الحالي مفقود، فلا يمكن نقل الصور. أعد "
        "توصيل قرصه أولاً؛ ولم يتغير شيء."),
    "settings.images_err_collision": (
        "المجلد المختار يحمل أصلاً ملفاً مختلفاً بالاسم نفسه "
        "({detail}). لم يتغير شيء؛ اختر مجلداً فارغاً."),
    "settings.images_err_generic": (
        "فشل نقل الصور ({detail}). تبقى الصور في المجلد "
        "السابق؛ ولم يضع شيء."),
    "settings.images_missing_title": "مجلد الصور مفقود",
    "settings.images_missing": (
        "مجلد الأشعة والصور المختار غير متاح:\n{path}\n\n"
        "قد يكون قرصه غير موصول. لا يمكن عرض الصور الموجودة "
        "ولا حفظ جديدة حتى يعود. لم يُنشأ مجلد بديل ولم يُحذف "
        "شيء. أعد توصيل القرص، أو غيّر المجلد من الإعدادات."),
    "settings.images_clear_missing_confirm": (
        "مجلد الصور مفقود، فلا يمكن إعادة صوره. استخدام "
        "المجلد الافتراضي للصور الجديدة بدلاً من ذلك؟\n\n"
        "الصور على القرص المفقود لا تُحذف؛ بل لن تُعرض فقط "
        "حتى يُختار ذلك المجلد من جديد."),
    "settings.images_cleared": (
        "ستُحفظ الصور الجديدة في المجلد الافتراضي. ولم تُمس "
        "الصور على القرص المفقود."),
    "settings.image_file_missing_title": "ملف الصورة مفقود",
    "settings.image_file_missing": (
        "ملف هذه الصورة غير متاح ({name}). قد يكون قرصه غير "
        "موصول؛ أعد توصيله وحاول من جديد."),
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    table = AR if lang == "ar" else EN
    if key in table:
        return table[key]
    from src.config.strings import t
    return t(key, lang)
