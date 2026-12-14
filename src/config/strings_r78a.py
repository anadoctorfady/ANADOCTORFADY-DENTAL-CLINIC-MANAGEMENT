"""(worker A) strings: balances list (debtors AND
prepaid/credit), patient-delete balance block, Show all patients.

ONLY EN and AR dicts + a tiny tr lookup, copied from the
round-73 module: tr reads this module first and falls back to
t. The wiring in src.config.strings merges these dicts into
t as well. Every key needs EN + AR; EN has no Arabic, AR has
no Latin words (placeholders/currency codes are data).
"""
EN = {
    'patients.balances_only': 'Balances: debtors & prepaid',
    'patients.balances_only_on': '✓ Balances: debtors & prepaid',
    'patients.credit_mark': 'prepaid/credit',
    'patients.show_all': 'Show all patients',
    'patients.show_all_on': '✓ Show all patients',
    'patients.show_all_count': 'Patients shown: {count}',
    'patient.delete_blocked_debt': (
        'Cannot delete {name}: the patient still owes {amount}. '
        'Collect the amount, or delete/correct the unpaid '
        'treatments, so the balance becomes exactly zero, '
        'then delete the patient.'),
    'patient.delete_blocked_credit': (
        'Cannot delete {name}: the patient has prepaid credit '
        'of {amount} with the clinic. Refund it, use it for '
        'treatment, or delete/correct the advance payment, so '
        'the balance becomes exactly zero, then delete the '
        'patient.'),
}
AR = {
    'patients.balances_only': 'الأرصدة: مديونون ودفع مسبق',
    'patients.balances_only_on': '✓ الأرصدة: مديونون ودفع مسبق',
    'patients.credit_mark': 'دفع مسبق/رصيد له',
    'patients.show_all': 'إظهار كل المرضى',
    'patients.show_all_on': '✓ إظهار كل المرضى',
    'patients.show_all_count': 'عدد المرضى المعروضين: {count}',
    'patient.delete_blocked_debt': (
        'لا يمكن حذف {name}: ما يزال على المريض مبلغ {amount}. '
        'حصّل المبلغ، أو احذف/صحّح العلاجات غير المدفوعة، '
        'حتى يصبح الرصيد صفراً تماماً، ثم احذف المريض.'),
    'patient.delete_blocked_credit': (
        'لا يمكن حذف {name}: للمريض رصيد مدفوع مسبقاً قدره '
        '{amount} لدى العيادة. أعد المبلغ إليه، أو استعمله '
        'للعلاج، أو احذف/صحّح الدفعة المسبقة، حتى يصبح '
        'الرصيد صفراً تماماً، ثم احذف المريض.'),
}


def tr(key, lang="en"):
    """Translated string for `key`: this module first, then t."""
    d = AR if lang == "ar" else EN
    if key in d:
        return d[key]
    from src.config.strings import t
    return t(key, lang)
