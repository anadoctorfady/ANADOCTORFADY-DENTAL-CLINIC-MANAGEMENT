"""Round 63 item A: a prescription line can be EDITED and DELETED.

Regression for the owner's report (2026-12-03): once a drug was added
to a prescription there was no way to change or remove that line --
add_item() only appended and the tree had no affordance at all.
Edit loads the line back into the form and Update replaces it in
place (alerts re-checked for the new drug); Delete confirms, removes
the line, and re-checks alerts over the remaining lines so a severe
warning about a deleted drug does not linger.
GUI tests skip gracefully with no display; run with DISPLAY=:98
against the isolated gate copy (ANADOCTORFADY_DATA_DIR).
"""
import tkinter as tk
from unittest import mock

from src.ui.prescriptions import PrescriptionsTab
import src.ui.prescriptions as rx_mod
import src.ui.rx_items as rx_items
from src.utils.medications import display_for
from tests.test_clinical_save_gate import _stub_app

PATIENT = {"file_number": 0, "current_medications": "Warfarin",
           "allergies": "", "diseases": ""}


def _build():
    try:
        root = tk.Tk()
    except tk.TclError:
        return None, None
    root.withdraw()
    try:
        rx = PrescriptionsTab(root, _stub_app(dict(PATIENT)), narrow=True)
        rx.pack()
        root.update_idletasks()
        return root, rx
    except Exception:
        root.destroy()
        raise


def _add(rx, generic, dose="500 mg", freq="3x daily", days="5", inst=""):
    rx.drug_var.set(display_for(generic, "en"))
    rx.on_drug()
    rx.e_dose.delete(0, tk.END)
    rx.e_dose.insert(0, dose)
    rx.freq_var.set(freq)
    rx.e_dur.delete(0, tk.END)
    rx.e_dur.insert(0, days)
    rx.e_inst.delete(0, tk.END)
    rx.e_inst.insert(0, inst)
    rx.add_item()
    rx.update_idletasks()


def _patches():
    return [mock.patch.object(rx_mod.messagebox, "showwarning"),
            mock.patch.object(rx_mod.messagebox, "showerror"),
            mock.patch.object(rx_items.messagebox, "showwarning"),
            mock.patch.object(rx_items.messagebox, "askyesno",
                              return_value=True)]


def _stop(started, root):
    for p in started: p.stop()
    root.destroy()

def test_edit_dose_in_place():
    root, rx = _build()
    if rx is None:
        print("SKIP rx edit (no display)")
        return
    started = [p.start() for p in _patches()]
    try:
        _add(rx, "Ibuprofen", dose="400 mg")
        _add(rx, "Paracetamol", dose="500 mg")
        assert len(rx.items) == 2
        assert rx.edit_item_btn is not None and rx.delete_item_btn is not None
        rx.tree.selection_set(rx.tree.get_children()[0])
        rx.edit_item_btn.invoke()
        rx.update_idletasks()
        assert rx._edit_idx == 0
        assert "Update" in rx.add_item_btn.cget("text")
        assert rx.e_dose.get() == "400 mg"  # line loaded back into the form
        rx.e_dose.delete(0, tk.END)
        rx.e_dose.insert(0, "600 mg")
        rx.add_item_btn.invoke()
        rx.update_idletasks()
        assert len(rx.items) == 2
        assert rx.items[0]["dose"] == "600 mg"
        assert rx.tree.item(rx.tree.get_children()[0], "values")[1] == "600 mg"
        assert rx._edit_idx is None
        assert "Add Drug" in rx.add_item_btn.cget("text")
    finally:
        _stop(started, root)


def test_edit_loads_exact_strength_variant():
    # R63: a 2.5 mg Bisoprolol line edited must show the 2.5 mg variant
    # in the form -- not the first (5 mg) record for the generic.
    root, rx = _build()
    if rx is None:
        print("SKIP rx edit variant (no display)")
        return
    started = [p.start() for p in _patches()]
    try:
        _add(rx, "Bisoprolol", dose="2.5 mg")
        assert rx.items[0]["dose"] == "2.5 mg"
        rx.tree.selection_set(rx.tree.get_children()[0])
        rx.edit_item_btn.invoke()
        rx.update_idletasks()
        assert rx.drug_var.get() == "Bisoprolol (Concor) — Tablet 2.5 mg", rx.drug_var.get()
        assert rx.e_dose.get() == "2.5 mg"
    finally:
        _stop(started, root)


def test_edit_rechecks_alerts_for_new_drug():
    root, rx = _build()
    if rx is None:
        print("SKIP rx edit alerts (no display)")
        return
    started = [p.start() for p in _patches()]
    try:
        _add(rx, "Paracetamol", dose="500 mg")
        assert rx.has_severe is False
        # The patient develops a penicillin allergy; editing the line
        # to Amoxicillin must re-check and raise the severe alert.
        rx.app.current_patient["allergies"] = "Penicillin"
        rx.tree.selection_set(rx.tree.get_children()[0])
        rx.edit_item_btn.invoke()
        rx.drug_var.set(display_for("Amoxicillin", "en"))
        rx.on_drug()
        rx.add_item_btn.invoke()
        rx.update_idletasks()
        assert rx.items[0]["generic"] == "Amoxicillin"
        assert rx.items[0]["brand"] == "Amoxil"  # brand survives the edit
        assert rx.has_severe is True
        # The engine's allergy message reads "Known penicillin allergy"
        # (lowercase p -- the drug name Amoxicillin carries no capital
        # "Penicillin"; the R30 test's capital-P match came from the
        # drug name itself). Pin the actual message wording.
        assert "Known penicillin allergy" in rx.alert_box.cget("text")
    finally:
        _stop(started, root)


def test_delete_rechecks_alerts():
    root, rx = _build()
    if rx is None:
        print("SKIP rx delete alerts (no display)")
        return
    started = [p.start() for p in _patches()]
    try:
        _add(rx, "Ibuprofen", dose="400 mg")  # severe vs Warfarin
        assert rx.has_severe is True
        _add(rx, "Paracetamol", dose="500 mg")  # safe: box goes green
        assert rx.has_severe is False
        # Delete the SAFE line: the severe warning about the remaining
        # Ibuprofen line must come back (recheck over remaining lines).
        rx.tree.selection_set(rx.tree.get_children()[1])
        rx.delete_item_btn.invoke()
        rx.update_idletasks()
        assert len(rx.items) == 1 and rx.items[0]["generic"] == "Ibuprofen"
        assert rx.has_severe is True
        assert "Warfarin" in rx.alert_box.cget("text")
        # Delete the last line: the box returns to the all-clear.
        rx.tree.selection_set(rx.tree.get_children()[0])
        rx.delete_item_btn.invoke()
        rx.update_idletasks()
        assert rx.items == []
        assert rx.has_severe is False
        assert "No known interaction" in rx.alert_box.cget("text")
    finally:
        _stop(started, root)


def test_delete_cancel_and_no_selection():
    root, rx = _build()
    if rx is None:
        print("SKIP rx delete cancel (no display)")
        return
    started = [p.start() for p in _patches()]
    try:
        _add(rx, "Paracetamol", dose="500 mg")
        # Decline the confirm: nothing is deleted.
        with mock.patch.object(rx_items.messagebox, "askyesno",
                               return_value=False):
            rx.tree.selection_set(rx.tree.get_children()[0])
            rx.delete_item_btn.invoke()
            rx.update_idletasks()
        assert len(rx.items) == 1
        # No selection: both buttons only warn, nothing changes.
        rx.tree.selection_remove(rx.tree.get_children()[0])
        rx.edit_item_btn.invoke()
        rx.delete_item_btn.invoke()
        rx.update_idletasks()
        assert len(rx.items) == 1 and rx._edit_idx is None
    finally:
        _stop(started, root)
