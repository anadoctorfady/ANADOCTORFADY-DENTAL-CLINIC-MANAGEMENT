"""UI: the one-time GitHub-star prompt dialog.

decide_early(app) runs in the shell's silent startup hook
BEFORE telemetry / the automatic update check (see
models.star_prompt for why the order matters) and only records
the decision; maybe_show(app) displays the dialog after login.
Any choice — Star, Later, Don't ask again, or closing the
window — marks the prompt done forever. Non-modal, never
blocks a feature, every failure silent. <200 lines."""
import tkinter as tk
import webbrowser

from src.config.strings_r76 import tr as _tr
from src.config.theme import current
from src.models import star_prompt
from src.ui.rounded import rounded_button

_PENDING = {"show": False}


def decide_early(app):
    """Record this launch's decision (startup hook, pre-login)."""
    try:
        _PENDING["show"] = bool(star_prompt.decide())
    except Exception:
        _PENDING["show"] = False
    return _PENDING["show"]


def maybe_show(app):
    """Show the dialog once, after login, when decided."""
    if not _PENDING["show"]:
        return None
    _PENDING["show"] = False
    try:
        return open_dialog(app)
    except Exception:
        return None


def open_dialog(app):
    lang = getattr(app, "lang", "en") or "en"
    th = current()
    win = tk.Toplevel(app)
    win.title(_tr("star.title", lang))
    win.configure(bg=th["bg"])
    win.resizable(False, False)
    body = tk.Frame(win, bg=th["bg"])
    body.pack(fill="both", expand=True, padx=16, pady=12)
    tk.Label(body, text=_tr("star.body", lang), bg=th["bg"],
             fg=th["text"], wraplength=380,
             justify="left").pack(anchor="w")
    btns = tk.Frame(body, bg=th["bg"])
    btns.pack(fill="x", pady=(12, 0))

    def _close(star=False):
        star_prompt.mark_done()
        if star:
            try:
                webbrowser.open(star_prompt.REPO_URL)
            except Exception:
                pass
        win.destroy()

    rounded_button(btns, text=_tr("star.star", lang),
                   bg=th["accent"], fg="white",
                   font=("Segoe UI", 10, "bold"),
                   command=lambda: _close(star=True)).pack(side="left")
    rounded_button(btns, text=_tr("star.later", lang),
                   bg=th["panel"], fg=th["text"],
                   command=_close).pack(side="left", padx=6)
    rounded_button(btns, text=_tr("star.never", lang),
                   bg=th["panel"], fg=th["text"],
                   command=_close).pack(side="right")
    win.protocol("WM_DELETE_WINDOW", _close)
    return win
