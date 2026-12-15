"""Settings storage section: centre identity + logo,
print-header designer, folders. Fields live in
settings_centre_fields / settings_print_header. <200 lines."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from src.config.settings import REPORTS
from src.config.strings import t
from src.config.strings_r16_settings import EN as _EN16, AR as _AR16
from src.config.strings_r30_logo import EN as _EN30, AR as _AR30
from src.reports.centre_logo import clear_logo, get_logo_path, set_logo
from src.config.theme import current
from src.models.database import get_setting, set_setting
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame
from src.ui.rounded_widgets import RoundedEntry
def _s(key, lang):
    """t when merged, else this round's own EN/AR dicts."""
    v = t(key, lang)
    if v != key:
        return v
    d30 = _AR30 if lang == "ar" else _EN30
    if key in d30:
        return d30[key]
    return (_AR16 if lang == "ar" else _EN16).get(key, key)
def resolve_reports_dir():
    """Effective reports folder: custom reports_dir or the default."""
    p = (get_setting("reports_dir", "") or "").strip()
    return Path(p) if p else REPORTS
def resolve_scans_dir():
    """Effective scans folder (R78C one helper: chosen image
    folder, legacy scans_dir, or the default)."""
    from src.config import image_location as il
    return il.scans_dir()
def resolve_xrays_dir():
    """Effective xrays folder (same helper as scans)."""
    from src.config import image_location as il
    return il.xrays_dir()
def _lang(tab):
    return getattr(tab, "lang", "en") or "en"
def _refresh_labels(tab):
    if hasattr(tab, "_storage_reports_lbl"):
        tab._storage_reports_lbl.config(text=_s("settings.storage_current", _lang(tab)).format(path=resolve_reports_dir()))
    from src.ui.settings_images_ui import refresh_label
    refresh_label(tab)
def pick_reports_dir(tab):
    """Folder picker: stores reports_dir at once, updates the label."""
    dest = filedialog.askdirectory(parent=tab, title=_s("settings.reports_dir", _lang(tab)),
                                   initialdir=str(resolve_reports_dir()))
    if not dest:
        return
    tab.reports_dir_var.set(dest)
    set_setting("reports_dir", dest)
    _refresh_labels(tab)
def pick_scans_dir(tab):
    """R78C: the scans picker is now the X-ray/image folder
    picker -- existing images move safely to the chosen folder."""
    from src.ui.settings_images_ui import pick_images_dir
    return pick_images_dir(tab)
def reset_reports_dir(tab):
    """Back to the default reports folder (empty reports_dir)."""
    tab.reports_dir_var.set("")
    set_setting("reports_dir", "")
    _refresh_labels(tab)
def reset_scans_dir(tab):
    """R78C: back to default = move images back beside the DB
    (or clear a missing folder's choice, with confirmation)."""
    from src.ui.settings_images_ui import reset_images_dir
    return reset_images_dir(tab)
def refresh_logo_preview(tab):
    """Show the stored logo thumbnail, or the 'No logo' text; the
    Add/Change button label follows whether a logo is set."""
    if not hasattr(tab, "_logo_preview"):
        return
    lang = _lang(tab)
    path = get_logo_path()
    if hasattr(tab, "_logo_btn"):
        tab._logo_btn.config(text=_s("settings.logo_change" if path else "settings.logo_add", lang))
    if path is None:
        tab._logo_photo = None
        tab._logo_preview.config(image="", text=_s("settings.logo_none", lang))
        return
    try:
        from PIL import Image, ImageTk
        im = Image.open(path)
        im.thumbnail((120, 44))
        tab._logo_photo = ImageTk.PhotoImage(im, master=tab._logo_preview)
        tab._logo_preview.config(image=tab._logo_photo, text="")
    except Exception:
        tab._logo_photo = None
        tab._logo_preview.config(image="", text=path.name)
def pick_logo(tab):
    """File picker: validate + store the logo at once. An
    invalid image shows a bilingual error and stores NOTHING."""
    dest = filedialog.askopenfilename(
        parent=tab, title=_s("settings.logo_pick_title", _lang(tab)),
        filetypes=[("Images", "*.png *.jpg *.jpeg"), ("PNG", "*.png"),
                   ("JPEG", "*.jpg *.jpeg")])
    if not dest:
        return
    try:
        set_logo(dest)
    except ValueError:
        messagebox.showerror(_s("settings.logo_invalid_title", _lang(tab)),
                             _s("settings.logo_invalid", _lang(tab)))
        return
    refresh_logo_preview(tab)
    getattr(tab, "_header_preview_refresh", lambda: None)()
def remove_logo(tab):
    """Remove the stored logo file + setting at once."""
    clear_logo()
    refresh_logo_preview(tab)
    getattr(tab, "_header_preview_refresh", lambda: None)()
def save_storage(tab):
    """Persist the centre-identity fields + folder vars (the folder
    pickers also save at once; this is the section's Save button)."""
    from src.ui.settings_centre_fields import save_centre_fields
    from src.ui.settings_print_header import save_print_header
    save_centre_fields(tab); save_print_header(tab)  # designer
    set_setting("reports_dir", tab.reports_dir_var.get().strip())
    _refresh_labels(tab)
    messagebox.showinfo(t("settings.saved_title", _lang(tab)), _s("settings.storage_saved", _lang(tab)))
def attach_storage_section(body, tab):
    """Build the section into the Settings body; vars live on `tab` so
    the pickers, the Save button and the tests all share them."""
    th = current()
    lang = _lang(tab)
    frm = RoundedFrame(body, bg=th["panel"], border=th["border"],
                       title=_s("settings.storage_frame", lang), title_fg=th["text"])
    frm.pack(fill="x", padx=10, pady=8)
    tab.storage_wrap = frm  # SettingsTab hides this for non-settings-admins
    frm = frm.inner
    _holder = tk.Frame(frm, bg=th["panel"])
    _holder.pack(fill="x")
    _controls = tk.Frame(_holder, bg=th["panel"])
    _preview_col = tk.Frame(_holder, bg=th["panel"])
    if lang == "ar":
        _controls.pack(side="right", fill="both", expand=True)
        _preview_col.pack(side="left", fill="y", padx=(6, 16))
    else:
        _controls.pack(side="left", fill="both", expand=True)
        _preview_col.pack(side="right", fill="y", padx=(16, 6))
    tab._header_preview_col = _preview_col
    tab._header_preview_width = 0
    _preview_col.config(width=1); _preview_col.pack_propagate(False)

    def _fit_preview(event=None):
        avail = _holder.winfo_width() - \
            _controls.winfo_reqwidth() - 24
        width = max(168, min(620, avail))
        if abs(width - tab._header_preview_width) > 8:
            tab._header_preview_width = width
            _preview_col.config(width=width)
            prev = getattr(tab, "_header_preview", None)
            if prev is not None:
                prev.config(width=width)
            refresh = getattr(tab, "_header_preview_refresh", None)
            if refresh: tab.after_idle(refresh)
    _holder.bind("<Configure>", _fit_preview)
    frm = _controls
    from src.ui.settings_centre_fields import attach_centre_fields
    attach_centre_fields(frm, tab)  # rows 0..7: clinic identity;
    tk.Label(frm, text=_s("settings.logo_label", lang), bg=th["panel"], fg=th["text"]).grid(row=8, column=0, padx=6, pady=4, sticky="w")
    tab._logo_preview = tk.Label(frm, text="", bg=th["panel"], fg=th["muted"])
    tab._logo_preview.grid(row=8, column=1, padx=4, pady=4, sticky="w")
    tab._logo_btn = rounded_button(frm, text=_s("settings.logo_add", lang), bg=th["accent"],
                                   command=lambda: pick_logo(tab))
    tab._logo_btn.grid(row=8, column=2, padx=4, pady=4)
    rounded_button(frm, text=_s("settings.logo_remove", lang), bg=th["panel"], fg=th["text"],
                   command=lambda: remove_logo(tab)).grid(row=8, column=3, padx=4, pady=4)
    refresh_logo_preview(tab)
    from src.ui.settings_print_header import attach_print_header
    _next = attach_print_header(
        frm, tab, 9, preview_parent=_preview_col,
        preview_width=620)
    tab.reports_dir_var = tk.StringVar(tab, value=get_setting("reports_dir", "") or "")
    tab.scans_dir_var = tk.StringVar(tab, value=get_setting("scans_dir", "") or "")
    tab.images_dir_var = tk.StringVar(tab, value=get_setting("images_dir", "") or "")
    for row, key, pick, reset in ((_next, "settings.reports_dir", pick_reports_dir, reset_reports_dir),
                                  (_next + 1, "settings.images_dir", pick_scans_dir, reset_scans_dir)):
        tk.Label(frm, text=_s(key, lang), bg=th["panel"], fg=th["text"]).grid(row=row, column=0, padx=6, pady=4, sticky="w")
        _lbl = tk.Label(frm, text="", bg=th["panel"], fg=th["muted"], wraplength=260, justify="left")
        _lbl.grid(row=row, column=1, padx=4, pady=4, sticky="w")
        if row == _next:
            tab._storage_reports_lbl = _lbl
        else:
            tab._storage_images_lbl = _lbl
            tab._storage_scans_lbl = _lbl  # legacy alias
        rounded_button(frm, text=_s("settings.choose_folder", lang), bg=th["accent"],
                       command=lambda p=pick: p(tab)).grid(row=row, column=2, padx=4, pady=4)
        rounded_button(frm, text=_s("settings.use_default", lang), bg=th["panel"], fg=th["text"],
                       command=lambda r=reset: r(tab)).grid(row=row, column=3, padx=4, pady=4)
    _refresh_labels(tab)
    tk.Label(frm, text=_s("settings.images_note", lang), bg=th["panel"], fg=th["muted"],
             wraplength=520, justify="left").grid(row=_next + 2, column=0, columnspan=4, padx=6, pady=4, sticky="w")
    tk.Label(frm, text=_s("settings.storage_note", lang), bg=th["panel"], fg=th["muted"],
             wraplength=520, justify="left").grid(row=_next + 3, column=0, columnspan=4, padx=6, pady=4, sticky="w")
    rounded_button(frm, text=_s("settings.storage_save", lang), bg=th["accent"],
                   command=lambda: save_storage(tab)).grid(row=_next + 4, column=0, padx=6, pady=(4, 6), sticky="w")
