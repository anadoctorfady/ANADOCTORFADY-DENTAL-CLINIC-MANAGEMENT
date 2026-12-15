"""header-image rows of the Settings print-header
designer -- add/change/remove for the syndicate prescription
header image and the name/specialty/certificates image (the
centre logo keeps its round-30 row above), plus a stretch row
(width/height mm, empty = automatic) for each of the three
header images. Pick/remove save at once like the logo; stretch
values persist with the section Save (save_header_images).
Vars/widgets live on `tab`. <200 lines."""
import tkinter as tk
from tkinter import filedialog, messagebox

from src.config.strings_r78b import tr as _tr
from src.models.database import get_setting, set_setting
from src.reports.header_images import (
    clamp_height, clamp_width, clear_image, get_image_path,
    set_image)
from src.ui.rounded import rounded_button
from src.ui.rounded_widgets import RoundedEntry

IMAGE_KINDS = ("syndicate", "cert_image")
STRETCH_KINDS = ("logo", "syndicate", "cert_image")
_STRETCH_LABEL = {"logo": "settings.logo_stretch",
                  "syndicate": "settings.syndicate_stretch",
                  "cert_image": "settings.cert_image_stretch"}


def _lang(tab):
    return getattr(tab, "lang", "en") or "en"


def _refresh(tab, kind):
    """Thumbnail + Add/Change label for one image row."""
    lbl = tab._header_image_preview.get(kind)
    if lbl is None:
        return
    lang, path = _lang(tab), get_image_path(kind)
    btn = tab._header_image_btn.get(kind)
    if btn is not None:
        btn.config(text=_tr("settings.header_image_change" if path
                            else "settings.header_image_add", lang))
    if path is None:
        tab._header_image_photo[kind] = None
        lbl.config(image="", text=_tr(
            "settings.header_image_none", lang))
        return
    try:
        from PIL import Image, ImageTk
        im = Image.open(path)
        im.thumbnail((160, 48))
        # master=label: bare PhotoImage binds to the wrong root
        # when the gate opens more than one Tk root.
        photo = ImageTk.PhotoImage(im, master=lbl)
        tab._header_image_photo[kind] = photo
        lbl.config(image=photo, text="")
    except Exception:
        tab._header_image_photo[kind] = None
        lbl.config(image="", text=path.name)


def _pick(tab, kind):
    dest = filedialog.askopenfilename(
        parent=tab,
        title=_tr("settings.header_image_pick_title", _lang(tab)),
        filetypes=[("Images", "*.png *.jpg *.jpeg"),
                   ("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg")])
    if not dest:
        return
    try:
        set_image(kind, dest)
    except ValueError:
        messagebox.showerror(
            _tr("settings.header_image_invalid_title", _lang(tab)),
            _tr("settings.header_image_invalid", _lang(tab)))
        return
    _refresh(tab, kind)
    getattr(tab, "_header_preview_refresh", lambda: None)()


def _remove(tab, kind):
    clear_image(kind)
    _refresh(tab, kind)
    getattr(tab, "_header_preview_refresh", lambda: None)()


def attach_header_images(frm, tab, row):
    """Image pick rows + stretch rows from `row`; next free row."""
    from src.config.theme import current
    th, lang = current(), _lang(tab)
    tab._header_image_preview = {}
    tab._header_image_btn = {}
    tab._header_image_photo = {}
    r = row
    for kind in IMAGE_KINDS:
        tk.Label(frm, text=_tr(
            "settings.header_line_%s" % kind, lang),
            bg=th["panel"], fg=th["text"], wraplength=150,
            justify="left").grid(
                row=r, column=0, padx=6, pady=4, sticky="w")
        lbl = tk.Label(frm, text="", bg=th["panel"],
                       fg=th["muted"])
        lbl.grid(row=r, column=1, padx=4, pady=4, sticky="w")
        tab._header_image_preview[kind] = lbl
        btn = rounded_button(
            frm, text=_tr("settings.header_image_add", lang),
            bg=th["accent"],
            command=lambda k=kind: _pick(tab, k))
        btn.grid(row=r, column=2, padx=4, pady=4)
        tab._header_image_btn[kind] = btn
        rounded_button(
            frm, text=_tr("settings.header_image_remove", lang),
            bg=th["panel"], fg=th["text"],
            command=lambda k=kind: _remove(tab, k)).grid(
                row=r, column=3, padx=4, pady=4)
        _refresh(tab, kind)
        r += 1
    tab.header_stretch_vars = {}
    for kind in STRETCH_KINDS:
        tk.Label(frm, text=_tr(_STRETCH_LABEL[kind], lang),
                 bg=th["panel"], fg=th["text"], wraplength=150,
                 justify="left").grid(
                     row=r, column=0, padx=6, pady=4, sticky="w")
        cell = tk.Frame(frm, bg=th["panel"])
        cell.grid(row=r, column=1, columnspan=3, padx=4, pady=4,
                  sticky="w")
        vars_ = []
        for label_key, setting in (
                ("settings.stretch_width",
                 "header_%s_width_mm" % kind),
                ("settings.stretch_height",
                 "header_%s_height_mm" % kind)):
            tk.Label(cell, text=_tr(label_key, lang),
                     bg=th["panel"], fg=th["text"]).pack(
                         side="left", padx=(0, 4))
            var = tk.StringVar(
                tab, value=get_setting(setting, "") or "")
            RoundedEntry(cell, textvariable=var, width=8).pack(
                side="left", padx=(0, 12))
            vars_.append(var)
        tab.header_stretch_vars[kind] = tuple(vars_)
        r += 1
    tk.Label(frm, text=_tr("settings.stretch_hint", lang),
             bg=th["panel"], fg=th["muted"], wraplength=520,
             justify="left").grid(row=r, column=0, columnspan=4,
                                  padx=6, pady=2, sticky="w")
    return r + 1


def save_header_images(tab):
    """Persist stretch values, clamped (empty/invalid = automatic
    size, stored empty so defaults stay exactly as before)."""
    for kind, (w_var, h_var) in tab.header_stretch_vars.items():
        for var, clamp, setting in (
                (w_var, clamp_width, "header_%s_width_mm" % kind),
                (h_var, clamp_height,
                 "header_%s_height_mm" % kind)):
            value = clamp(var.get())
            set_setting(setting, "" if value is None else
                        ("%g" % value))
            var.set("" if value is None else "%g" % value)
