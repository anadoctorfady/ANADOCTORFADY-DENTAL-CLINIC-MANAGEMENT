"""H: live print-header preview -- rebuilt rows
honouring per-line position + beside-previous grouping; the
box grows with content so the whole header is always visible,
never clipped, even at Large logo size. Split from
settings_print_header for the 200-line rule."""
import tkinter as tk

from src.config.strings_r74 import tr as _tr74
from src.config.strings_r75 import tr as _tr75
from src.reports.header_layout import LINES
from src.ui.settings_print_header import (
    _ANCHOR, _POS_KEYS, _PREVIEW_PX, _SIZE_KEYS, _lang, _picked)


def _values(tab):
    def _v(name):
        var = getattr(tab, name, None)
        return var.get().strip() if var is not None else ""
    phones = " · ".join(v for v in (
        _v("centre_phone_var"), _v("centre_mobile2_var"),
        _v("centre_landline_var")) if v)
    return {"clinic": _v("clinic_name_var"),
            "doctor": _v("doctor_name_var"),
            "specialty": _v("specialty_var"),
            "address": _v("centre_address_var"),
            "phones": phones}


def refresh_preview(tab):
    """Rebuild the live preview rows from current field values
    (unsaved edits included), honouring per-line position and
    beside-previous grouping. The box grows to fit everything."""
    prev = getattr(tab, "_header_preview", None)
    if prev is None:
        return
    from src.config.theme import current
    th, lang = current(), _lang(tab)
    for child in prev.winfo_children():
        child.destroy()
    # Box width follows the side column; a small spacer keeps
    # it from collapsing when the header is empty, without
    # forcing Settings to overflow sideways.
    box_w = prev.winfo_width()
    if box_w < 100:
        box_w = getattr(tab, "_header_preview_width", 620)
    tk.Frame(prev, bg=th["card"], width=min(box_w, 300),
             height=1).pack()
    values = _values(tab)
    from src.reports.header_images import get_image_path
    image_paths = {k: get_image_path(k) for k in
                   ("syndicate", "logo", "cert_image")}
    present = {k for k, v in values.items() if v}
    present |= {k for k, p in image_paths.items() if p is not None}
    rows = []
    for line in LINES:
        if line not in present:
            continue
        beside_var = tab.header_line_vars[line][1]
        beside = beside_var is not None and beside_var.get() == \
            _tr75("settings.header_beside", lang)
        if rows and beside:
            rows[-1].append(line)
        else:
            rows.append([line])
    fonts = {"clinic": ("Segoe UI", 16, "bold"),
             "doctor": ("Segoe UI", 12, "bold"),
             "specialty": ("Segoe UI", 11),
             "address": ("Segoe UI", 10),
             "phones": ("Segoe UI", 10)}
    tab._hp_photos = {}
    for row_lines in rows:
        frame = tk.Frame(prev, bg=th["card"])
        frame.pack(fill="x", padx=12, pady=2)
        # Each beside-cell gets its share of the preview box
        # width, images fit inside it (never clipped).
        cell_w = max(80, (box_w - 24) // len(row_lines) - 8)
        for line in row_lines:
            pos = _picked(tab.header_line_vars[line][0],
                          _POS_KEYS, lang, "center")
            cell = tk.Frame(frame, bg=th["card"])
            cell.pack(side="left", expand=True, fill="x")
            if line in image_paths:
                lbl = tk.Label(cell, bg=th["card"], fg=th["muted"],
                               anchor=_ANCHOR[pos])
                lbl.pack(fill="x")
                _preview_image(tab, lbl, line,
                               image_paths[line], lang, cell_w)
            else:
                tk.Label(cell, text=values[line], bg=th["card"],
                         fg=th["text"], font=fonts[line],
                         anchor=_ANCHOR[pos],
                         justify=pos).pack(fill="x")
    prev.update_idletasks()


_IMAGE_PX = {"syndicate": (460, 100), "cert_image": (300, 120)}


def _preview_image(tab, lbl, kind, path, lang, cell_w):
    """One header image at its stretch size (unsaved edits
    included), fitted to its cell so it never clips."""
    if path is None:
        lbl.config(image="", text="")
        return
    if kind == "logo":
        size = _picked(tab.logo_size_var, _SIZE_KEYS, lang,
                       "medium")
        default_px = _PREVIEW_PX[size]
    else:
        default_px = _IMAGE_PX[kind]
    stretch = None
    vars_ = getattr(tab, "header_stretch_vars", {}).get(kind)
    if vars_ is not None:
        stretch = (vars_[0].get(), vars_[1].get())
    try:
        from PIL import Image, ImageTk
        from src.reports.header_images import preview_size_px
        im = Image.open(path)
        w, h = preview_size_px(kind, im.width, im.height,
                               default_px, cell_w, stretch)
        im = im.resize((w, h))
        photo = ImageTk.PhotoImage(im, master=lbl)
        tab._hp_photos[kind] = photo
        if kind == "logo":
            tab._hp_photo = photo
        lbl.config(image=photo, text="")
    except Exception:
        lbl.config(image="", text=path.name)


