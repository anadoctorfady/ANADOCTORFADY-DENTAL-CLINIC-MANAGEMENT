"""Settings section "Import from another program".

Admin only. The user picks the other program's SQL Server backup
(.bak); a worker thread runs the import (sqlcmd restore-to-temp +
read + one-transaction write) so the UI never freezes, with a
status label fed through a queue polled with after. Outcomes:
ok -> summary + report path; unknown program -> offer saving the
structure-only schema export; ImporterError -> bilingual message
(no SQL Server / no instance / restore failed / generic).
"""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from src.config.strings import t
from src.config.theme import current
from src.models.importer_core import ImporterError
from src.models.importer_run import can_import, run_import_from_bak
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame
from src.utils.auth import get_current_role, get_current_user


def attach_import_section(body, tab):
    """Build the section on the Settings tab; visibility is
    toggled by settings_sections (admin role only)."""
    th = current()
    lang = tab.lang
    wrap = RoundedFrame(body, bg=th["panel"], border=th["border"],
                        title=t("import.frame", lang),
                        title_fg=th["text"])
    wrap.pack(fill="x", padx=10, pady=8)
    inner = wrap.inner
    tk.Label(inner, text=t("import.note", lang), bg=th["panel"],
             fg=th["muted"], wraplength=760,
             justify="left").pack(anchor="w", padx=6, pady=4)
    btn = rounded_button(
        inner, text=t("import.button", lang), bg=th["accent"],
        fg="white", relief="flat",
        command=lambda: _start(tab))
    btn.pack(anchor="w", padx=6, pady=4)
    from src.ui.settings_import_images_ui import (
        attach_images_button)
    attach_images_button(inner, tab)
    from src.ui.settings_import_undo_ui import attach_undo_button
    attach_undo_button(inner, tab)
    from src.ui.settings_compact_ui import attach_compact_button
    attach_compact_button(inner, tab)  # file numbers
    status = tk.Label(inner, text="", bg=th["panel"],
                      fg=th["text"])
    status.pack(anchor="w", padx=6, pady=(0, 6))
    tab._import_wrap = wrap
    tab._import_btn = btn
    tab._import_status = status
    tab._import_queue = queue.Queue()
    return wrap


def _start(tab):
    lang = tab.lang
    if not can_import(get_current_role()):
        messagebox.showerror(t("import.err_title", lang),
                             t("import.admin_only", lang))
        return
    path = filedialog.askopenfilename(
        title=t("import.pick_title", lang),
        filetypes=[(t("import.ft_bak", lang), "*.bak"),
                   (t("settings.ft_all", lang), "*.*")])
    if not path:
        return
    if not messagebox.askyesno(t("import.confirm_title", lang),
                               t("import.confirm", lang)):
        return
    tab._import_btn.configure(state="disabled")
    tab._import_status.configure(text=t("import.working", lang))
    entered_by = get_current_user() or ""

    def progress(stage):
        tab._import_queue.put(("stage", stage))

    def work():
        try:
            result = run_import_from_bak(
                path, lang=lang, entered_by=entered_by,
                progress=progress)
            tab._import_queue.put(("done", result))
        except ImporterError as e:
            tab._import_queue.put(("error", e))
        except Exception as e:  # never leave the UI hanging
            tab._import_queue.put(
                ("error", ImporterError("generic", str(e))))

    threading.Thread(target=work, daemon=True).start()
    tab.after(200, lambda: _poll(tab))


def _poll(tab):
    lang = tab.lang
    try:
        kind, payload = tab._import_queue.get_nowait()
    except queue.Empty:
        tab.after(200, lambda: _poll(tab))
        return
    if kind == "stage":
        tab._import_status.configure(
            text=t("import.stage_" + payload, lang))
        tab.after(200, lambda: _poll(tab))
        return
    tab._import_btn.configure(state="normal")
    tab._import_status.configure(text="")
    if kind == "error":
        _show_error(tab, payload)
    elif payload.get("status") == "unknown":
        _offer_schema_export(tab, payload["schema_export"])
    else:
        _show_done(tab, payload)


def _show_error(tab, err):
    lang = tab.lang
    key = {"no_sqlcmd": "import.err_no_sqlcmd",
           "no_instance": "import.err_no_instance",
           "restore_failed": "import.err_restore"}.get(
               err.code, "import.err_generic")
    msg = t(key, lang)
    if "{detail}" in msg:
        msg = msg.format(detail=(err.detail or err.code)[:300])
    elif err.detail:
        # Short first line of the sqlcmd error; the full text is
        # in the diagnostic log named below.
        short = err.detail.strip().splitlines()[0][:200]
        msg += "\n\n" + t("import.err_detail", lang).format(
            detail=short)
    if getattr(err, "log_path", ""):
        msg += "\n\n" + t("import.err_log", lang).format(
            path=err.log_path)
    messagebox.showerror(t("import.err_title", lang), msg)


def _offer_schema_export(tab, text):
    lang = tab.lang
    messagebox.showinfo(t("import.unknown_title", lang),
                        t("import.unknown", lang))
    path = filedialog.asksaveasfilename(
        title=t("import.schema_save_title", lang),
        defaultextension=".txt", initialfile="schema_export.txt",
        filetypes=[("Text", "*.txt")])
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        messagebox.showinfo(
            t("import.unknown_title", lang),
            t("import.schema_saved", lang).format(path=path))


def _show_done(tab, result):
    lang = tab.lang
    s = result["stats"]
    balance = t("import.balance_ok" if s["balance_ok"]
                else "import.balance_bad", lang)
    messagebox.showinfo(
        t("import.done_title", lang),
        t("import.done", lang).format(
            patients=s["patients"],
            skipped=len(s["skipped_duplicates"]),
            already=s.get("already_patients", 0),
            sessions=s["sessions"], payments=s["payments"],
            expenses=s["expenses"] + s["lab_expenses"],
            images=s["images"], balance=balance,
            path=result["report_path"]))
    if hasattr(tab.app, "_rebuild"):
        tab.app._rebuild()
    from src.ui.settings_import_images_ui import offer_images
    offer_images(tab, batch=s.get("batch"))
