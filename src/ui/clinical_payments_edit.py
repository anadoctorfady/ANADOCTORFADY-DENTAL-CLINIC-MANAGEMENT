"""Edit / Delete payment buttons for Payments review (round 87).

Buttons sit with the existing Edit-date button under the review
tree; double-clicking a row edits it. Enablement mirrors the
model guard (payment_edit.can_edit_payment: finance.edit_amounts
+ 24h rule); the model re-checks on save, so a stale enabled
button can never write. Delete always asks first (bilingual),
naming amount/date and, for a session row, that the whole
session is removed with it (no debt/credit leftover, r88). After a change the review reloads, so the
running balances and the summary line recalculate."""
from tkinter import messagebox, simpledialog

from src.config.strings import t
from src.config.strings_r87 import r87_t
from src.config.theme import current
from src.models.payment_edit import (can_edit_payment,
                                     delete_payment,
                                     edit_payment_amount)
from src.ui.rounded import rounded_button


def _lang(tab):
    return getattr(tab.app, "lang", "en")


def _fid(tab):
    return getattr(tab, "patient_id", None) or \
        (tab.app.current_patient or {}).get("file_number")


def _role_user(tab):
    return (getattr(tab, "current_role", None),
            getattr(tab, "current_user", None))


def sync_payment_buttons(tab):
    """Enable Edit/Delete only when the selected payment may be
    edited by the current user (perm + 24h rule)."""
    from src.ui.clinical_payments_review import selected_payment
    row = selected_payment(tab)
    role, user = _role_user(tab)
    ok = can_edit_payment(row, role, user)
    for btn in (getattr(tab, "btn_fin_edit", None),
                getattr(tab, "btn_fin_delete", None)):
        if btn is not None:
            try:
                btn.config(state="normal" if ok else "disabled")
            except Exception:
                pass


def ensure_payment_buttons(tab):
    """Create tab.btn_fin_edit / btn_fin_delete once, in a row
    under the review tree beside Edit date, bind selection +
    double-click, and keep states in step."""
    if getattr(tab, "btn_fin_edit", None) is not None:
        sync_payment_buttons(tab)
        return
    import tkinter as tk
    tr = tab.tree_fin
    page = tr.master.master.master
    th = current()
    bar = tk.Frame(page, bg=th["card"])
    bar.pack(fill="x", padx=6, pady=(0, 2))
    lang = _lang(tab)
    tab.btn_fin_edit = rounded_button(
        bar, text=r87_t("pay.edit_payment", lang), bg=th["card"],
        fg=th["text"], state="disabled",
        command=lambda: edit_selected_payment(tab))
    tab.btn_fin_edit.pack(side="left", expand=True, fill="x",
                          padx=(0, 3))
    tab.btn_fin_delete = rounded_button(
        bar, text=r87_t("pay.delete_payment", lang),
        bg=th["card"], fg=th["text"], state="disabled",
        command=lambda: delete_selected_payment(tab))
    tab.btn_fin_delete.pack(side="left", expand=True, fill="x",
                            padx=(3, 0))
    tr.bind("<<TreeviewSelect>>",
            lambda _e: sync_payment_buttons(tab), add="+")
    tr.bind("<Double-1>",
            lambda _e: edit_selected_payment(tab), add="+")
    sync_payment_buttons(tab)


def _selected_or_warn(tab):
    from src.ui.clinical_payments_review import selected_payment
    row, fid = selected_payment(tab), _fid(tab)
    if row is None or not fid:
        messagebox.showwarning(
            r87_t("pay.edit_payment", _lang(tab)),
            r87_t("pay.select_first", _lang(tab)))
        return None, None
    return row, fid


def _reload(tab, fid):
    # Round 88 mirror: History + totals reload with the review,
    # never the review alone (stale History Paid/Remaining).
    from src.ui.clinical_money_refresh import refresh_money_views
    refresh_money_views(tab, fid)


def edit_selected_payment(tab):
    """Ask the new amount (row's own currency) and apply it via
    the guarded model. True when an amount was saved."""
    lang = _lang(tab)
    row, fid = _selected_or_warn(tab)
    if row is None:
        return False
    role, user = _role_user(tab)
    if not can_edit_payment(row, role, user):
        messagebox.showwarning(
            r87_t("pay.edit_payment", lang),
            r87_t("pay.err_no_permission", lang))
        return False
    currency = (row.get("currency") or "").strip() or "SYP"
    new = simpledialog.askfloat(
        r87_t("pay.edit_payment", lang),
        r87_t("pay.edit_amount_prompt", lang).format(
            currency=currency),
        initialvalue=float(row.get("paid_amount") or 0),
        parent=tab)
    if new is None:
        return False
    try:
        edit_payment_amount(fid, row["id"], new, role, user, lang)
    except (ValueError, PermissionError, LookupError) as exc:
        messagebox.showerror(t("clinical.error", lang), str(exc))
        return False
    _reload(tab, fid)
    return True


def delete_selected_payment(tab):
    """Bilingual confirm, then delete via the guarded model.
    True when a payment was deleted."""
    lang = _lang(tab)
    row, fid = _selected_or_warn(tab)
    if row is None:
        return False
    role, user = _role_user(tab)
    if not can_edit_payment(row, role, user):
        messagebox.showwarning(
            r87_t("pay.delete_payment", lang),
            r87_t("pay.err_no_permission", lang))
        return False
    key = ("pay.delete_confirm" if row.get("row_kind") == "payment"
           else "pay.delete_confirm_session")
    msg = r87_t(key, lang).format(
        total=f"{float(row.get('total_cost') or 0):g}",
        amount=f"{float(row.get('paid_amount') or 0):g}",
        currency=(row.get("currency") or "").strip() or "SYP",
        date=row.get("visit_date") or "")
    if not messagebox.askyesno(
            r87_t("pay.delete_payment", lang), msg, parent=tab):
        return False
    try:
        delete_payment(fid, row["id"], role, user, lang)
    except (ValueError, PermissionError, LookupError) as exc:
        messagebox.showerror(t("clinical.error", lang), str(exc))
        return False
    _reload(tab, fid)
    return True
