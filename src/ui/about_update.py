"""About section: version line, manual update check,
GitHub star button.

The version is read from APP_VERSION (single source, never
hardcoded here). The manual check runs on a daemon thread
(models.update_check.manual_check — bypasses the 24h automatic
throttle because the user asked) and polls back on the Tk main
thread, so the UI never freezes; every outcome is a plain
bilingual status line. A newer release is handed to the
existing notice flow (ui.update_ui) — download still happens
only from that dialog's button. <200 lines."""
import threading
import tkinter as tk
import webbrowser

from src.config.strings_r76 import tr as _tr
from src.config.theme import current
from src.models import star_prompt, update_check
from src.models.telemetry import APP_VERSION
from src.ui.rounded import rounded_button


def version_text(lang="en"):
    return _tr("about.version", lang).format(version=APP_VERSION)


def build_section(parent, app, lang="en"):
    """Version label + check button + status + star button.
    Returns the section frame (widgets kept as attributes so
    tests can drive them)."""
    th = current()
    sec = tk.Frame(parent, bg=th["bg"])
    sec.pack(pady=(2, 4))
    sec.version_lbl = tk.Label(
        sec, text=version_text(lang), bg=th["bg"], fg=th["muted"],
        font=("Segoe UI", 11, "bold"))
    sec.version_lbl.pack(pady=2)
    row = tk.Frame(sec, bg=th["bg"])
    row.pack(pady=4)
    sec.check_btn = rounded_button(
        row, text=_tr("about.check_updates", lang), bg=th["accent"],
        fg="white", font=("Segoe UI", 10, "bold"))
    sec.check_btn.pack(side="left", padx=4)
    sec.star_btn = rounded_button(
        row, text=_tr("about.star_btn", lang), bg=th["panel"],
        fg=th["text"], font=("Segoe UI", 10, "bold"),
        command=lambda: webbrowser.open(star_prompt.REPO_URL))
    sec.star_btn.pack(side="left", padx=4)
    sec.status_lbl = tk.Label(sec, text="", bg=th["bg"],
                              fg=th["text"], font=("Segoe UI", 10),
                              wraplength=700, justify="center")
    sec.status_lbl.pack(pady=2)
    state = {"busy": False, "result": None}

    def _poll():
        try:
            if not sec.winfo_exists():
                return
        except Exception:
            return
        if state["result"] is None:
            sec.after(120, _poll)
            return
        kind, payload = state["result"]
        state["busy"] = False
        sec.check_btn.configure(state="normal")
        if kind == "up_to_date":
            sec.status_lbl.configure(text=_tr(
                "about.up_to_date", lang).format(version=payload))
        elif kind == "available":
            sec.status_lbl.configure(text=_tr(
                "about.update_ready", lang).format(
                    version=payload["version"]))
            from src.ui import update_ui
            update_ui.show_pending(app, payload)
        else:
            sec.status_lbl.configure(
                text=_tr("about.check_failed", lang))

    def _check():
        if state["busy"]:
            return
        state["busy"] = True
        state["result"] = None
        sec.check_btn.configure(state="disabled")
        sec.status_lbl.configure(text=_tr("about.checking", lang))

        def _work():
            state["result"] = update_check.manual_check()

        threading.Thread(target=_work, daemon=True).start()
        sec.after(120, _poll)

    sec.check_btn.configure(command=_check)
    sec._check = _check  # tests drive the same path as a click
    return sec
