"""(C): Sensor section on the Settings screen.

Follows the attach_storage_section pattern (settings_storage_ui.py):
a RoundedFrame packed into the Settings body, vars on `tab`. Stored
via get_setting/set_setting: sensor_folder (never auto-created),
sensor_format (auto/iosb/image/dicom), sensor_smoothing (0-5) and
sensor_orientation_<loc> for the 8 locations. TWAIN-direct is the
primary route; the folder is only the Ai-Dental Export fallback.
The DTWAIN DLL is not vendored yet -- the status line says so
plainly instead of erroring. <200 lines."""
import tkinter as tk
from tkinter import filedialog, messagebox

from src.config.strings import t
from src.config.theme import current
from src.models.database import get_setting, set_setting
from src.models.sensor_capture import (FORMATS, get_capture_format,
                                       get_sensor_folder,
                                       get_smoothing_level)
from src.models.sensor_image import LOCATION_KEYS
from src.models.twain_capture import find_dtwain_dll
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame
from src.ui.rounded_lists import RoundedCombobox
from src.ui.rounded_widgets import RoundedEntry


def _lang(tab):
    return getattr(tab, "lang", "en") or "en"


def _s(key, lang):
    return t(key, lang)


def pick_sensor_folder(tab):
    """Folder picker: stores sensor_folder at once. The folder is
    NEVER created here -- Ai-Dental (or the user) creates it."""
    dest = filedialog.askdirectory(parent=tab, title=_s("sensor.folder", _lang(tab)),
                                   initialdir=get_sensor_folder() or "")
    if not dest:
        return
    tab.sensor_folder_var.set(dest)
    set_setting("sensor_folder", dest)


def save_sensor(tab):
    """Persist folder + format + smoothing (orientation saves per
    location from its own button)."""
    set_setting("sensor_folder", tab.sensor_folder_var.get().strip())
    set_setting("sensor_format", tab.sensor_format_var.get().strip() or "auto")
    try:
        set_setting("sensor_smoothing", int(tab.sensor_smooth_var.get()))
    except ValueError:
        set_setting("sensor_smoothing", 0)
    messagebox.showinfo(_s("sensor.saved_title", _lang(tab)),
                        _s("sensor.saved_msg", _lang(tab)))


def save_orientation(tab):
    """Persist the orientation shown for the selected location."""
    from src.models.sensor_capture import set_orientation
    loc = tab.sensor_loc_var.get()
    if loc not in LOCATION_KEYS:
        return
    set_orientation(loc, bool(tab.sensor_flip_var.get()),
                    int(tab.sensor_rot_var.get()))
    messagebox.showinfo(_s("sensor.saved_title", _lang(tab)),
                        _s("sensor.orient_saved", _lang(tab)).format(loc=loc))


def _load_orientation(tab, _event=None):
    """Fill flip + rotation from the stored value of the location."""
    from src.models.sensor_capture import get_orientation
    loc = tab.sensor_loc_var.get()
    if loc not in LOCATION_KEYS:
        return
    flip, rotation = get_orientation(loc)
    tab.sensor_flip_var.set(bool(flip))
    tab.sensor_rot_var.set(str(rotation))


def attach_sensor_section(body, tab):
    """Build the section into the Settings body; vars live on `tab`."""
    th = current()
    lang = _lang(tab)
    wrap = RoundedFrame(body, bg=th["panel"], border=th["border"],
                        title=_s("sensor.settings_title", lang), title_fg=th["text"])
    wrap.pack(fill="x", padx=10, pady=8)
    tab.sensor_wrap = wrap
    frm = wrap.inner
    tk.Label(frm, text=_s("sensor.folder", lang), bg=th["panel"], fg=th["text"]).grid(row=0, column=0, padx=6, pady=4, sticky="w")
    tab.sensor_folder_var = tk.StringVar(tab, value=get_sensor_folder())
    RoundedEntry(frm, textvariable=tab.sensor_folder_var, width=44).grid(row=0, column=1, padx=4, pady=4, sticky="w")
    rounded_button(frm, text=_s("sensor.browse", lang), bg=th["accent"],
                   command=lambda: pick_sensor_folder(tab)).grid(row=0, column=2, padx=4, pady=4)
    tk.Label(frm, text=_s("sensor.format", lang), bg=th["panel"], fg=th["text"]).grid(row=1, column=0, padx=6, pady=4, sticky="w")
    tab.sensor_format_var = tk.StringVar(tab, value=get_capture_format())
    RoundedCombobox(frm, textvariable=tab.sensor_format_var, values=list(FORMATS),
                    width=12, state="readonly").grid(row=1, column=1, padx=4, pady=4, sticky="w")
    tk.Label(frm, text=_s("sensor.smoothing", lang), bg=th["panel"], fg=th["text"]).grid(row=2, column=0, padx=6, pady=4, sticky="w")
    tab.sensor_smooth_var = tk.StringVar(tab, value=str(get_smoothing_level()))
    RoundedCombobox(frm, textvariable=tab.sensor_smooth_var,
                    values=[str(n) for n in range(6)], width=6,
                    state="readonly").grid(row=2, column=1, padx=4, pady=4, sticky="w")
    tk.Label(frm, text=_s("sensor.orientation", lang), bg=th["panel"], fg=th["text"]).grid(row=3, column=0, padx=6, pady=4, sticky="w")
    tab.sensor_loc_var = tk.StringVar(tab, value=LOCATION_KEYS[0])
    _loc = RoundedCombobox(frm, textvariable=tab.sensor_loc_var,
                           values=list(LOCATION_KEYS), width=6, state="readonly")
    _loc.grid(row=3, column=1, padx=4, pady=4, sticky="w")
    _loc.combo.bind("<<ComboboxSelected>>", lambda _e: _load_orientation(tab))
    tab.sensor_flip_var = tk.BooleanVar(tab, value=False)
    tk.Checkbutton(frm, text=_s("sensor.flip", lang), variable=tab.sensor_flip_var,
                   bg=th["panel"], fg=th["text"]).grid(row=3, column=2, padx=4, pady=4, sticky="w")
    tab.sensor_rot_var = tk.StringVar(tab, value="0")
    RoundedCombobox(frm, textvariable=tab.sensor_rot_var,
                    values=["0", "90", "180", "270"], width=6,
                    state="readonly").grid(row=3, column=3, padx=4, pady=4, sticky="w")
    _load_orientation(tab)
    tk.Label(frm, text=_s("sensor.primary_note", lang), bg=th["panel"], fg=th["muted"],
             wraplength=760, justify="left").grid(row=4, column=0, columnspan=4, padx=6, pady=4, sticky="w")
    _dll = find_dtwain_dll()
    _status = _s("sensor.dll_present", lang) if _dll else _s("sensor.dll_absent", lang)
    tk.Label(frm, text=_s("sensor.dll_note", lang).format(status=_status),
             bg=th["panel"], fg=th["muted"], wraplength=760,
             justify="left").grid(row=5, column=0, columnspan=4, padx=6, pady=4, sticky="w")
    rounded_button(frm, text=_s("sensor.save_settings", lang), bg=th["accent"],
                   command=lambda: save_sensor(tab)).grid(row=6, column=0, padx=6, pady=(4, 6), sticky="w")
    rounded_button(frm, text=_s("sensor.save_orientation", lang),
                   bg=th["card"], fg=th["text"],
                   command=lambda: save_orientation(tab)).grid(row=6, column=1, padx=4, pady=(4, 6), sticky="w")
