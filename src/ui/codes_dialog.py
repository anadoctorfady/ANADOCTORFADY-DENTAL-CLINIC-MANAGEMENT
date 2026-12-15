"""Diagnosis-code + lab-result dialogs (round 88).

Diagnosis dialog: the patient's diagnoses, searchable ICD-10
and ICD-11 subset lists, Apply stores the chosen/typed codes
on the selected diagnosis row. Lab dialog: searchable LOINC
subset + value/unit/date, saved as a lab_results row. Both
bilingual; code displays are the English subset names.
<200 lines."""
import tkinter as tk
from datetime import date
from tkinter import messagebox

from src.config.strings_r88 import r88_t
from src.config.theme import current
from src.models.clinical_codes import (add_lab_result,
                                       patient_diagnoses,
                                       search_codes,
                                       set_diagnosis_codes)
from src.ui.rounded import rounded_button
from src.ui.rounded_lists import RoundedListbox
from src.ui.rounded_widgets import RoundedEntry


def _code_picker(parent, system, lang, th):
    """Search entry + listbox for one code system. Returns
    (frame, entry, listbox, rows_holder)."""
    frame = tk.Frame(parent, bg=th["panel"])
    tk.Label(frame, text=system.upper().replace("ICD", "ICD-"),
             bg=th["panel"], fg=th["accent"],
             font=("Segoe UI", 9, "bold")).pack(anchor="w")
    entry = RoundedEntry(frame, width=34)
    entry.pack(fill="x")
    box = RoundedListbox(frame, height=8, width=46,
                     bg=th["card"], fg=th["text"])
    box.pack(fill="both", expand=True)
    holder = {"rows": []}

    def refill(_e=None):
        holder["rows"] = search_codes(system, entry.get())
        box.delete(0, tk.END)
        for code, display, _unit in holder["rows"]:
            box.insert(tk.END, "%s  %s" % (code, display))
    entry.bind("<KeyRelease>", refill)
    refill()
    return frame, entry, box, holder


def _picked(box, holder):
    sel = box.curselection()
    return holder["rows"][sel[0]][0] if sel else ""


def open_diagnosis_codes(tab, fid):
    """Modal-ish dialog to code one of the patient's diagnoses."""
    lang = getattr(tab, "lang", "en") or "en"
    th = current()
    diagnoses = patient_diagnoses(fid)
    if not diagnoses:
        messagebox.showinfo(r88_t("int.codes", lang),
                            r88_t("int.no_diagnoses", lang),
                            parent=tab)
        return None
    win = tk.Toplevel(tab)
    win.title(r88_t("int.codes", lang))
    win.configure(bg=th["panel"])
    tk.Label(win, text=r88_t("int.diagnosis", lang), bg=th["panel"],
             fg=th["text"], font=("Segoe UI", 9, "bold")).pack(
                 anchor="w", padx=8, pady=(8, 2))
    dbox = RoundedListbox(win, height=6, width=92, bg=th["card"],
                      fg=th["text"])
    dbox.pack(fill="x", padx=8)
    for d in diagnoses:
        dbox.insert(tk.END, "%s  tooth %s  %s  [%s / %s]" % (
            d.get("visit_date") or "", d.get("tooth_number") or "-",
            d.get("diagnosis") or "", d.get("icd10_code") or "-",
            d.get("icd11_code") or "-"))
    dbox.selection_set(0)
    row = tk.Frame(win, bg=th["panel"])
    row.pack(fill="both", expand=True, padx=8, pady=6)
    f10, _e10, box10, hold10 = _code_picker(row, "icd10", lang, th)
    f10.pack(side="left", fill="both", expand=True, padx=(0, 4))
    f11, _e11, box11, hold11 = _code_picker(row, "icd11", lang, th)
    f11.pack(side="left", fill="both", expand=True, padx=(4, 0))
    typed = tk.Frame(win, bg=th["panel"])
    typed.pack(fill="x", padx=8)
    e_icd10 = RoundedEntry(typed, width=16); e_icd10.pack(side="left")
    e_icd11 = RoundedEntry(typed, width=16)
    e_icd11.pack(side="left", padx=6)
    tk.Label(typed, text="ICD-10 / ICD-11", bg=th["panel"],
             fg=th["muted"]).pack(side="left")

    def apply_codes():
        sel = dbox.curselection()
        if not sel:
            return
        icd10 = e_icd10.get().strip() or _picked(box10, hold10)
        icd11 = e_icd11.get().strip() or _picked(box11, hold11)
        try:
            set_diagnosis_codes(diagnoses[sel[0]]["id"], icd10, icd11)
        except (ValueError, LookupError) as exc:
            messagebox.showerror(r88_t("int.codes", lang), str(exc),
                                 parent=win)
            return
        messagebox.showinfo(r88_t("int.codes", lang),
                            r88_t("int.applied", lang), parent=win)
        win.destroy()
    bar = tk.Frame(win, bg=th["panel"])
    bar.pack(fill="x", padx=8, pady=8)
    rounded_button(bar, text=r88_t("int.apply", lang),
                   bg=th["accent"], fg="#FFFFFF", relief="flat",
                   command=apply_codes).pack(side="left")
    rounded_button(bar, text=r88_t("int.close", lang),
                   bg=th["card"], fg=th["text"], relief="flat",
                   command=win.destroy).pack(side="left", padx=6)
    win._diag_box = dbox  # test hooks
    win._box10, win._hold10 = box10, hold10
    win._box11, win._hold11 = box11, hold11
    win._apply = apply_codes
    return win


def open_lab_result(tab, fid):
    """Dialog to add one LOINC-coded lab result."""
    lang = getattr(tab, "lang", "en") or "en"
    th = current()
    win = tk.Toplevel(tab)
    win.title(r88_t("int.lab", lang))
    win.configure(bg=th["panel"])
    frame, _entry, box, holder = _code_picker(win, "loinc", lang, th)
    frame.pack(fill="both", expand=True, padx=8, pady=8)
    fields = {}
    for key, initial in (("int.lab_value", ""),
                         ("int.lab_unit", ""),
                         ("int.lab_date", date.today().isoformat())):
        row = tk.Frame(win, bg=th["panel"])
        row.pack(fill="x", padx=8, pady=2)
        tk.Label(row, text=r88_t(key, lang), width=22, anchor="w",
                 bg=th["panel"], fg=th["text"]).pack(side="left")
        e = RoundedEntry(row, width=24)
        e.insert(0, initial)
        e.pack(side="left")
        fields[key] = e

    def on_pick(_e=None):
        sel = box.curselection()
        if sel and holder["rows"][sel[0]][2]:
            fields["int.lab_unit"].delete(0, tk.END)
            fields["int.lab_unit"].insert(
                0, holder["rows"][sel[0]][2])
    box.bind("<<ListboxSelect>>", on_pick)

    def add():
        code = _picked(box, holder)
        try:
            add_lab_result(
                fid, code, fields["int.lab_value"].get(),
                unit=fields["int.lab_unit"].get(),
                date=fields["int.lab_date"].get().strip() or None,
                author=getattr(tab, "current_user", "") or "")
        except ValueError as exc:
            messagebox.showerror(r88_t("int.lab", lang), str(exc),
                                 parent=win)
            return
        messagebox.showinfo(r88_t("int.lab", lang),
                            r88_t("int.lab_added", lang), parent=win)
        win.destroy()
    bar = tk.Frame(win, bg=th["panel"])
    bar.pack(fill="x", padx=8, pady=8)
    rounded_button(bar, text=r88_t("int.lab_add", lang),
                   bg=th["accent"], fg="#FFFFFF", relief="flat",
                   command=add).pack(side="left")
    rounded_button(bar, text=r88_t("int.close", lang),
                   bg=th["card"], fg=th["text"], relief="flat",
                   command=win.destroy).pack(side="left", padx=6)
    win._box, win._holder, win._fields = box, holder, fields
    win._add = add
    return win
