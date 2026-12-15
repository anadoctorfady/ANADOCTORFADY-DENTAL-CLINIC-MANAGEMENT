"""Round-83 strings: duplicate-image skip + tooth money lines."""
EN = {
    "clinical.xray_skip_duplicate":
        "already added for this patient (duplicate skipped)",
    "scans.skip_duplicate":
        "already added for this patient (duplicate skipped)",
}
AR = {
    "clinical.xray_skip_duplicate":
        "موجودة مسبقاً لهذا المريض (تم تخطي المكررة)",
    "scans.skip_duplicate":
        "موجودة مسبقاً لهذا المريض (تم تخطي المكررة)",
}


def r83_t(key, lang="en"):
    table = AR if lang == "ar" else EN
    return table.get(key) or EN.get(key) or key
