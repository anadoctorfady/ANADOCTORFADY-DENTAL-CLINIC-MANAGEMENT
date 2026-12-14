"""Settings: data-folder location section.

Shows the current data folder and moves it to another drive/folder
(copy + verify + pointer switch in models.data_move; old copy kept;
app closes after a successful move so no writes split between the
two homes). Admin-gated with the other storage sections."""
import tkinter as tk
from tkinter import filedialog, messagebox

from src.config.settings import DATA_DIR
from src.config.strings import t
from src.config.theme import current
from src.models.data_move import (MoveRefused, move_data_folder,
                                  normalize_target)
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame


def _lang(tab):
    return getattr(tab, "lang", "en") or "en"


def pick_and_move(tab):
    lang = _lang(tab)
    chosen = filedialog.askdirectory(
        parent=tab, title=t("data.pick_title", lang))
    if not chosen:
        return None
    target = normalize_target(chosen)
    if not messagebox.askyesno(
            t("data.confirm_title", lang),
            t("data.confirm", lang).format(path=target), parent=tab):
        return None
    try:
        info = move_data_folder(DATA_DIR, target, lang=lang)
    except MoveRefused as e:
        key = {"same": "data.err_same", "inside": "data.err_inside",
               "not_empty": "data.err_not_empty",
               "not_folder": "data.err_not_folder",
               "custom_missing": "data.err_custom_missing",
               "unwritable": "data.err_unwritable"}.get(e.code)
        msg = t(key, lang) if key else t(
            "data.err_generic", lang)
        if "{detail}" in msg:
            msg = msg.format(detail=e.detail)
        messagebox.showerror(t("data.err_title", lang), msg,
                             parent=tab)
        return None
    messagebox.showinfo(
        t("data.done_title", lang),
        t("data.done", lang).format(
            path=info["path"], old=info["old"],
            patients=info["patients"], images=info["images"]),
        parent=tab)
    if hasattr(tab, "_data_current_lbl"):
        tab._data_current_lbl.config(
            text=t("data.current", lang).format(path=info["path"]))
    # Close cleanly: this process still holds the old paths, and
    # continuing would split new writes from the moved data.
    root = tab.winfo_toplevel()
    root.after(50, root.destroy)
    return info


def attach_data_location_section(body, tab):
    th = current()
    lang = _lang(tab)
    frm = RoundedFrame(body, bg=th["panel"], border=th["border"],
                       title=t("data.frame", lang),
                       title_fg=th["text"])
    frm.pack(fill="x", padx=10, pady=8)
    tab._data_location_wrap = frm
    inner = frm.inner
    tab._data_current_lbl = tk.Label(
        inner, text=t("data.current", lang).format(path=DATA_DIR),
        bg=th["panel"], fg=th["text"], wraplength=760,
        justify="left")
    tab._data_current_lbl.pack(anchor="w", padx=10, pady=(6, 2))
    tk.Label(inner, text=t("data.note", lang), bg=th["panel"],
             fg=th["muted"], wraplength=760,
             justify="left").pack(anchor="w", padx=10, pady=2)
    rounded_button(inner, text=t("data.move_btn", lang),
                   bg=th["accent"], fg="#F6F1E9", relief="flat",
                   command=lambda: pick_and_move(tab)).pack(
                       anchor="w", padx=10, pady=(4, 8))
    return frm
