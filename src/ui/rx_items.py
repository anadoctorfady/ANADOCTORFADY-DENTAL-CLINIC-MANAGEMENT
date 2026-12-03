"""Prescription line edit / delete (Round 63, item A).

The owner reported a prescription line, once added, could neither be
edited nor deleted: the items tree in PrescriptionsTab had no affordance
at all -- add_item() only appended. This module owns the line bar under
the tree plus the edit/delete/recheck behaviour, so prescriptions.py
stays under its 200-line cap.

Edit: the selected line loads back into the entry form and the Add
button becomes "Update Drug"; pressing it replaces the line in place
(add_item's _edit_idx branch) and alerts are re-checked for the new
drug. Delete: confirm, remove the line from items + tree, then
re-check alerts over the remaining lines, so a severe warning about a
deleted drug does not linger in the alert box.
"""
import tkinter as tk
from tkinter import messagebox

from src.config.strings import t
from src.config.theme import current
from src.config.strings_r30_drug import r30_t
from src.models.interactions import check_interactions, SEVERITY_COLORS
from src.models.drug_diseases import check_drug_diseases
from src.utils.drug_classes import is_unclassified_user_drug
from src.utils.medications import display, medication_for
from src.ui.rounded import rounded_button


def build_item_bar(tab):
    """Edit / Delete buttons under the items tree (Round 63 A)."""
    th = current()
    bar = tk.Frame(tab, bg=th["bg"])
    bar.pack(fill="x", padx=8, pady=(0, 4))
    tab.edit_item_btn = rounded_button(
        bar, text=t("rx.edit_item", tab.lang), bg="#5E5CE6", fg="white",
        relief="flat", command=lambda: edit_selected(tab))
    tab.edit_item_btn.pack(side="left", padx=3)
    tab.delete_item_btn = rounded_button(
        bar, text=t("rx.delete_item", tab.lang), bg="#DC2626", fg="white",
        relief="flat", command=lambda: delete_selected(tab))
    tab.delete_item_btn.pack(side="left", padx=3)


def _item_record(item):
    """The exact drug record for a line (brand-aware + dose-aware): a
    "(Brand)" in the head picks that brand's record, and the line's
    dose picks the exact strength among same-generic+brand records
    (without it, edit would load the first strength -- e.g. a 2.5 mg
    Bisoprolol line would show the 5 mg variant in the form)."""
    head = item["generic"]
    if item.get("brand"):
        head += f" ({item['brand']})"
    if item.get("dose"):
        head += f" — {item['dose']}"
    return medication_for(head)


def edit_selected(tab):
    """Load the selected line back into the entry form for editing."""
    sel = tab.tree.selection()
    if not sel:
        messagebox.showwarning(t("rx.select_title", tab.lang),
                               t("rx.select_item", tab.lang))
        return
    idx = tab.tree.index(sel[0])
    item = tab.items[idx]
    med = _item_record(item)
    tab.drug_var.set(display(med, tab.lang) if med else item["generic"])
    tab.e_dose.delete(0, tk.END)
    tab.e_dose.insert(0, item["dose"])
    tab.freq_var.set(item["frequency"])
    tab.e_dur.delete(0, tk.END)
    tab.e_dur.insert(0, item["duration_days"])
    tab.e_inst.delete(0, tk.END)
    tab.e_inst.insert(0, item["instructions"])
    tab._edit_idx = idx
    tab.add_item_btn.config(text=t("rx.update_drug", tab.lang))
    tab.e_dose.focus_set()


def delete_selected(tab):
    """Confirm, then remove the selected line from items + tree."""
    sel = tab.tree.selection()
    if not sel:
        messagebox.showwarning(t("rx.select_title", tab.lang),
                               t("rx.select_item", tab.lang))
        return
    if not messagebox.askyesno(t("rx.delete_title", tab.lang),
                               t("rx.delete_confirm", tab.lang)):
        return
    idx = tab.tree.index(sel[0])
    tab.tree.delete(sel[0])
    del tab.items[idx]
    reset_edit_state(tab, deleted_idx=idx)
    recheck_all(tab)


def reset_edit_state(tab, deleted_idx=None):
    """Clear the pending edit (save path) or shift it after a delete."""
    idx = getattr(tab, "_edit_idx", None)
    if idx is None:
        return
    if deleted_idx is None or idx == deleted_idx:
        tab._edit_idx = None
        tab.add_item_btn.config(text=t("rx.add_drug", tab.lang))
    elif idx > deleted_idx:
        tab._edit_idx = idx - 1


def show_alerts(tab, alerts, unclassified=False):
    """Render an alerts list into the tab's alert box + ack checkbox
    (the display half of PrescriptionsTab._check, shared by the
    single-drug check and the recheck-all path)."""
    tab.alerts = alerts
    tab.has_severe = any(a["severity"] == "severe" for a in alerts)
    if not alerts:
        tab.alert_box.config(
            text=r30_t("rx.unclassified_info", tab.lang) if unclassified
            else t("rx.no_interaction", tab.lang),
            fg="#D97706" if unclassified else "#059669", bg=current()["bg"])
        tab.ack.pack_forget()
        return
    lang = tab.app.lang
    lines = [f"[{a['severity'].upper()}] "
             f"{a['message_ar'] if lang == 'ar' else a['message_en']}"
             for a in alerts]
    tab.alert_box.config(text="\n".join(lines),
                         fg=SEVERITY_COLORS[alerts[0]["severity"]][0])
    if tab.has_severe:
        tab.ack.pack(fill="x", padx=10)
    else:
        tab.ack.pack_forget()


def recheck_all(tab):
    """Recompute alerts over every remaining line (union), for use
    after a delete: a severe warning about a deleted drug must not
    linger. The engine itself skips self-matches, so the full list
    can be passed as `prescribed` for each drug."""
    meds, allergies = tab._meds_allergies()
    diseases = tab._patient().get("diseases", "")
    generics = [i["generic"] for i in tab.items]
    alerts, seen = [], set()
    for g in generics:
        for a in check_interactions(g, meds, allergies, generics):
            key = (a["severity"], a["message_en"])
            if key not in seen:
                seen.add(key)
                alerts.append(a)
        for a in check_drug_diseases(g, diseases):
            key = (a["severity"], a["message_en"])
            if key not in seen:
                seen.add(key)
                alerts.append(a)
    _ord = {"severe": 0, "moderate": 1, "mild": 2}
    alerts.sort(key=lambda a: _ord.get(a["severity"], 9))
    show_alerts(tab, alerts, unclassified=any(
        is_unclassified_user_drug(g) for g in generics))
