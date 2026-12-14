"""Settings "Undo last import" button (admin only,
inside the Import-from-another-program section). Preview counts
feed an exact bilingual confirm; the undo itself is one
transaction in importer_undo. Split from settings_import_ui.py
for the 200-line rule."""
from tkinter import messagebox

from src.config.strings import t
from src.config.theme import current
from src.models.importer_run import can_import
from src.ui.rounded import rounded_button
from src.utils.auth import get_current_role


def attach_undo_button(inner, tab):
    th = current()
    btn = rounded_button(
        inner, text=t("import.undo_button", tab.lang),
        bg=th["panel"], fg=th["text"], relief="flat",
        command=lambda: _undo(tab))
    btn.pack(anchor="w", padx=6, pady=4)
    tab._import_undo_btn = btn
    return btn


def _counts(p):
    return {"batch": p["batch"][:16].replace("T", " "),
            "patients": p["patients"],
            "kept": p["kept_patients"],
            "procedures": p["procedures"],
            "financials": p["financials"],
            "expenses": p["expenses"] + p["lab_expenses"],
            "templates": p["templates"],
            "images": p["images"]}


def _undo(tab):
    lang = tab.lang
    if not can_import(get_current_role()):
        messagebox.showerror(t("import.err_title", lang),
                             t("import.admin_only", lang))
        return
    from src.models.importer_undo import (undo_last_import,
                                          undo_preview)
    preview = undo_preview()
    if preview is None:
        messagebox.showinfo(t("import.undo_none_title", lang),
                            t("import.undo_none", lang))
        return
    if not messagebox.askyesno(
            t("import.undo_confirm_title", lang),
            t("import.undo_confirm", lang).format(
                **_counts(preview))):
        return
    result = undo_last_import(lang=lang)
    if result.get("status") != "ok":
        messagebox.showinfo(t("import.undo_none_title", lang),
                            t("import.undo_none", lang))
        return
    s = result["stats"]
    messagebox.showinfo(
        t("import.undo_done_title", lang),
        t("import.undo_done", lang).format(
            path=result["report_path"], **_counts(s)))
    if hasattr(tab.app, "_rebuild"):
        tab.app._rebuild()
