"""Startup guard for a moved data folder.

No pointer (fresh install included) -> True immediately, normal
first run. Pointer present but target unavailable -> a clear
dialog: Retry / Choose folder / Exit. Choosing a folder with no
database needs explicit confirmation; only then start_empty_in
writes the fresh-start pointer and startup proceeds to create a
new database there. Cancelling or any failure leaves the original
pointer untouched. An invalid database is refused."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from src.config.data_location import (DataLocationUnavailable,
                                      resolve_data_dir,
                                      start_empty_in,
                                      valid_clinic_db, write_pointer)
from src.config.strings_r70 import AR, EN
from src.ui.rounded import rounded_button

BG, TEXT, ACCENT = "#F6F1E9", "#2C241D", "#D97736"


def _s(key, lang):
    return (AR if lang == "ar" else EN)[key]


def _choose(default_dir, lang, root):
    dest = filedialog.askdirectory(
        parent=root, title=_s("data.choose_existing", lang))
    if not dest:
        return False
    dest = Path(dest)
    if (dest / "clinic.db").exists():
        if not valid_clinic_db(dest / "clinic.db"):
            messagebox.showerror(_s("data.missing_title", lang),
                                 _s("data.invalid_folder", lang),
                                 parent=root)
            return False
        write_pointer(dest, lang=lang, default_dir=default_dir)
        return True
    if not messagebox.askyesno(
            _s("data.empty_confirm_title", lang),
            _s("data.empty_confirm", lang), parent=root):
        return False  # cancelled: original pointer untouched
    try:
        # Creates folder + fresh pointer only after confirmation;
        # resolve then accepts it and init_db creates the new DB.
        start_empty_in(dest, lang=lang, default_dir=default_dir)
    except (OSError, ValueError) as e:
        messagebox.showerror(_s("data.missing_title", lang),
                             str(e), parent=root)
        return False
    return True


def _message(err, lang):
    # A malformed pointer's path is the pointer FILE, never shown
    # as if it were the data folder.
    if err.reason == "bad_pointer":
        return _s("data.bad_pointer", lang)
    if err.reason == "readonly":
        return _s("data.readonly", lang).format(path=err.path)
    return _s("data.missing", lang).format(path=err.path)


def ensure_data_location(default_dir=None):
    """True when startup may proceed to open the database."""
    while True:
        try:
            resolve_data_dir(default_dir)
            return True
        except DataLocationUnavailable as e:
            lang, err = e.lang, e
        root = tk.Tk()
        root.title(_s("data.missing_title", lang))
        root.configure(bg=BG)
        result = {"action": "exit"}
        tk.Label(root, text=_message(err, lang),
                 bg=BG, fg=TEXT, wraplength=560, justify="left",
                 font=("Segoe UI", 11)).pack(padx=16, pady=14)
        row = tk.Frame(root, bg=BG)
        row.pack(padx=16, pady=(0, 14))

        def pick(action):
            result["action"] = action
            if action == "choose":
                if _choose(default_dir, lang, root):
                    result["action"] = "retry"
                else:
                    return  # stay in the dialog
            root.destroy()

        for key, action in (("data.retry", "retry"),
                            ("data.choose", "choose"),
                            ("data.exit", "exit")):
            rounded_button(row, text=_s(key, lang), bg=ACCENT,
                           fg=BG, relief="flat",
                           command=lambda a=action: pick(a)).pack(
                               side="left", padx=4)
        root.protocol("WM_DELETE_WINDOW", lambda: pick("exit"))
        root.mainloop()
        if result["action"] == "exit":
            return False
        # retry / chosen (incl. confirmed empty start): resolve
        # again -- the fresh pointer now resolves, so main
        # proceeds and init_db creates the database there.
