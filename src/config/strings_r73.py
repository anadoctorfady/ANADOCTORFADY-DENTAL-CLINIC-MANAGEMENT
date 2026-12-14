"""patient strings (debtors sort + remaining column).

The sort toggle beside the "Debtors only" button, and the
remaining-amount column heading of the debtors list. ONLY EN
and AR dicts + a tiny tr lookup, copied from the round-19
modules: tr reads this module first and falls back to t.
The coordinator wiring in src.config.strings merges these
dicts into t as well. Every key needs EN + AR.
"""
EN = {
    'patients.debtors_sort_debt': 'Most indebted first',
    'patients.debtors_sort_debt_on': '✓ Most indebted first',
    'patients.debtors_remaining': 'Remaining',
}
AR = {
    'patients.debtors_sort_debt': 'الأكثر مديونية أولاً',
    'patients.debtors_sort_debt_on': '✓ الأكثر مديونية أولاً',
    'patients.debtors_remaining': 'المتبقي',
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    d = AR if lang == "ar" else EN
    if key in d:
        return d[key]
    from src.config.strings import t
    return t(key, lang)
