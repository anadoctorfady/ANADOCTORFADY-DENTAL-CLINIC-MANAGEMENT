"""item E: Settings "Import images from folder"
(admin, inside the Import section) + the offer shown after a
successful database import. Prefills C:\\dent_pdfs when it
exists; folder picker otherwise. Worker thread + queue poll,
progress in the section status label."""
import os
import queue
import threading
from tkinter import filedialog, messagebox

from src.config.strings import t
from src.config.theme import current
from src.models.importer_images import DEFAULT_FOLDER
from src.models.importer_run import can_import
from src.ui.rounded import rounded_button
from src.utils.auth import get_current_role, get_current_user


def attach_images_button(inner, tab):
    th = current()
    btn = rounded_button(
        inner, text=t("import.images_button", tab.lang),
        bg=th["panel"], fg=th["text"], relief="flat",
        command=lambda: start_images(tab))
    btn.pack(anchor="w", padx=6, pady=4)
    tab._import_images_btn = btn
    return btn


def offer_images(tab, batch=None):
    """After a successful DB import: offer the images folder,
    tied to that import batch so one undo removes both."""
    lang = tab.lang
    if messagebox.askyesno(t("import.images_offer_title", lang),
                           t("import.images_offer", lang)):
        start_images(tab, batch=batch)


def _pick_folder(tab):
    lang = tab.lang
    if os.path.isdir(DEFAULT_FOLDER) and messagebox.askyesno(
            t("import.images_offer_title", lang),
            t("import.images_use_default", lang).format(
                path=DEFAULT_FOLDER)):
        return DEFAULT_FOLDER
    return filedialog.askdirectory(
        title=t("import.images_pick_title", lang),
        initialdir=DEFAULT_FOLDER
        if os.path.isdir(DEFAULT_FOLDER) else None) or ""


def start_images(tab, batch=None):
    lang = tab.lang
    if not can_import(get_current_role()):
        messagebox.showerror(t("import.err_title", lang),
                             t("import.admin_only", lang))
        return
    folder = _pick_folder(tab)
    if not folder:
        return
    entered_by = get_current_user() or ""
    q = queue.Queue()
    tab._images_queue = q

    def progress(done, total):
        if done == total or done % 25 == 0:
            q.put(("progress", done, total))

    def work():
        from src.models.importer_images import run_images_import
        try:
            result = run_images_import(
                folder, lang=lang, entered_by=entered_by,
                batch=batch, progress=progress)
            q.put(("done", result))
        except Exception as e:  # never leave the UI hanging
            q.put(("error", str(e)))

    threading.Thread(target=work, daemon=True).start()
    tab.after(200, lambda: _poll(tab))


def _poll(tab):
    lang = tab.lang
    try:
        item = tab._images_queue.get_nowait()
    except queue.Empty:
        tab.after(200, lambda: _poll(tab))
        return
    if item[0] == "progress":
        tab._import_status.configure(text=t(
            "import.images_working", lang).format(
                done=item[1], total=item[2]))
        tab.after(100, lambda: _poll(tab))
        return
    tab._import_status.configure(text="")
    if item[0] == "error":
        messagebox.showerror(
            t("import.err_title", lang),
            t("import.err_generic", lang).format(detail=item[1]))
        return
    s = item[1]["stats"]
    messagebox.showinfo(
        t("import.images_done_title", lang),
        t("import.images_done", lang).format(
            imported=s["imported"], already=s["already"],
            unmatched=s["unmatched_folders"],
            unreadable=s["unreadable"],
            path=item[1]["report_path"]))
    if hasattr(tab.app, "_rebuild"):
        tab.app._rebuild()
