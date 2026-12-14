"""Settings: X-ray/image folder on another disk.

Pick a folder -> confirm -> existing images move there
(copy-verify-switch in models.image_move) with a progress
dialog and a bilingual result. Default moves them back beside
the database. A chosen folder that is missing (disk
unplugged) is shown as missing, warned about once after
login, and can only be cleared back to default with an
explicit confirmation that its images stay on that disk --
never silently recreated or forgotten."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from src.config import image_location as il
from src.config import settings as _SET
from src.config.strings import t
from src.config.theme import current
from src.models.database import set_setting
from src.models.image_move import ImageMoveRefused, move_images


def _lang(tab):
    return getattr(tab, "lang", "en") or "en"


def current_label(lang):
    """'Current: <root>' plus the missing warning when the
    chosen folder is unavailable."""
    st = il.status()
    root = st["root"] if st["root"] is not None else _SET.DATA_DIR
    text = t("settings.storage_current", lang).format(path=root)
    if st["state"] not in ("default", "ok", "legacy_missing"):
        text += "\n" + t("settings.images_missing", lang).format(
            path=st["root"])
    return text


def refresh_label(tab):
    if hasattr(tab, "_storage_images_lbl"):
        tab._storage_images_lbl.config(text=current_label(_lang(tab)))
    if hasattr(tab, "images_dir_var"):
        root = il.images_root()
        tab.images_dir_var.set(str(root) if root else "")
    if hasattr(tab, "scans_dir_var"):  # legacy var stays truthful
        tab.scans_dir_var.set(
            str(il.legacy_scans_root() or ""))


def _run_move(tab, target):
    """Progress dialog + move + bilingual result. Returns the
    info dict or None (refused/failed, old location active)."""
    lang = _lang(tab)
    win = tk.Toplevel(tab)
    win.title(t("settings.images_progress_title", lang))
    win.configure(bg=current()["panel"])
    win.transient(tab.winfo_toplevel())
    lbl = tk.Label(win, bg=current()["panel"],
                   fg=current()["text"], padx=16, pady=12,
                   text=t("settings.images_progress", lang).format(
                       done=0, total=0))
    lbl.pack()
    win.update_idletasks()

    def progress(done, total):
        lbl.config(text=t("settings.images_progress", lang).format(
            done=done, total=total))
        win.update_idletasks()

    try:
        info = move_images(target, progress=progress)
    except ImageMoveRefused as e:
        win.destroy()
        key = "settings.images_err_" + e.code
        msg = t(key, lang)
        if "{detail}" in msg:
            msg = msg.format(detail=e.detail)
        messagebox.showerror(t("settings.images_err_title", lang),
                             msg, parent=tab)
        refresh_label(tab)
        return None
    win.destroy()
    msg = t("settings.images_done", lang).format(
        n=info["files"], path=info["path"])
    if info["kept_old"]:
        msg += "\n\n" + t("settings.images_kept_old", lang).format(
            n=info["kept_old"])
    messagebox.showinfo(t("settings.images_done_title", lang),
                        msg, parent=tab)
    refresh_label(tab)
    return info


def pick_images_dir(tab):
    """Folder picker -> confirm -> safe move of existing images."""
    lang = _lang(tab)
    st = il.status()
    start = st["root"] if st["state"] == "ok" else _SET.DATA_DIR
    dest = filedialog.askdirectory(
        parent=tab, title=t("settings.images_pick_title", lang),
        initialdir=str(start))
    if not dest:
        return None
    if not messagebox.askyesno(
            t("settings.images_confirm_title", lang),
            t("settings.images_confirm", lang).format(path=dest),
            parent=tab):
        return None
    return _run_move(tab, Path(dest))


def reset_images_dir(tab):
    """Back to default: move images back, or -- only when the
    chosen folder is missing and cannot be moved from -- clear
    the choice after an explicit confirmation."""
    lang = _lang(tab)
    st = il.status()
    if st["state"] == "default":
        refresh_label(tab)
        return None
    if st["state"] not in ("ok", "legacy_missing"):
        if not messagebox.askyesno(
                t("settings.images_missing_title", lang),
                t("settings.images_clear_missing_confirm", lang),
                parent=tab):
            return None
        set_setting("images_dir", "")
        set_setting("scans_dir", "")
        messagebox.showinfo(
            t("settings.images_done_title", lang),
            t("settings.images_cleared", lang), parent=tab)
        refresh_label(tab)
        return {"cleared": True}
    if not messagebox.askyesno(
            t("settings.images_confirm_title", lang),
            t("settings.images_reset_confirm", lang), parent=tab):
        return None
    return _run_move(tab, _SET.DATA_DIR)


def warn_if_images_missing(parent, lang="en"):
    """One clear bilingual warning after login when the chosen
    image folder is unavailable; the app itself runs normally
    and no replacement folder is created. Returns True when
    warned."""
    try:
        st = il.status()
    except Exception:
        return False
    if st["state"] in ("default", "ok", "legacy_missing"):
        return False
    messagebox.showwarning(
        t("settings.images_missing_title", lang),
        t("settings.images_missing", lang).format(path=st["root"]),
        parent=parent)
    return True
