"""/75 H: print-header designer rows of the Settings
storage section. EACH header line (logo, clinic name, doctor
name, address, phones) has its own position choice
(left/centre/right) and layout choice (new line / beside the
previous line); logo size small/medium/large; a LARGE live
preview that always shows the whole header, never clipped --
the preview box grows with its content. Defaults (all centred,
stacked, medium) reproduce the pre-round-74 header. Vars live
on `tab`; save_print_header persists them.

syndicate header image, specialty & certificates
text + image lines join the same per-line rows; image pick and
stretch rows live in settings_header_images."""
import tkinter as tk

from src.config.strings_r74 import tr as _tr74
from src.config.strings_r75 import tr as _tr75
from src.config.strings_r78b import tr as _tr78
from src.models.database import get_setting, set_setting
from src.reports.header_layout import LINES, line_beside, line_position
from src.reports.print_header import POSITIONS, SIZES, header_logo_size
from src.ui.rounded_widgets import RoundedEntry
from src.ui.rounded_lists import RoundedCombobox

_POS_KEYS = {p: f"settings.header_pos_{p}" for p in POSITIONS}
_SIZE_KEYS = {s: f"settings.logo_size_{s}" for s in SIZES}
_PREVIEW_PX = {"small": (110, 44), "medium": (170, 66),
               "large": (250, 96)}
_ANCHOR = {"left": "w", "center": "center", "right": "e"}


def _lang(tab):
    return getattr(tab, "lang", "en") or "en"


def _picked(var, keys, lang, default):
    label = var.get()
    for value, key in keys.items():
        if label == _tr74(key, lang):
            return value
    return default


def attach_print_header(frm, tab, row, preview_parent=None,
                        preview_width=620):
    """Designer rows starting at `row`; returns the next free row.
    The live preview sits BESIDE the controls (owner request):
    in `preview_parent` when the caller provides a side column,
    else in a side column of `frm` itself -- never below."""
    from src.config.theme import current
    th, lang = current(), _lang(tab)
    tk.Label(frm, text=_tr74("settings.print_header_title", lang),
             bg=th["panel"], fg=th["text"],
             font=("Segoe UI", 10, "bold")).grid(
                 row=row, column=0, columnspan=4, padx=6,
                 pady=(10, 2), sticky="w")
    tk.Label(frm, text=_tr74("settings.doctor_name", lang),
             bg=th["panel"], fg=th["text"]).grid(
                 row=row + 1, column=0, padx=6, pady=4, sticky="w")
    tab.doctor_name_var = tk.StringVar(
        tab, value=get_setting("doctor_name", "") or "")
    RoundedEntry(frm, textvariable=tab.doctor_name_var,
                 width=32).grid(row=row + 1, column=1, padx=4,
                                pady=4, sticky="w")
    # R78B: specialty & certificates text (empty by default).
    tk.Label(frm, text=_tr78("settings.header_line_specialty",
                             lang),
             bg=th["panel"], fg=th["text"]).grid(
                 row=row + 2, column=0, padx=6, pady=4, sticky="w")
    tab.specialty_var = tk.StringVar(
        tab, value=get_setting("doctor_specialty", "") or "")
    RoundedEntry(frm, textvariable=tab.specialty_var,
                 width=32).grid(row=row + 2, column=1, padx=4,
                                pady=4, sticky="w")
    # H: one row per header line -- own position + layout.
    tab.header_line_vars = {}
    r = row + 3
    for line in LINES:
        label = _tr78("settings.header_line_%s" % line, lang)
        if label == "settings.header_line_%s" % line:
            label = _tr75("settings.header_line_%s" % line, lang)
        tk.Label(frm, text=label, wraplength=150,
                 justify="left",
                 bg=th["panel"], fg=th["text"]).grid(
                     row=r, column=0, padx=6, pady=2, sticky="w")
        pos_var = tk.StringVar(
            tab, value=_tr74(_POS_KEYS[line_position(line)], lang))
        RoundedCombobox(
            frm, width=14, state="readonly",
            values=[_tr74(_POS_KEYS[p], lang) for p in POSITIONS],
            textvariable=pos_var).grid(
                row=r, column=1, padx=4, pady=2, sticky="w")
        beside_var = None
        if line != LINES[0]:  # first line has no previous line
            beside_var = tk.StringVar(tab, value=_tr75(
                "settings.header_beside" if line_beside(line)
                else "settings.header_new_line", lang))
            RoundedCombobox(
                frm, width=15, state="readonly",
                values=[_tr75("settings.header_new_line", lang),
                        _tr75("settings.header_beside", lang)],
                textvariable=beside_var).grid(
                    row=r, column=2, padx=4, pady=2, sticky="w")
        tab.header_line_vars[line] = (pos_var, beside_var)
        r += 1
    tk.Label(frm, text=_tr74("settings.logo_size", lang),
             bg=th["panel"], fg=th["text"]).grid(
                 row=r, column=0, padx=6, pady=4, sticky="w")
    tab.logo_size_var = tk.StringVar(
        tab, value=_tr74(_SIZE_KEYS[header_logo_size()], lang))
    RoundedCombobox(
        frm, width=16, state="readonly",
        values=[_tr74(_SIZE_KEYS[s], lang) for s in SIZES],
        textvariable=tab.logo_size_var).grid(
            row=r, column=1, padx=4, pady=4, sticky="w")
    r += 1
    # R78B: syndicate/certificates image rows + stretch rows.
    from src.ui.settings_header_images import attach_header_images
    r = attach_header_images(frm, tab, r)
    # Preview BESIDE the controls, aligned with the top of the
    # personal-info fields, so edits show at once without
    # scrolling down. Box grows with content (no fixed height,
    # no clipping even at Large logo size), wide and clear.
    _own_parent = preview_parent is None
    if _own_parent:
        preview_parent = tk.Frame(frm, bg=th["panel"])
        preview_parent.grid(row=0, column=4, rowspan=40,
                            padx=(16, 6), pady=4, sticky="n")
    tk.Label(preview_parent,
             text=_tr74("settings.header_preview", lang),
             bg=th["panel"], fg=th["text"],
             font=("Segoe UI", 10, "bold")).pack(anchor="w",
                                                 pady=(2, 4))
    prev = tk.Frame(preview_parent, bg=th["card"],
                    highlightthickness=1,
                    highlightbackground=th["border"],
                    width=preview_width)
    prev.pack(anchor="nw", fill="x")
    prev.config(width=preview_width)
    tab._header_preview = prev
    if _own_parent:
        tab._header_preview_width = preview_width
    tab._header_preview_parent = preview_parent
    tk.Label(frm, text=_tr74("settings.header_hint", lang),
             bg=th["panel"], fg=th["muted"], wraplength=520,
             justify="left").grid(row=r, column=0, columnspan=4,
                                  padx=6, pady=2, sticky="w")
    from src.ui.settings_header_preview import refresh_preview
    tab._header_preview_refresh = lambda: refresh_preview(tab)
    watched = [tab.doctor_name_var, tab.specialty_var,
               tab.logo_size_var,
               getattr(tab, "clinic_name_var", None),
               getattr(tab, "centre_address_var", None),
               getattr(tab, "centre_phone_var", None),
               getattr(tab, "centre_mobile2_var", None),
               getattr(tab, "centre_landline_var", None)]
    for pos_var, beside_var in tab.header_line_vars.values():
        watched += [pos_var, beside_var]
    for w_var, h_var in tab.header_stretch_vars.values():
        watched += [w_var, h_var]
    for var in watched:
        if var is not None:
            var.trace_add("write", lambda *_a: refresh_preview(tab))
    refresh_preview(tab)
    return r + 1


def save_print_header(tab):
    """Persist doctor name + specialty + per-line layout + logo
    size + header-image stretch."""
    lang = _lang(tab)
    set_setting("doctor_name", tab.doctor_name_var.get().strip())
    set_setting("doctor_specialty", tab.specialty_var.get().strip())
    from src.ui.settings_header_images import save_header_images
    save_header_images(tab)
    for line, (pos_var, beside_var) in \
            tab.header_line_vars.items():
        set_setting("header_%s_position" % line,
                    _picked(pos_var, _POS_KEYS, lang, "center"))
        if beside_var is not None:
            set_setting(
                "header_%s_beside" % line,
                "1" if beside_var.get() == _tr75(
                    "settings.header_beside", lang) else "0")
    set_setting("print_logo_size",
                _picked(tab.logo_size_var, _SIZE_KEYS, lang,
                        "medium"))
