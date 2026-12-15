"""Round-88 strings: FHIR / ICD / LOINC / integration.
EN has no Arabic; AR has no Latin words (code-system names
ICD/FHIR/LOINC are proper names kept in both, as data)."""

EN = {
    "int.frame": "Integration (FHIR / ICD / LOINC)",
    "int.note": ("Off by default: nothing is sent anywhere until "
                 "you enable it, set a webhook URL, and press "
                 "Send yourself. File export/import works offline."),
    "int.enable": "Enable webhook sending",
    "int.webhook_url": "Webhook URL (external system, e.g. Curasyr)",
    "int.api_key": "API key (optional, sent as Bearer)",
    "int.save": "Save integration settings",
    "int.saved": "Integration settings saved.",
    "int.export_fhir": "Export patient (FHIR R4 JSON)",
    "int.import_fhir": "Import patient (FHIR R4 JSON)",
    "int.send_webhook": "Send patient to webhook",
    "int.codes": "Diagnosis codes (ICD-10 / ICD-11)",
    "int.lab": "Add lab result (LOINC)",
    "int.need_patient": "Select a patient first.",
    "int.exported": "FHIR Bundle exported to {path}",
    "int.imported": ("Imported as new patient file {fid} "
                     "(encounters {enc}, conditions {cond}, "
                     "procedures {proc}, observations {obs})."),
    "int.sent": "Sent. The external system answered HTTP {status}.",
    "int.search": "Search code or name",
    "int.diagnosis": "Diagnosis",
    "int.apply": "Apply codes",
    "int.applied": "Codes saved on the diagnosis.",
    "int.lab_value": "Value",
    "int.lab_unit": "Unit",
    "int.lab_date": "Date (YYYY-MM-DD)",
    "int.lab_add": "Add lab result",
    "int.lab_added": "Lab result saved.",
    "int.close": "Close",
    "int.no_diagnoses": "This patient has no diagnoses yet.",
}

AR = {
    "int.frame": "التكامل (FHIR / ICD)",
    "int.note": ("مغلق افتراضياً: لا يُرسل أي شيء إلى أي مكان حتى "
                 "تفعّله وتضع رابط الإرسال وتضغط زر الإرسال بنفسك. "
                 "تصدير الملفات واستيرادها يعمل دون اتصال."),
    "int.enable": "تفعيل الإرسال إلى النظام الخارجي",
    "int.webhook_url": "رابط النظام الخارجي",
    "int.api_key": "مفتاح الربط (اختياري، يُرسل مع الطلب)",
    "int.save": "حفظ إعدادات التكامل",
    "int.saved": "حُفظت إعدادات التكامل.",
    "int.export_fhir": "تصدير المريض (FHIR JSON)",
    "int.import_fhir": "استيراد مريض (FHIR JSON)",
    "int.send_webhook": "إرسال المريض إلى النظام الخارجي",
    "int.codes": "رموز التشخيص (ICD)",
    "int.lab": "إضافة نتيجة مخبر",
    "int.need_patient": "اختر مريضاً أولاً.",
    "int.exported": "صُدّرت حزمة FHIR إلى {path}",
    "int.imported": ("استُورد كمريض جديد برقم ملف {fid} "
                     "(زيارات {enc}، تشخيصات {cond}، "
                     "إجراءات {proc}، نتائج مخبر {obs})."),
    "int.sent": "أُرسل. ردّ النظام الخارجي بـ HTTP {status}.",
    "int.search": "ابحث بالرمز أو الاسم",
    "int.diagnosis": "التشخيص",
    "int.apply": "تطبيق الرموز",
    "int.applied": "حُفظت الرموز على التشخيص.",
    "int.lab_value": "القيمة",
    "int.lab_unit": "الوحدة",
    "int.lab_date": "التاريخ (YYYY-MM-DD)",
    "int.lab_add": "إضافة نتيجة المخبر",
    "int.lab_added": "حُفظت نتيجة المخبر.",
    "int.close": "إغلاق",
    "int.no_diagnoses": "ليس لدى هذا المريض تشخيصات بعد.",
}


def r88_t(key, lang="en"):
    table = AR if lang == "ar" else EN
    return table.get(key) or EN.get(key) or key
