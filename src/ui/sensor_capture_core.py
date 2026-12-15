"""(C): sensor capture helpers -- no Tkinter here.

FDI tooth -> mouth location, smoothing + orientation, and the
save flow (write into the patient's scans folder + register_scan).
The dialog lives in sensor_capture_ui.py; this module is what the
tests exercise headlessly. <200 lines."""
from datetime import datetime
from pathlib import Path

from src.config.strings_r66 import r66_t
from src.models.database import get_connection
from src.models.scans import ensure_tables, register_scan
from src.models import image_dedupe
from src.models.sensor_image import apply_orientation, smooth_image
from src.ui.settings_storage_ui import resolve_scans_dir

# FDI numbers: permanent upper 18..11 | 21..28, lower 48..41 | 31..38;
# deciduous upper 55..51 | 61..65, lower 85..81 | 71..75.
TEETH = ([f"1{n}" for n in range(8, 0, -1)] + [f"2{n}" for n in range(1, 9)]
         + [f"4{n}" for n in range(8, 0, -1)] + [f"3{n}" for n in range(1, 9)]
         + [f"5{n}" for n in range(5, 0, -1)] + [f"6{n}" for n in range(1, 6)]
         + [f"8{n}" for n in range(5, 0, -1)] + [f"7{n}" for n in range(1, 6)])
_QUAD = {"1": "1", "2": "2", "3": "3", "4": "4",
         "5": "1", "6": "2", "7": "3", "8": "4"}


def location_for_tooth(tooth):
    """FDI tooth number -> mouth location, e.g. 11->"1A", 14->"1P",
    51->"1A", 55->"1P", 85->"4P". Raises ValueError for anything else."""
    s = str(tooth).strip()
    if len(s) != 2 or s[0] not in _QUAD or not s[1].isdigit() \
            or int(s[1]) not in range(1, 9):
        raise ValueError(f"not an FDI tooth number: {tooth!r}")
    return _QUAD[s[0]] + ("A" if int(s[1]) <= 3 else "P")


def process_image(image, tooth, level, flip=False, rotation=0):
    """Smoothing (level 0-5) then orientation for the tooth's location.
    Returns a new image; never mutates the input."""
    location_for_tooth(tooth)  # validates the tooth number
    return apply_orientation(smooth_image(image, level), flip, rotation)


def save_captured(patient_id, image=None, data=None, kind="image",
                  tooth=None, current_user="", lang="en", dest_dir=None,
                  conn=None):
    """Write a captured image (PIL) or DICOM bytes into the patient's
    scans folder and register it. Returns the saved path (str).
    `conn`/`dest_dir` are injectable so tests use a temp DB/folder;
    otherwise the live scans folder + get_connection are used."""
    if image is None and data is None:
        raise ValueError("nothing to save")
    if kind == "dicom":
        suffix, scan_type = ".dcm", "cbct"
    else:
        suffix, scan_type = ".png", "image2d"
    if dest_dir:
        dest = Path(dest_dir)
    else:  # R78C: chosen folder; missing disk raises, no recreate
        from src.config import image_location as il
        dest = il.require_available()["scans"] / str(patient_id)
    dest.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"sensor_tooth{tooth}_{stamp}" if tooth else f"sensor_{stamp}"
    target, n = dest / f"{base}{suffix}", 1
    while target.exists():
        target = dest / f"{base}_{n}{suffix}"
        n += 1
    if kind == "dicom" or image is None:
        payload = data
    else:
        import io
        buf = io.BytesIO(); image.save(buf, format="PNG")
        payload = buf.getvalue()
    own_conn = conn is None
    conn = conn or get_connection()
    ensure_tables(conn)
    if image_dedupe.is_duplicate(conn, patient_id, data=payload):
        if own_conn:
            conn.close()
        return ""  # same content already stored for this patient
    target.write_bytes(payload)
    try:
        desc = r66_t("sensor.tooth_desc", lang).format(tooth=tooth) if tooth else ""
        register_scan(conn, patient_id, scan_type, str(target), desc,
                      current_user or "")
    finally:
        if own_conn:
            conn.close()
    return str(target)
