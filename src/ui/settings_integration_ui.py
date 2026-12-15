"""Settings > Integration section (round 88): FHIR R4 file
export/import for the current patient, diagnosis/lab coding
dialogs, and the OFF-by-default webhook hook (manual send
only). Admin-gated with the other settings-admin sections
(settings_sections.toggle_admin_sections). <200 lines."""
import tkinter as tk
from tkinter import filedialog, messagebox

from src.config.strings_r88 import r88_t
from src.config.theme import current
from src.models.fhir import (bundle_to_json, export_patient_bundle,
                             import_bundle)
from src.models.integration import (integration_config,
                                    save_integration_config,
                                    send_webhook)
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame
from src.ui.rounded_widgets import RoundedEntry


def _fid(tab):
    patient = getattr(tab.app, "current_patient", None) or {}
    return patient.get("file_number")


def attach_integration_section(body, tab):
    """Build tab._integration_wrap at the end of Settings body."""
    th = current()
    lang = tab.lang
    wrap = RoundedFrame(body, bg=th["panel"], border=th["border"],
                        title=r88_t("int.frame", lang),
                        title_fg=th["text"])
    wrap.pack(fill="x", padx=10, pady=8)
    tab._integration_wrap = wrap
    sec = wrap.inner
    tk.Label(sec, text=r88_t("int.note", lang), bg=th["panel"],
             fg=th["muted"], wraplength=760,
             justify="left").pack(anchor="w", padx=4, pady=2)
    cfg = integration_config()
    tab.int_enabled_var = tk.BooleanVar(tab, value=cfg["enabled"])
    tk.Checkbutton(sec, text=r88_t("int.enable", lang),
                   variable=tab.int_enabled_var, bg=th["panel"],
                   fg=th["text"], activebackground=th["panel"],
                   selectcolor=th["card"]).pack(anchor="w", padx=4)
    tk.Label(sec, text=r88_t("int.webhook_url", lang),
             bg=th["panel"], fg=th["text"]).pack(anchor="w", padx=4)
    tab.int_url_var = tk.StringVar(tab, value=cfg["webhook_url"])
    RoundedEntry(sec, textvariable=tab.int_url_var,
                 width=60).pack(anchor="w", padx=4, pady=2)
    tk.Label(sec, text=r88_t("int.api_key", lang), bg=th["panel"],
             fg=th["text"]).pack(anchor="w", padx=4)
    tab.int_key_var = tk.StringVar(tab, value=cfg["api_key"])
    RoundedEntry(sec, textvariable=tab.int_key_var, width=40,
                 show="•").pack(anchor="w", padx=4, pady=2)

    def save_cfg():
        try:
            save_integration_config(tab.int_enabled_var.get(),
                                    tab.int_url_var.get(),
                                    tab.int_key_var.get())
        except ValueError as exc:
            messagebox.showerror(r88_t("int.frame", lang), str(exc),
                                 parent=tab)
            return
        messagebox.showinfo(r88_t("int.frame", lang),
                            r88_t("int.saved", lang), parent=tab)
    rounded_button(sec, text=r88_t("int.save", lang),
                   bg=th["accent"], fg="#FFFFFF", relief="flat",
                   command=save_cfg).pack(anchor="w", padx=4, pady=4)
    actions = (("int.export_fhir", lambda: _export(tab)),
               ("int.import_fhir", lambda: _import(tab)),
               ("int.send_webhook", lambda: _send(tab)),
               ("int.codes", lambda: _codes(tab)),
               ("int.lab", lambda: _lab(tab)))
    for row_actions in (actions[:3], actions[3:]):
        bar = tk.Frame(sec, bg=th["panel"])
        bar.pack(fill="x", padx=4, pady=2)
        for key, cmd in row_actions:
            rounded_button(bar, text=r88_t(key, lang),
                           bg=th["card"], fg=th["text"],
                           relief="flat", command=cmd).pack(
                               side="left", padx=(0, 6), pady=2)
    return wrap


def _need_patient(tab):
    fid = _fid(tab)
    if not fid:
        messagebox.showwarning(r88_t("int.frame", tab.lang),
                               r88_t("int.need_patient", tab.lang),
                               parent=tab)
    return fid


def _export(tab):
    fid = _need_patient(tab)
    if not fid:
        return False
    path = filedialog.asksaveasfilename(
        parent=tab, defaultextension=".json",
        initialfile="ANADOCTORFADY_FHIR_%s.json" % fid,
        filetypes=[("FHIR JSON", "*.json")])
    if not path:
        return False
    try:
        text = bundle_to_json(export_patient_bundle(fid))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except Exception as exc:
        messagebox.showerror(r88_t("int.frame", tab.lang),
                             str(exc), parent=tab)
        return False
    messagebox.showinfo(r88_t("int.frame", tab.lang),
                        r88_t("int.exported", tab.lang).format(
                            path=path), parent=tab)
    return True


def _import(tab):
    path = filedialog.askopenfilename(
        parent=tab, filetypes=[("FHIR JSON", "*.json")])
    if not path:
        return False
    try:
        with open(path, encoding="utf-8") as fh:
            result = import_bundle(fh.read())
    except Exception as exc:
        messagebox.showerror(r88_t("int.frame", tab.lang),
                             str(exc), parent=tab)
        return False
    c = result["counts"]
    messagebox.showinfo(
        r88_t("int.frame", tab.lang),
        r88_t("int.imported", tab.lang).format(
            fid=result["file_number"], enc=c["Encounter"],
            cond=c["Condition"], proc=c["Procedure"],
            obs=c["Observation"]), parent=tab)
    if hasattr(tab.app, "load_patients"):
        tab.app.load_patients()
    return True


def _send(tab):
    fid = _need_patient(tab)
    if not fid:
        return False
    try:
        status = send_webhook("patient.bundle",
                              export_patient_bundle(fid))
    except Exception as exc:  # off / no URL / network: show it
        messagebox.showerror(r88_t("int.frame", tab.lang),
                             str(exc), parent=tab)
        return False
    messagebox.showinfo(r88_t("int.frame", tab.lang),
                        r88_t("int.sent", tab.lang).format(
                            status=status), parent=tab)
    return True


def _codes(tab):
    fid = _need_patient(tab)
    if fid:
        from src.ui.codes_dialog import open_diagnosis_codes
        return open_diagnosis_codes(tab, fid)
    return None


def _lab(tab):
    fid = _need_patient(tab)
    if fid:
        from src.ui.codes_dialog import open_lab_result
        return open_lab_result(tab, fid)
    return None
