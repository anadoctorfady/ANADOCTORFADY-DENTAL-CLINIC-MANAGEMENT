"""Round-85 strings: importer detail fidelity marker."""
EN = {
    "import.proposed_plan_marker":
        "Proposed plan — no date in the previous program",
}
AR = {
    "import.proposed_plan_marker":
        "خطة مقترحة — لا تاريخ لها في البرنامج السابق",
}


def r85_t(key, lang="en"):
    table = AR if lang == "ar" else EN
    return table.get(key) or EN.get(key) or key
