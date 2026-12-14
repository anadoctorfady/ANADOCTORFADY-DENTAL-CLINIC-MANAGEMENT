"""Saved-prescription edit / delete (item B).

user: "There is no option to edit or delete the prescription after
saving it." added edit/delete of drug LINES inside the
builder; the history list itself only had Print. This module owns
the Edit / Delete buttons beside Print in the history frame.

Edit loads the saved prescription back into the builder (items +
notes), re-checks all alerts over the loaded lines, and switches
the Save button to "Update Prescription"; saving then updates the
SAME record via models.prescriptions.update_prescription (no
duplicate). Delete confirms, then removes the record and its items.

Permissions: admin + doctor only, nurse cannot -- the same rule as
scan deletion. Checked at click time against the current role.
"""
import tkinter as tk
from tkinter import messagebox

from src.config.strings import t
from src.models.prescriptions import (delete_prescription,
    get_prescription, get_prescription_items)
from src.ui import rx_items as _rxitems
from src.ui.rounded import rounded_button
from src.ui.rx_print import refresh_panels_after_save
from src.ui.zebra import zebra_tree
from src.utils.auth import get_current_role


def can_edit_saved():
    """Admin + doctor only (nurse cannot), like scan deletion."""
    return get_current_role() in ("admin", "doctor")


def build_history_buttons(tab, hist):
    """Edit / Delete buttons on their OWN row under the print row
    four buttons in one row overflow the narrow shell
    column and clip (gate test_r22_shell_rx)."""
    from src.config.theme import current as _cur
    prow = tk.Frame(hist, bg=_cur()["panel"])
    prow.pack(fill="x", pady=(0, 4)); tab.history_btn_row = prow
    tab.edit_saved_btn = rounded_button(
        prow, text=t("rx.edit_saved", tab.lang), bg="#5E5CE6",
        fg="white", relief="flat",
        command=lambda: edit_saved(tab))
    tab.edit_saved_btn.pack(side="left", padx=6, pady=4)
    tab.delete_saved_btn = rounded_button(
        prow, text=t("rx.delete_saved", tab.lang), bg="#DC2626",
        fg="white", relief="flat",
        command=lambda: delete_saved(tab))
    tab.delete_saved_btn.pack(side="left", padx=6, pady=4)


def _selected_id(tab):
    sel = tab.tree_hist.selection()
    if not sel:
        messagebox.showwarning(t("rx.select_title", tab.lang),
                               t("rx.select_rx", tab.lang))
        return None
    return int(tab.tree_hist.item(sel[0], "values")[0])


def _allowed_or_warn(tab):
    if can_edit_saved():
        return True
    messagebox.showwarning(t("rx.select_title", tab.lang),
                           t("rx.not_allowed", tab.lang))
    return False


def clear_builder(tab):
    """Empty the builder and leave edit mode (save/delete path)."""
    tab.items = []; tab.alerts = []; tab.has_severe = False
    tab._editing_rx_id = None
    _rxitems.reset_edit_state(tab)
    for i in tab.tree.get_children():
        tab.tree.delete(i)
    tab.e_notes.delete(0, tk.END)
    tab.ack_var.set(False); tab.ack.pack_forget()
    tab.alert_box.config(text="")
    tab.save_btn.config(text=t("rx.save", tab.lang))


def edit_saved(tab):
    """Load the selected saved prescription into the builder."""
    if not _allowed_or_warn(tab):
        return
    pid = _selected_id(tab)
    if pid is None:
        return
    rx = get_prescription(pid)
    if rx is None:
        tab.load(tab._patient()["file_number"])
        return
    clear_builder(tab)
    tab.items = [{"generic": i["generic"], "brand": i["brand"] or "",
                  "dose": i["dose"] or "",
                  "frequency": i["frequency"] or "",
                  "duration_days": i["duration_days"] or "",
                  "instructions": i["instructions"] or ""}
                 for i in get_prescription_items(pid)]
    for it in tab.items:
        tab.tree.insert("", "end", values=(
            it["generic"], it["dose"], it["frequency"],
            it["duration_days"], it["instructions"]))
    zebra_tree(tab.tree)
    tab.e_notes.insert(0, rx["notes"] or "")
    tab._editing_rx_id = pid
    tab.save_btn.config(text=t("rx.save_update", tab.lang))
    # Alerts re-checked over the loaded lines, same as the builder:
    # a severe warning gates the update save via the ack checkbox.
    _rxitems.recheck_all(tab)


def delete_saved(tab):
    """Confirm, then delete the selected saved prescription."""
    if not _allowed_or_warn(tab):
        return
    pid = _selected_id(tab)
    if pid is None:
        return
    if not messagebox.askyesno(t("rx.delete_saved_title", tab.lang),
                               t("rx.delete_saved_confirm", tab.lang)):
        return
    delete_prescription(pid)
    if getattr(tab, "_editing_rx_id", None) == pid:
        clear_builder(tab)
    tab.load(tab._patient()["file_number"])
    refresh_panels_after_save(tab)
    messagebox.showinfo(t("rx.saved_title", tab.lang),
                        t("rx.deleted_msg", tab.lang))
