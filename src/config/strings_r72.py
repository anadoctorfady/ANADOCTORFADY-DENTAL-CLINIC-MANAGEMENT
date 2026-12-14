"""undo last import. EN + AR, aggregated into
strings.py like strings_r69. Language purity as in strings_r69."""
EN = {
    "import.undo_button": "Undo last import…",
    "import.undo_none_title": "Nothing to undo",
    "import.undo_none": ("No import has been recorded yet, so "
                         "there is nothing to undo."),
    "import.undo_confirm_title": "Undo last import?",
    "import.undo_confirm": (
        "This removes what the import of {batch} created: "
        "{patients} patients (with everything recorded under "
        "them), {procedures} procedures, {financials} financial "
        "records, {expenses} expenses, {templates} price "
        "templates and {images} images.\n"
        "{kept} patients who already existed before that import "
        "stay, with their own data; only the records the import "
        "attached to them are removed.\n"
        "After undoing, you can import the same backup again. "
        "Take a full backup first if you are unsure. Continue?"),
    "import.undo_done_title": "Import undone",
    "import.undo_done": (
        "Removed {patients} imported patients, {procedures} "
        "procedures, {financials} financial records, {expenses} "
        "expenses, {templates} price templates and {images} "
        "images. {kept} pre-existing patients were kept.\n"
        "Report saved to:\n{path}"),
    "import.undo_report_title": "ANADOCTORFADY import undo report",
    "import.images_button": "Import images from folder…",
    "import.images_offer_title": "Import images too?",
    "import.images_offer": (
        "Some programs keep X-ray images in a folder outside "
        "the backup, one numbered folder per patient. Import "
        "those images now too?"),
    "import.images_use_default": (
        "Use this images folder?\n{path}"),
    "import.images_pick_title": (
        "Choose the images folder (numbered patient folders "
        "inside)"),
    "import.images_working": "Importing images… {done}/{total}",
    "import.images_done_title": "Images import finished",
    "import.images_done": (
        "Imported {imported} images ({already} already "
        "present). {unmatched} folders did not match a patient "
        "and were skipped; {unreadable} files could not be "
        "read.\nReport saved to:\n{path}"),
    "import.images_report_title": "ANADOCTORFADY images import report",
}
AR = {
    "import.undo_button": "التراجع عن آخر استيراد…",
    "import.undo_none_title": "لا شيء للتراجع عنه",
    "import.undo_none": ("لم يُسجَّل أي استيراد بعد، فلا شيء "
                         "للتراجع عنه."),
    "import.undo_confirm_title": "التراجع عن آخر استيراد؟",
    "import.undo_confirm": (
        "سيزيل هذا ما أنشأه استيراد {batch}: {patients} مريضاً "
        "(مع كل ما سُجّل تحت أسمائهم)، و{procedures} معالجة، "
        "و{financials} سجلاً مالياً، و{expenses} مصروفاً، "
        "و{templates} قالب أسعار، و{images} صورة.\n"
        "يبقى {kept} مريضاً كانوا موجودين قبل ذلك الاستيراد "
        "مع بياناتهم، وتُزال فقط السجلات التي ألحقها الاستيراد "
        "بهم.\n"
        "بعد التراجع تستطيع استيراد النسخة نفسها مجدداً. خذ "
        "نسخة احتياطية كاملة أولاً إن كنت غير متأكد. هل نكمل؟"),
    "import.undo_done_title": "تم التراجع عن الاستيراد",
    "import.undo_done": (
        "أُزيل {patients} مريضاً مستورداً، و{procedures} "
        "معالجة، و{financials} سجلاً مالياً، و{expenses} "
        "مصروفاً، و{templates} قالب أسعار، و{images} صورة. "
        "وبقي {kept} مريضاً موجودين أصلاً.\n"
        "القائمة محفوظة في:\n{path}"),
    "import.undo_report_title": "قائمة التراجع عن استيراد ANADOCTORFADY",
    "import.images_button": "استيراد الصور من مجلد…",
    "import.images_offer_title": "استيراد الصور أيضاً؟",
    "import.images_offer": (
        "بعض البرامج تحفظ صور الأشعة في مجلد خارج النسخة "
        "الاحتياطية، مجلد مرقّم لكل مريض. هل نستورد تلك "
        "الصور الآن أيضاً؟"),
    "import.images_use_default": "هل نستخدم مجلد الصور هذا؟\n{path}",
    "import.images_pick_title": (
        "اختر مجلد الصور (بداخله مجلدات المرضى المرقّمة)"),
    "import.images_working": "جارٍ استيراد الصور… {done}/{total}",
    "import.images_done_title": "انتهى استيراد الصور",
    "import.images_done": (
        "استُوردت {imported} صورة ({already} موجودة أصلاً). "
        "و{unmatched} مجلداً لم يطابق مريضاً فتُخطي، "
        "و{unreadable} ملفاً تعذرت قراءته.\n"
        "القائمة محفوظة في:\n{path}"),
    "import.images_report_title": "قائمة استيراد الصور ANADOCTORFADY",
}
