"""Debtors-list view helpers.

The shell patient tree gains a fourth column, "remain", for the
debtors view only: narrow, right-aligned, the remaining balance
formatted in the current currency -- the same computation
patient_totals reports, no second balance formula. The normal
patient list hides the column again (width 0) and keeps its
settled column widths. Stub trees in old tests have no "remain"
column at all; every helper degrades to "" / no-op there instead
of raising.
"""
from src.models.currency import default_currency, format_amount
from src.models.finance import patient_totals


def format_remaining(value):
    """Remaining formatted in the current (default) currency."""
    return format_amount(value, default_currency())


def format_signed(value):
    """Remaining with an explicit sign: +amount for
    a debt, -amount for prepaid/credit, so the direction is
    never ambiguous in the balances list."""
    text = format_remaining(abs(float(value or 0.0)))
    return ("-" if float(value or 0.0) < 0 else "+") + text


def credit_name(full_name, lang):
    """Name cell for a prepaid/credit row: the name plus the
    bilingual prepaid/credit mark beside it."""
    from src.config.strings_r78a import tr as _tr78
    return f"{full_name or ''} — {_tr78('patients.credit_mark', lang)}"


def remain_cell(tree, file_number):
    """4th-column value for one tree row: the formatted remaining
    when the debtors "remain" column is visible, else "" -- so a
    row appended to the normal list (column hidden) or to a stub
    tree with no such column never shows a stray value."""
    try:
        if "remain" not in tree["columns"]:
            return ""
        if tree.column("remain", "width") <= 0:
            return ""
    except Exception:
        return ""
    try:
        return format_signed(patient_totals(file_number)["remaining"])
    except Exception:
        return ""


def set_remain_column(tree, remaining_label, show):
    """Show/hide the remaining-amount column of the shell patient
    tree. G: name is the widest column and stretches with the
    window (full name never clipped -- the old 140px name column
    squeezed Arabic first names to one letter); #/mobile/remain
    only as wide as their content. Debtors: 32/name/92/75.
    Normal: 32/name/100, remain hidden."""
    try:
        if show:
            tree.heading("remain", text=remaining_label)
            tree.column("file", width=32, minwidth=32, stretch=False)
            tree.column("name", width=190, minwidth=170, stretch=True)
            tree.column("mobile", width=92, minwidth=88, stretch=False)
            tree.column("remain", width=75, minwidth=68,
                        stretch=False, anchor="e")
        else:
            tree.heading("remain", text="")
            tree.column("file", width=32, minwidth=32, stretch=False)
            tree.column("name", width=230, minwidth=180, stretch=True)
            tree.column("mobile", width=100, minwidth=92, stretch=False)
            tree.column("remain", width=0, minwidth=0, stretch=False)
    except Exception:
        pass  # stub trees in tests have no "remain" column
