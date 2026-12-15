"""Mirror refresh: History <-> Payments review (round 88).

Owner: Payments review is a mirror of History — editing or
deleting on either side must update the counterpart at once.
Both views derive from the same financials rows (History via
history_money.session_rows, the review via
payments.patient_payments), so the data was never unlinked;
the defect was refresh: the round-87 Edit/Delete payment (and
the admin Edit-date) reloaded ONLY the review tree, leaving
the History tree's Total / Paid / Remaining, the money-strip
totals and the Finance tab stale until the patient was
reopened. History-side session edit/delete already did a full
tab.load + app.refresh_clinical.

Every money mutation now ends in refresh_money_views, which
reloads BOTH trees plus every derived money surface, without
tab.load's draft-wiping side effects (entry money/note reset),
so an unsaved entry draft survives a payment edit. <200 lines."""


def refresh_money_views(tab, fid):
    """Reload History + Payments review + totals for `fid`.

    Each surface is guarded on its own: a missing widget (legacy
    host, partial build) never blocks the other surfaces."""
    from src.ui.clinical_history import refresh_history
    from src.ui.clinical_payments_review import fill_review
    try:
        fill_review(tab, fid)  # review rows + summary + buttons
    except Exception:
        pass
    try:
        refresh_history(tab, fid)  # session Total/Paid/Remaining
    except Exception:
        pass
    try:  # vivid rotation on the review, as clinical_lists.load
        from src.ui.vivid_rows import vivid_tree
        if getattr(tab, "tree_fin", None) is not None:
            vivid_tree(tab.tree_fin)
    except Exception:
        pass
    try:  # money-strip totals + per-currency breakdown
        from src.ui.clinical_currency import (
            refresh_currency_breakdown, refresh_patient_totals)
        refresh_patient_totals(tab, fid)
        refresh_currency_breakdown(tab, fid)
    except Exception:
        pass
    try:  # selections are gone after a reload: buttons off
        from src.ui.clinical_session_edit import sync_edit_buttons
        sync_edit_buttons(tab)
    except Exception:
        pass
    try:  # Finance tab mirrors the same money
        fin = getattr(getattr(tab, "app", None), "fin", None)
        if fin is not None:
            fin.load()
            fin.calc()
    except Exception:
        pass
