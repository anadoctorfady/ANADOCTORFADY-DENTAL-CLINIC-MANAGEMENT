"""(C): sensor capture dialog for the patient file.
Original Tkinter only; clean-room, no My_clinic code. Flow order
(user-locked): 1) TWAIN-direct (PRIMARY, default), 2) folder-watch
on an Ai-Dental Export folder (FALLBACK) -- Ai-Dental keeps captures
in its own database; a file appears only on manual Export. TWAIN
blocks its thread, so acquire + watching run in worker threads
polled with.after -- the UI never freezes. First-time choosers
(smoothing / the picked tooth's location orientation) are asked
once at Save time and stored. Helpers: sensor_capture_core.py."""
import io
import queue
import tempfile
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog
from PIL import Image, ImageTk
from src.config.strings_r66 import r66_t
from src.config.theme import current
from src.models.database import get_setting, set_setting
from src.models.dicom2d import read_dicom_slice
from src.models.sensor_capture import (get_capture_format, get_orientation,
                                       get_sensor_folder, get_smoothing_level)
from src.models.sensor_watcher import SensorWatcher
from src.models.twain_capture import acquire_twain_image
from src.ui.rounded import rounded_button
from src.ui.rounded_lists import RoundedCombobox
from src.ui.sensor_capture_core import (TEETH, location_for_tooth,
                                        process_image, save_captured)
def _ask_orientation(parent, lang, loc):
    """First-time orientation prompt (flip + rotation) for one location.
    Returns (flip, rotation) or None when cancelled."""
    th = current()
    win = tk.Toplevel(parent)
    win.title(r66_t("sensor.orientation_ask", lang).format(loc=loc))
    win.configure(bg=th["panel"])
    win.transient(parent)
    win.grab_set()
    out = {"value": None}
    flip_var = tk.BooleanVar(win, value=False)
    rot_var = tk.StringVar(win, value="0")
    tk.Label(win, text=r66_t("sensor.orientation_ask", lang).format(loc=loc), bg=th["panel"], fg=th["text"]).pack(padx=12, pady=(10, 2))
    tk.Checkbutton(win, text=r66_t("sensor.flip", lang), variable=flip_var, bg=th["panel"], fg=th["text"]).pack(anchor="w", padx=12)
    tk.Label(win, text=r66_t("sensor.rotation", lang), bg=th["panel"], fg=th["text"]).pack(anchor="w", padx=12)
    RoundedCombobox(win, textvariable=rot_var, values=["0", "90", "180", "270"], width=6, state="readonly").pack(anchor="w", padx=12)
    def _ok():
        out["value"] = (bool(flip_var.get()), int(rot_var.get()))
        win.destroy()
    rounded_button(win, text="OK", bg=th["accent"], fg="white", command=_ok).pack(pady=(4, 10))
    win.wait_window()
    return out["value"]
def _image_from_bytes(data):
    """PIL image from raw bytes, or None when unreadable."""
    try:
        img = Image.open(io.BytesIO(data)); img.load(); return img.copy()
    except Exception:
        return None
def open_sensor_capture_dialog(parent, app, patient_id, current_user="",
                               lang="en", on_saved=None, twain_fn=None,
                               watcher_cls=None, get_fn=None, set_fn=None):
    """Capture dialog. Returns the Toplevel. Cancelling changes
    nothing; every error shows a bilingual message, never a crash."""
    th = current(); lang = lang or "en"
    get_fn = get_fn or get_setting; set_fn = set_fn or set_setting
    twain_fn = twain_fn or acquire_twain_image
    watcher_cls = watcher_cls or SensorWatcher
    win = tk.Toplevel(parent)
    win.title(r66_t("sensor.title", lang)); win.configure(bg=th["panel"])
    win.capture_state = {"image": None, "data": None, "kind": None}
    if patient_id is None:
        messagebox.showwarning(r66_t("sensor.title", lang), r66_t("sensor.no_patient", lang), parent=win)
        win.destroy(); return win
    tk.Label(win, text=r66_t("sensor.tooth", lang), bg=th["panel"], fg=th["text"]).pack(anchor="w", padx=12, pady=(10, 0))
    tooth_var = tk.StringVar(win, value="11")
    RoundedCombobox(win, textvariable=tooth_var, values=TEETH, width=8, state="readonly").pack(anchor="w", padx=12)
    tk.Label(win, text=r66_t("sensor.method", lang), bg=th["panel"], fg=th["text"]).pack(anchor="w", padx=12, pady=(8, 0))
    method_var = tk.StringVar(win, value="twain")
    for val, key in (("twain", "sensor.method_twain"), ("folder", "sensor.method_folder")):
        tk.Radiobutton(win, text=r66_t(key, lang), variable=method_var, value=val, bg=th["panel"], fg=th["text"], selectcolor=th["card"]).pack(anchor="w", padx=12)
    folder = get_sensor_folder(get_fn)
    tk.Label(win, text=folder, bg=th["panel"], fg=th["muted"], wraplength=420, justify="left").pack(anchor="w", padx=12)
    status = tk.Label(win, text="", bg=th["panel"], fg=th["muted"], wraplength=420, justify="left")
    status.pack(fill="x", padx=12, pady=6)
    prev = tk.Label(win, text=r66_t("sensor.preview", lang), bg=th["card"], fg=th["muted"], width=52, height=12)
    prev.pack(padx=12, pady=4)
    win.capture_status = status
    def _show_preview(img):
        thumb = img.copy(); thumb.thumbnail((380, 260))
        photo = ImageTk.PhotoImage(thumb, master=win)
        win.capture_photo = photo; prev.config(image=photo, text="")
        btn_save.config(state="normal")
    def _fail(msg):
        status.config(text=msg)
        messagebox.showerror(r66_t("sensor.title", lang), msg, parent=win)
    def _acquire_twain():
        status.config(text=r66_t("sensor.waiting_twain", lang)); btn_acq.config(state="disabled")
        holder = {}
        def _work():
            try: holder["res"] = twain_fn(source=None, show_ui=False)
            except Exception as exc: holder["res"] = {"ok": False, "code": "twain_failed", "error": str(exc)}
        threading.Thread(target=_work, daemon=True).start()
        def _poll():
            if "res" not in holder:
                win.after(200, _poll); return
            btn_acq.config(state="normal")
            res = holder["res"]
            if not res.get("ok"):
                code = res.get("code", "")
                msgs = {"dll_missing": "sensor.dll_missing", "no_source": "sensor.no_source", "not_windows": "sensor.twain_unavailable"}
                key = msgs.get(code)
                msg = r66_t(key, lang) if key else r66_t("sensor.acquire_failed", lang).format(error=res.get("error", code))
                return _fail(msg)
            win.capture_state.update(image=res["image"], data=None, kind="image")
            _show_preview(res["image"]); status.config(text="")
        win.after(200, _poll)
    def _start_watch():
        events = queue.Queue(); stop = {"flag": False}
        watcher = watcher_cls(folder, fmt=get_capture_format(get_fn), on_file=lambda e: events.put(("ok", e)), on_warning=lambda e: events.put(("warn", e)))
        status.config(text=r66_t("sensor.waiting_folder", lang).format(folder=folder))
        btn_acq.config(state="disabled"); win.capture_stop = stop
        def _work():
            while not stop["flag"]:
                try: watcher.scan_once(); watcher.check_pending()
                except Exception: pass
                time.sleep(0.5)
        threading.Thread(target=_work, daemon=True).start()
        def _drain():
            if stop["flag"]: return
            try:
                while True:
                    kind, ev = events.get_nowait()
                    if kind == "warn": status.config(text=r66_t("sensor.rejected", lang).format(reason=ev.get("reason", "")))
                    else: _handle_event(ev)
            except queue.Empty: pass
            win.after(500, _drain)
        win.after(500, _drain)
    def _handle_event(ev):
        if ev.get("kind") == "dicom":
            with tempfile.NamedTemporaryFile(suffix=".dcm", delete=False) as fh:
                fh.write(ev.get("data") or b""); tmp = fh.name
            res = read_dicom_slice(tmp); Path(tmp).unlink(missing_ok=True)
            if not res.get("ok"): return _fail(r66_t("sensor.bad_file", lang).format(error=res.get("message", "")))
            win.capture_state.update(image=None, data=ev.get("data"), kind="dicom")
            return _show_preview(res["image"])
        img = ev.get("image") or _image_from_bytes(ev.get("data") or b"")
        if img is None: return _fail(r66_t("sensor.bad_file", lang).format(error=""))
        win.capture_state.update(image=img, data=None, kind="image")
        _show_preview(img)
    def _save():
        st = win.capture_state
        if st["image"] is None and st["data"] is None: return _fail(r66_t("sensor.no_file", lang))
        tooth = tooth_var.get()
        try: loc = location_for_tooth(tooth)
        except ValueError: return _fail(r66_t("sensor.bad_file", lang).format(error=tooth))
        image, data, kind = st["image"], st["data"], st["kind"]
        if kind != "dicom":
            if get_fn("sensor_smoothing", None) is None:
                level = simpledialog.askinteger(r66_t("sensor.title", lang), r66_t("sensor.smoothing_ask", lang), parent=win, minvalue=0, maxvalue=5, initialvalue=0)
                if level is None: return
                set_fn("sensor_smoothing", level)
            else: level = get_smoothing_level(get_fn)
            if get_fn(f"sensor_orientation_{loc}", None) is None:
                ans = _ask_orientation(win, lang, loc)
                if ans is None: return
                flip, rotation = ans
                set_fn(f"sensor_orientation_{loc}", f"{1 if flip else 0},{rotation}")
            else: flip, rotation = get_orientation(loc, get_fn)
            try: image = process_image(image, tooth, level, flip, rotation)
            except Exception as exc: return _fail(r66_t("sensor.bad_file", lang).format(error=exc))
        try: save_captured(patient_id, image=image, data=data, kind=kind, tooth=tooth, current_user=current_user, lang=lang)
        except Exception as exc:
            from src.config.image_location import ImageLocationUnavailable as _ILU
            from src.config.strings import t as _t
            if isinstance(exc, _ILU): return _fail(_t("settings.images_missing", lang).format(path=exc.path))
            return _fail(r66_t("sensor.bad_file", lang).format(error=exc))
        if hasattr(win, "capture_stop"): win.capture_stop["flag"] = True
        messagebox.showinfo(r66_t("sensor.title", lang), r66_t("sensor.saved", lang), parent=win)
        win.destroy()
        if on_saved is not None: on_saved()
    def _go():
        _acquire_twain() if method_var.get() == "twain" else _start_watch()
    def _cancel():
        if hasattr(win, "capture_stop"): win.capture_stop["flag"] = True
        win.destroy()
    btn_acq = rounded_button(win, text=r66_t("sensor.acquire", lang), bg=th["accent"], fg="white", command=_go)
    btn_acq.pack(pady=4)
    btn_save = rounded_button(win, text=r66_t("sensor.save", lang), bg=th["accent"], fg="white", command=_save, state="disabled")
    btn_save.pack(pady=2)
    rounded_button(win, text=r66_t("sensor.cancel", lang), bg=th["card"], fg=th["text"], command=_cancel).pack(pady=(2, 10))
    win.protocol("WM_DELETE_WINDOW", _cancel)
    return win
