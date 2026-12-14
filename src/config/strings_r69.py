"""import from another program (SQL Server.bak).
EN + AR, aggregated into strings.py like strings_r66. Language
purity: EN values contain no Arabic, AR values no English except
the product/program names the user himself uses (SQL Server)."""
EN = {
    "import.frame": "Import from another program",
    "import.note": ("Bring your patients, treatments, payments, "
                    "expenses and price lists from another dental "
                    "program. Choose its SQL Server backup file "
                    "(.bak). Nothing in the other program is "
                    "changed, and you get a report to check."),
    "import.button": "Import from a backup file…",
    "import.admin_only": "Import is for the admin only.",
    "import.pick_title": "Choose the other program's backup file",
    "import.ft_bak": "SQL Server backup",
    "import.confirm_title": "Start import?",
    "import.confirm": ("The backup will be opened in a temporary "
                       "copy (your other program's live database "
                       "is never touched), read, and imported. "
                       "Patients already here with the same name "
                       "and mobile are skipped, and importing "
                       "the same backup again is safe: rows "
                       "imported before are skipped, only new "
                       "rows are added. Continue?"),
    "import.working": "Importing… please wait.",
    "import.stage_finding": "Looking for SQL Server…",
    "import.stage_restoring": "Opening a temporary copy of the backup…",
    "import.stage_reading": "Reading the other program's data…",
    "import.stage_importing": "Importing into ANADOCTORFADY…",
    "import.done_title": "Import finished",
    "import.done": ("Imported {patients} patients ({skipped} "
                    "skipped as duplicates, {already} already "
                    "imported before), {sessions} proposed "
                    "treatments, {payments} payments, {expenses} "
                    "expenses and {images} images.\n"
                    "Balances check: {balance}\n"
                    "Full report saved to:\n{path}"),
    "import.balance_ok": "every patient's balance matches exactly",
    "import.balance_bad": "MISMATCH — see the report",
    "import.unknown_title": "Program not recognised",
    "import.unknown": ("This backup is not from a program we can "
                       "import yet, so nothing was imported and "
                       "nothing was guessed. Save the small "
                       "structure file and send it to us — it "
                       "holds table names and counts only, no "
                       "patient data — and its import can be "
                       "added."),
    "import.schema_save_title": "Save the structure file",
    "import.schema_saved": "Structure file saved to:\n{path}",
    "import.err_title": "Import could not finish",
    "import.err_no_sqlcmd": ("SQL Server was not found on this "
                             "computer. Install Microsoft SQL "
                             "Server Express (free) first, then "
                             "try again. Nothing was imported."),
    "import.err_no_instance": ("SQL Server is installed but no "
                               "running instance answered. Start "
                               "the SQL Server service, then try "
                               "again. Nothing was imported."),
    "import.err_restore": ("The backup file could not be opened. "
                           "It may be damaged or from a newer "
                           "SQL Server. Nothing was imported."),
    "import.err_generic": ("Import stopped and nothing was "
                           "changed. Details: {detail}"),
    "import.err_detail": "Details: {detail}",
    "import.err_log": ("A diagnostic log was saved to:\n{path}\n"
                       "Please send that file to us."),
    "import.proposed_note": "Proposed treatment imported from the previous program",
    "import.completed_note": "Completed treatment imported from the previous program",
    "import.tooth_word": "tooth",
    "import.image_desc": "Imported image",
    "import.expense_materials": "Materials (imported)",
    "import.report_title": "ANADOCTORFADY import report",
}
AR = {
    "import.frame": "استيراد من برنامج آخر",
    "import.note": ("انقل مرضاك ومعالجاتك ومدفوعاتك ومصروفاتك "
                    "وقوائم أسعارك من برنامج أسنان آخر. اختر ملف "
                    "النسخة الاحتياطية الخاص به. لا يتغير شيء في "
                    "البرنامج الآخر، وتصلك قائمة للتحقق."),
    "import.button": "استيراد من ملف نسخة احتياطية…",
    "import.admin_only": "الاستيراد للمدير فقط.",
    "import.pick_title": "اختر ملف النسخة الاحتياطية للبرنامج الآخر",
    "import.ft_bak": "نسخة احتياطية",
    "import.confirm_title": "بدء الاستيراد؟",
    "import.confirm": ("ستُفتح النسخة في نسخة مؤقتة (قاعدة البرنامج "
                       "الآخر الحية لا تُمس أبداً) وتُقرأ وتُستورد. "
                       "المرضى الموجودون عندنا بنفس الاسم والهاتف "
                       "يُتخطون، واستيراد النسخة نفسها مرة "
                       "أخرى آمن: السجلات المستوردة سابقاً "
                       "تُتخطى وتُضاف الجديدة فقط. هل نكمل؟"),
    "import.working": "جارٍ الاستيراد… انتظر من فضلك.",
    "import.stage_finding": "البحث عن خادم قواعد البيانات…",
    "import.stage_restoring": "فتح نسخة مؤقتة من النسخة الاحتياطية…",
    "import.stage_reading": "قراءة بيانات البرنامج الآخر…",
    "import.stage_importing": "الاستيراد إلى التطبيق…",
    "import.done_title": "انتهى الاستيراد",
    "import.done": ("استُورد {patients} مريضاً (تُخطي {skipped} "
                    "للتكرار، و{already} مستوردون سابقاً)، "
                    "و{sessions} معالجة مقترحة، "
                    "و{payments} دفعة، و{expenses} مصروفاً، "
                    "و{images} صورة.\n"
                    "فحص الأرصدة: {balance}\n"
                    "القائمة الكاملة محفوظة في:\n{path}"),
    "import.balance_ok": "رصيد كل مريض مطابق تماماً",
    "import.balance_bad": "عدم تطابق — راجع القائمة",
    "import.unknown_title": "برنامج غير معروف",
    "import.unknown": ("هذه النسخة ليست من برنامج نستطيع "
                       "الاستيراد منه بعد، فلم يُستورد شيء ولم "
                       "نخمّن شيئاً. احفظ ملف البنية الصغير "
                       "وأرسله إلينا — فيه أسماء الجداول والأعداد "
                       "فقط، دون أي بيانات مرضى — ويمكن إضافة "
                       "استيراده."),
    "import.schema_save_title": "حفظ ملف البنية",
    "import.schema_saved": "حُفظ ملف البنية في:\n{path}",
    "import.err_title": "تعذر إتمام الاستيراد",
    "import.err_no_sqlcmd": ("لم يُعثر على خادم قواعد البيانات في "
                             "هذا الحاسوب. ثبّت النسخة المجانية "
                             "منه أولاً ثم حاول مجدداً. لم "
                             "يُستورد شيء."),
    "import.err_no_instance": ("الخادم مثبّت لكن لا توجد نسخة "
                               "عاملة تجيب. شغّل خدمته ثم حاول "
                               "مجدداً. لم يُستورد شيء."),
    "import.err_restore": ("تعذر فتح ملف النسخة الاحتياطية. قد "
                           "يكون تالفاً أو من إصدار أحدث. لم "
                           "يُستورد شيء."),
    "import.err_generic": ("توقف الاستيراد ولم يتغير شيء. "
                           "التفاصيل: {detail}"),
    "import.err_detail": "التفاصيل: {detail}",
    "import.err_log": ("حُفظ سجل تشخيص في:\n{path}\n"
                       "يرجى إرسال هذا الملف إلينا."),
    "import.proposed_note": "معالجة مقترحة مستوردة من البرنامج السابق",
    "import.completed_note": "معالجة منجزة مستوردة من البرنامج السابق",
    "import.tooth_word": "السن",
    "import.image_desc": "صورة مستوردة",
    "import.expense_materials": "مواد (مستوردة)",
    "import.report_title": "قائمة استيراد ANADOCTORFADY",
}
