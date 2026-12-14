"""full backup + data-folder location (EN + AR).

Language purity: EN has no Arabic; AR has no English except the
product name. Drive letters are avoided in Arabic (round-68 lesson:
the purity gate rejects Latin in Arabic text)."""
EN = {
    "settings.backup": "Full backup (data + images)",
    "settings.restore": "Restore backup",
    "settings.backup_created": ("Created:\n{path}\n"
                                "Images included: {images}"),
    "data.frame": "Data folder location",
    "data.current": "Current data folder:\n{path}",
    "data.note": ("Keep patient data on another drive so formatting "
                  "the Windows drive cannot erase it. Moving copies "
                  "everything, checks the copy, then the app closes "
                  "so you reopen it from the new place. The old copy "
                  "is kept untouched."),
    "data.move_btn": "Move data folder…",
    "data.pick_title": "Choose the new data folder (empty folder or drive)",
    "data.confirm_title": "Move the data folder?",
    "data.confirm": ("Copy all patient data and images to:\n{path}\n\n"
                     "The old copy stays where it is. After the move "
                     "the app closes; reopen it to continue from the "
                     "new folder."),
    "data.done_title": "Data folder moved",
    "data.done": ("Your data now lives in:\n{path}\n"
                  "Patients checked: {patients}. Images checked: "
                  "{images}.\nThe old copy was kept in:\n{old}\n\n"
                  "The app will now close. Reopen it to continue."),
    "data.err_title": "Data folder not moved",
    "data.err_same": "That is already the current data folder.",
    "data.err_inside": ("Choose a folder outside the current data "
                        "folder."),
    "data.err_not_empty": ("That folder already contains files. "
                           "Choose an empty folder so nothing is "
                           "mixed or overwritten."),
    "data.err_unwritable": ("That folder cannot be written to. "
                            "Choose another folder or drive."),
    "data.err_generic": ("The move stopped and your data still "
                         "lives in the old folder. Details: {detail}"),
    "data.missing_title": "Data folder not found",
    "data.missing": ("Your patient data was moved to:\n{path}\n\n"
                     "That folder is not available now (drive "
                     "removed, letter changed, or folder deleted). "
                     "Nothing was created and nothing was changed.\n"
                     "Reconnect the drive, then choose Retry. Or "
                     "choose the folder where the data is now."),
    "data.retry": "Retry",
    "data.choose": "Choose folder…",
    "data.exit": "Exit",
    "data.choose_existing": "Choose the folder holding your data",
    "data.empty_confirm_title": "Start with an empty database?",
    "data.empty_confirm": ("That folder has no patient database. "
                           "Starting there means a NEW EMPTY clinic "
                           "database; your moved data stays wherever "
                           "it is and will not be shown. Continue "
                           "only if that is really what you want."),
    "data.invalid_folder": ("That folder's database is not a valid "
                            "ANADOCTORFADY database. Choose the "
                            "folder holding your real data."),
    "data.bad_pointer": ("The record of where your patient data "
                         "was moved cannot be read. Nothing was "
                         "created and nothing was changed. Choose "
                         "the folder where the data is now."),
    "data.readonly": ("Your patient data folder cannot be written "
                      "to:\n{path}\n\nIt may be read-only or on a "
                      "locked drive. Nothing was changed. Make it "
                      "writable, then choose Retry, or choose the "
                      "folder where the data is now."),
    "data.err_custom_missing": ("A custom folder set in Settings "
                                "is missing, so the move stopped "
                                "and nothing was changed. Restore "
                                "that folder or clear its setting "
                                "first. Details: {detail}"),
    "data.err_not_folder": ("That choice is a file, not a folder. "
                            "Choose a folder or drive."),
}
AR = {
    "settings.backup": "نسخة احتياطية كاملة (البيانات والصور)",
    "settings.restore": "استعادة نسخة احتياطية",
    "settings.backup_created": ("تم الإنشاء:\n{path}\n"
                                "الصور المشمولة: {images}"),
    "data.frame": "مكان مجلد البيانات",
    "data.current": "مجلد البيانات الحالي:\n{path}",
    "data.note": ("احفظ بيانات المرضى على قرص آخر حتى لا يمحوها "
                  "تهيئة قرص ويندوز. النقل ينسخ كل شيء ويتحقق من "
                  "النسخة، ثم يغلق التطبيق لتفتحه من المكان الجديد. "
                  "والنسخة القديمة تبقى كما هي دون مساس."),
    "data.move_btn": "نقل مجلد البيانات…",
    "data.pick_title": "اختر مجلد البيانات الجديد (مجلد فارغ أو قرص)",
    "data.confirm_title": "نقل مجلد البيانات؟",
    "data.confirm": ("نسخ كل بيانات المرضى والصور إلى:\n{path}\n\n"
                     "النسخة القديمة تبقى مكانها. وبعد النقل يغلق "
                     "التطبيق؛ افتحه مجدداً للمتابعة من المجلد "
                     "الجديد."),
    "data.done_title": "تم نقل مجلد البيانات",
    "data.done": ("بياناتك الآن في:\n{path}\n"
                  "المرضى الذين تم التحقق منهم: {patients}. "
                  "الصور التي تم التحقق منها: {images}.\n"
                  "النسخة القديمة محفوظة في:\n{old}\n\n"
                  "سيغلق التطبيق الآن. افتحه مجدداً للمتابعة."),
    "data.err_title": "لم يُنقل مجلد البيانات",
    "data.err_same": "هذا هو مجلد البيانات الحالي أصلاً.",
    "data.err_inside": "اختر مجلداً خارج مجلد البيانات الحالي.",
    "data.err_not_empty": ("ذلك المجلد يحتوي ملفات أصلاً. اختر "
                           "مجلداً فارغاً حتى لا يختلط شيء أو يُكتب "
                           "فوقه."),
    "data.err_unwritable": ("لا يمكن الكتابة في ذلك المجلد. اختر "
                            "مجلداً أو قرصاً آخر."),
    "data.err_generic": ("توقف النقل وبياناتك ما زالت في المجلد "
                         "القديم. التفاصيل: {detail}"),
    "data.missing_title": "مجلد البيانات غير موجود",
    "data.missing": ("بيانات مرضاك نُقلت إلى:\n{path}\n\n"
                     "ذلك المجلد غير متاح الآن (أُزيل القرص أو تغير "
                     "حرفه أو حُذف المجلد). لم يُنشأ شيء ولم يتغير "
                     "شيء.\nأعد وصل القرص ثم اختر إعادة المحاولة، "
                     "أو اختر المجلد الذي توجد فيه البيانات الآن."),
    "data.retry": "إعادة المحاولة",
    "data.choose": "اختيار مجلد…",
    "data.exit": "خروج",
    "data.choose_existing": "اختر المجلد الذي يحتوي بياناتك",
    "data.empty_confirm_title": "البدء بقاعدة بيانات فارغة؟",
    "data.empty_confirm": ("ذلك المجلد لا يحتوي قاعدة بيانات "
                           "مرضى. البدء هناك يعني قاعدة عيادة "
                           "جديدة فارغة؛ وبياناتك المنقولة تبقى حيث "
                           "هي ولن تظهر. تابع فقط إن كان هذا ما "
                           "تريده فعلاً."),
    "data.invalid_folder": ("قاعدة بيانات ذلك المجلد ليست قاعدة "
                            "صحيحة لهذا التطبيق. اختر المجلد الذي "
                            "يحتوي بياناتك الحقيقية."),
    "data.bad_pointer": ("تعذرت قراءة سجل مكان نقل بيانات "
                         "مرضاك. لم يُنشأ شيء ولم يتغير شيء. اختر "
                         "المجلد الذي توجد فيه البيانات الآن."),
    "data.readonly": ("لا يمكن الكتابة في مجلد بيانات مرضاك:\n"
                      "{path}\n\nقد يكون للقراءة فقط أو على قرص "
                      "مقفل. لم يتغير شيء. اجعله قابلاً للكتابة "
                      "ثم اختر إعادة المحاولة، أو اختر المجلد "
                      "الذي توجد فيه البيانات الآن."),
    "data.err_custom_missing": ("مجلد مخصص مضبوط في الإعدادات "
                                "غير موجود، فتوقف النقل ولم يتغير "
                                "شيء. أعد ذلك المجلد أو امسح "
                                "إعداده أولاً. التفاصيل: {detail}"),
    "data.err_not_folder": ("ذلك الاختيار ملف وليس مجلداً. اختر "
                            "مجلداً أو قرصاً."),
}
