"""sensor capture dialog + sensor Settings section.
EN + AR dicts with a local reader (same pattern as strings_r49_stats:
this module first, then EN, then t). Aggregated into strings.py
like the r49 modules, so t("sensor.*") works everywhere. The `t`
import is lazy inside r66_t -- a top-level import would circularly
break the aggregation when this module is imported first."""
EN = {
    "sensor.capture": "Capture from sensor",
    "sensor.title": "Sensor capture",
    "sensor.tooth": "Tooth",
    "sensor.method": "Capture method",
    "sensor.method_twain": "TWAIN-direct (sensor) — primary",
    "sensor.method_folder": "Export folder — fallback",
    "sensor.acquire": "Acquire",
    "sensor.start_watch": "Start watching",
    "sensor.waiting_twain": "Acquiring from the sensor…",
    "sensor.waiting_folder": "Waiting for an exported file in {folder}…",
    "sensor.preview": "Preview",
    "sensor.save": "Save to patient file",
    "sensor.cancel": "Cancel",
    "sensor.smoothing_ask": "Smoothing level (0 = none, 5 = strongest):",
    "sensor.orientation_ask": "Orientation for location {loc}:",
    "sensor.flip": "Flip horizontally",
    "sensor.rotation": "Rotation",
    "sensor.dll_missing": ("TWAIN driver (DTWAIN DLL) is not installed yet. "
                           "Use the Export folder instead, or ask the "
                           "builder to place the DLL."),
    "sensor.no_source": "No TWAIN source found — is the sensor driver installed?",
    "sensor.acquire_failed": "Capture failed: {error}",
    "sensor.no_file": "No file arrived yet.",
    "sensor.bad_file": "The file could not be read: {error}",
    "sensor.rejected": "File rejected: {reason}",
    "sensor.saved": "Saved to the patient file.",
    "sensor.tooth_desc": "Tooth {tooth} — sensor capture",
    "sensor.no_patient": "Select a patient first.",
    "sensor.twain_unavailable": "TWAIN capture only runs on Windows.",
    "sensor.dcm_unsupported": ("This DICOM uses a compression the app cannot "
                               "show (JPEG 2000, JPEG lossless or colour). "
                               "Use “Open externally”."),
    "sensor.dcm_corrupt": "This DICOM file is damaged and cannot be shown.",
    "sensor.dcm_open_ext": "Open externally",
    "sensor.settings_title": "Sensor (X-ray capture)",
    "sensor.folder": "Sensor export folder",
    "sensor.format": "Capture format",
    "sensor.smoothing": "Smoothing level (0–5)",
    "sensor.orientation": "Orientation per mouth location",
    "sensor.location": "Location",
    "sensor.primary_note": ("TWAIN-direct is the primary capture route. The "
                            "folder above is only the fallback for files "
                            "exported from Ai-Dental (Export → PNG / JPG / DCM)."),
    "sensor.dll_note": "DTWAIN DLL status: {status}",
    "sensor.dll_present": "installed",
    "sensor.dll_absent": "not yet placed — TWAIN reports dll_missing until the builder places it",
    "sensor.browse": "Browse…",
    "sensor.save_settings": "Save sensor settings",
    "sensor.save_orientation": "Save orientation",
    "sensor.saved_title": "Saved",
    "sensor.saved_msg": "Sensor settings saved.",
    "sensor.orient_saved": "Orientation saved for location {loc}.",
}

AR = {
    "sensor.capture": "التقاط من الحساس",
    "sensor.title": "التقاط من الحساس",
    "sensor.tooth": "السن",
    "sensor.method": "طريقة الالتقاط",
    "sensor.method_twain": "توين مباشر (الحساس) — الأساسي",
    "sensor.method_folder": "مجلد التصدير — البديل",
    "sensor.acquire": "التقاط",
    "sensor.start_watch": "بدء المراقبة",
    "sensor.waiting_twain": "جارٍ الالتقاط من الحساس…",
    "sensor.waiting_folder": "بانتظار ملف مُصدَّر في {folder}…",
    "sensor.preview": "معاينة",
    "sensor.save": "حفظ في ملف المريض",
    "sensor.cancel": "إلغاء",
    "sensor.smoothing_ask": "مستوى التنعيم (0 = بدون، 5 = الأقوى):",
    "sensor.orientation_ask": "اتجاه الموضع {loc}:",
    "sensor.flip": "قلب أفقي",
    "sensor.rotation": "الدوران",
    "sensor.dll_missing": ("مكتبة توين غير مثبّتة بعد. استخدم مجلد "
                           "التصدير بدلاً من ذلك، أو اطلب من الباني وضع الملف."),
    "sensor.no_source": "لم يُعثر على مصدر توين — هل برنامج تشغيل الحساس مثبّت؟",
    "sensor.acquire_failed": "فشل الالتقاط: {error}",
    "sensor.no_file": "لم يصل أي ملف بعد.",
    "sensor.bad_file": "تعذّرت قراءة الملف: {error}",
    "sensor.rejected": "رُفض الملف: {reason}",
    "sensor.saved": "تم الحفظ في ملف المريض.",
    "sensor.tooth_desc": "السن {tooth} — التقاط من الحساس",
    "sensor.no_patient": "اختر مريضاً أولاً.",
    "sensor.twain_unavailable": "التقاط توين يعمل على ويندوز فقط.",
    "sensor.dcm_unsupported": ("هذا الملف ديكوم يستخدم ضغطاً لا يستطيع التطبيق "
                               "عرضه (JPEG 2000 أو JPEG غير الفاقد أو ملوّن). "
                               "استخدم «فتح خارجياً»."),
    "sensor.dcm_corrupt": "هذا الملف ديكوم تالف ولا يمكن عرضه.",
    "sensor.dcm_open_ext": "فتح خارجياً",
    "sensor.settings_title": "الحساس (التقاط الأشعة)",
    "sensor.folder": "مجلد تصدير الحساس",
    "sensor.format": "صيغة الالتقاط",
    "sensor.smoothing": "مستوى التنعيم (0–5)",
    "sensor.orientation": "الاتجاه حسب موضع الفم",
    "sensor.location": "الموضع",
    "sensor.primary_note": ("توين المباشر هو طريق الالتقاط الأساسي. المجلد "
                            "أعلاه بديل فقط للملفات المُصدَّرة من آي دنتال "
                            "(تصدير ← PNG / JPG / DCM)."),
    "sensor.dll_note": "حالة مكتبة توين: {status}",
    "sensor.dll_present": "مثبّتة",
    "sensor.dll_absent": "غير موضوعة بعد — سيبلغ توين عن غيابها حتى يضعها الباني",
    "sensor.browse": "تصفح…",
    "sensor.save_settings": "حفظ إعدادات الحساس",
    "sensor.save_orientation": "حفظ الاتجاه",
    "sensor.saved_title": "تم الحفظ",
    "sensor.saved_msg": "تم حفظ إعدادات الحساس.",
    "sensor.orient_saved": "تم حفظ الاتجاه للموضع {loc}.",
}


def r66_t(key, lang="en"):
    """Round-66 string: this module first, then t."""
    from src.config.strings import t
    d = AR if lang == "ar" else EN
    return d.get(key) or EN.get(key) or t(key, lang)
