"""(B): live X-ray sensor capture - settings + log + classify.

Settings keys (via the existing get_setting/set_setting):
- ``sensor_folder`` (default ``C:\\PatientData`` -- just a string; the
  folder is NEVER created automatically, on any platform)
- ``sensor_format``: 'auto' (default) | 'iosb' | 'image' | 'dicom'
- ``sensor_smoothing``: 0..5 (default 0 = no smoothing)
- ``sensor_orientation_<loc>``: e.g. '1,90' (flip, rotation) for each
  of the 8 mouth locations (quadrant + 'A' teeth 1-3 / 'P' teeth 4-8)

All accessors take optional ``get``/``set_`` callables so tests can
use a dict-backed store instead of the live clinic.db. The watcher
itself lives in sensor_watcher.py; image work in sensor_image.py.
"""
from datetime import datetime
from pathlib import Path

from src.models.sensor_image import LOCATION_KEYS

KEY_FOLDER = "sensor_folder"
KEY_FORMAT = "sensor_format"
KEY_SMOOTHING = "sensor_smoothing"
DEFAULT_FOLDER = r"C:\PatientData"
FORMATS = ("auto", "iosb", "image", "dicom")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff",
              ".tif", ".gif"}
DICOM_EXTS = {".dcm"}
IOSB_EXTS = {".iosb"}
AUTO_WAIT = 6.0


def _settings():
    from src.config.settings import get_setting, set_setting
    return get_setting, set_setting


def _get(get, key, default):
    return (get or _settings()[0])(key, default)


def _set(set_, key, value):
    (set_ or _settings()[1])(key, value)


def get_sensor_folder(get=None):
    return _get(get, KEY_FOLDER, DEFAULT_FOLDER) or DEFAULT_FOLDER


def set_sensor_folder(value, set_=None):
    _set(set_, KEY_FOLDER, str(value or "").strip() or DEFAULT_FOLDER)


def get_capture_format(get=None):
    fmt = (_get(get, KEY_FORMAT, "auto") or "auto").lower()
    return fmt if fmt in FORMATS else "auto"


def set_capture_format(fmt, set_=None):
    fmt = str(fmt or "").lower()
    if fmt not in FORMATS:
        raise ValueError(f"capture format must be one of {FORMATS}")
    _set(set_, KEY_FORMAT, fmt)


def get_smoothing_level(get=None):
    try:
        level = int(_get(get, KEY_SMOOTHING, 0))
    except (TypeError, ValueError):
        return 0
    return level if 0 <= level <= 5 else 0


def set_smoothing_level(level, set_=None):
    if int(level) not in range(6):
        raise ValueError("smoothing level must be 0..5")
    _set(set_, KEY_SMOOTHING, int(level))


def get_orientation(location, get=None):
    from src.models.sensor_image import (orientation_settings_key,
                                         parse_orientation)
    if location not in LOCATION_KEYS:
        raise ValueError(f"location must be one of {LOCATION_KEYS}")
    return parse_orientation(
        _get(get, orientation_settings_key(location), "0,0"))


def set_orientation(location, flip, rotation, set_=None):
    from src.models.sensor_image import (format_orientation,
                                         orientation_settings_key)
    _set(set_, orientation_settings_key(location),
         format_orientation(flip, rotation))


def sensor_log_path():
    """<DATA_DIR>/logs/sensor.log (created on first write).

    There is no existing "Clinic Logs" location in this codebase, so
    ``logs/`` under the app data dir is the sensor log home.
    """
    try:
        from src.config.settings import DATA_DIR
        return Path(DATA_DIR) / "logs" / "sensor.log"
    except Exception:
        import tempfile
        return Path(tempfile.gettempdir()) / "ANADOCTORFADY" / "logs" \
            / "sensor.log"


def log_sensor(message, log_path=None):
    """Append one timestamped line to the sensor log. Never raises."""
    try:
        path = Path(log_path) if log_path else sensor_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().isoformat(timespec="seconds")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {message}\n")
        return True
    except OSError:
        return False


def classify_file(path):
    """'iosb' | 'image' | 'dicom' | 'other', by suffix only."""
    ext = Path(path).suffix.lower()
    if ext in IOSB_EXTS:
        return "iosb"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in DICOM_EXTS:
        return "dicom"
    return "other"
