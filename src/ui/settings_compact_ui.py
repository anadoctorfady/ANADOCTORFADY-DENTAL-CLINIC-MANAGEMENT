"""Settings "Compact file numbers" button (admin
only, inside the Import-from-another-program section). Preview
feeds an exact bilingual confirm; the repair itself (automatic
full backup first) is in models/compact_numbers."""
from tkinter import messagebox

from src.config.strings_r75 import tr
from src.config.theme import current
from src.models.importer_run import can_import
from src.ui.rounded import rounded_button
from src.utils.auth import get_current_role


def attach_compact_button(inner, tab):
    th = current()
    btn = rounded_button(
        inner, text=tr("compact.button", tab.lang),
        bg=th["panel"], fg=th["text"], relief="flat",
        command=lambda: _compact(tab))
    btn.pack(anchor="w", padx=6, pady=4)
    tab._compact_btn = btn
    return btn


def _compact(tab):
    lang = tab.lang
    if not can_import(get_current_role()):
        from src.config.strings import t
        messagebox.showerror(t("import.err_title", lang),
                             t("import.admin_only", lang))
        return
    from src.models.compact_numbers import (compact_file_numbers,
                                            compact_preview)
    preview = compact_preview()
    if preview["contiguous"]:
        messagebox.showinfo(tr("compact.already_title", lang),
                            tr("compact.already", lang))
        return
    if preview["pending_sync"]:
        messagebox.showerror(
            tr("compact.pending_title", lang),
            tr("compact.pending", lang).format(
                pending=preview["pending_sync"]))
        return
    if not messagebox.askyesno(
            tr("compact.confirm_title", lang),
            tr("compact.confirm", lang).format(
                patients=preview["patients"],
                max=preview["max"])):
        return
    try:
        result = compact_file_numbers(lang=lang)
    except Exception as e:
        messagebox.showerror(tr("compact.err_title", lang),
                             tr("compact.err", lang).format(
                                 error=e))
        return
    if result["status"] == "already":
        messagebox.showinfo(tr("compact.already_title", lang),
                            tr("compact.already", lang))
    elif result["status"] == "pending_sync":
        messagebox.showerror(
            tr("compact.pending_title", lang),
            tr("compact.pending", lang).format(
                pending=result["pending"]))
    else:
        messagebox.showinfo(
            tr("compact.done_title", lang),
            tr("compact.done", lang).format(
                patients=result["patients"],
                backup=result["backup"],
                report=result["report"]))
        if hasattr(tab.app, "_rebuild"):
            tab.app._rebuild()
