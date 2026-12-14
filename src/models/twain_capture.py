"""(B): TWAIN-direct capture -- PRIMARY capture route.

FLOW ORDER (user-locked): 1) TWAIN-direct (this module),
2) folder-watch on an Ai-Dental Export folder (sensor_watcher.py,
fallback). Ai-Dental keeps captures in its own database; no loose
file appears after an exposure.

Library: DTWAIN 5.10.1 (Dynarithmic, Apache 2.0), 32-bit Unicode
DLL ``DTWAIN32U.DLL`` from github.com/dynarithmic/twain_library/
releases -- pytwain is NOT used (GPLv2 vs the app's Free Use
License). The DLL is NOT vendored yet (see src/models/twain_vendor/
README.md); until placed, Windows calls return ``dll_missing``.
The ctypes binding is twain_binding.py (own code, documented
DTWAIN C API only); UNPROVEN against a real DLL/driver.

Windows-only, lazy, no Tkinter: ``ctypes`` is imported inside the
binding constructor; every public function returns a structured
dict and never raises; importing on Linux is safe (``not_windows``).
One capture = one image; control returns after each image. Tests
inject a fake binding; the real one is built only on Windows.
"""
import sys
import tempfile
from pathlib import Path

from PIL import Image

DTWAIN_VERSION = "5.10.1"
DTWAIN_DLL_32 = "DTWAIN32U.DLL"
DTWAIN_DLL_64 = "DTWAIN64U.DLL"
DTWAIN_SOURCE_URL = "https://github.com/dynarithmic/twain_library"
VENDOR_DIR = Path(__file__).resolve().parent / "twain_vendor"


class TwainError(Exception):
    """Binding error carrying a short machine-readable ``code``."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _err(code, message):
    return {"ok": False, "code": code, "error": message}


def _is_windows():
    return sys.platform == "win32"


def find_dtwain_dll(dll_path=None):
    """Locate DTWAIN32U.DLL: explicit path, then the vendor folder.

    Returns the path string or None (None = "not vendored").
    """
    if dll_path:
        path = Path(dll_path)
        if path.is_file():
            return str(path)
    vendored = VENDOR_DIR / DTWAIN_DLL_32
    if vendored.is_file():
        return str(vendored)
    return None


def _default_binding(dll_path=None):
    from src.models.twain_binding import DtwainBinding
    if not _is_windows():
        raise TwainError("not_windows",
                         "TWAIN capture only runs on Windows")
    found = find_dtwain_dll(dll_path)
    if found:
        return DtwainBinding(found)
    if dll_path:  # explicit path given but the file is not there
        raise TwainError("dll_missing",
                         f"DTWAIN DLL not found: {dll_path}")
    try:  # last resort: a system-wide DTWAIN install (bare name)
        return DtwainBinding(DTWAIN_DLL_32)
    except TwainError:
        raise TwainError(
            "dll_missing",
            f"{DTWAIN_DLL_32} (DTWAIN {DTWAIN_VERSION}) is not "
            f"installed. Place it in {VENDOR_DIR} (see README.md "
            f"there) or install DTWAIN from {DTWAIN_SOURCE_URL}")


def _binding_or_default(dll_path, binding):
    if binding is not None:
        return binding
    return _default_binding(dll_path)


def _run(dll_path, binding, fn):
    """Run fn(active) with an initialized binding; return its dict."""
    if binding is None and not _is_windows():
        return _err("not_windows", "TWAIN capture only runs on Windows")
    try:
        active = _binding_or_default(dll_path, binding)
        if not active.initialize():
            return _err("init_failed",
                        "DTWAIN_SysInitialize failed -- is a TWAIN "
                        "driver installed?")
        try:
            return fn(active)
        finally:
            active.destroy()
    except TwainError as exc:
        return _err(exc.code, str(exc))
    except Exception as exc:
        return _err("twain_failed", f"{type(exc).__name__}: {exc}")


def twain_available(dll_path=None, binding=None):
    """{"ok": True, "available": bool, "dll": str|None, "reason": str}."""
    if binding is None and not _is_windows():
        return {"ok": True, "available": False, "dll": None,
                "reason": "TWAIN capture only runs on Windows"}
    try:
        active = _binding_or_default(dll_path, binding)
        available = bool(active.is_twain_available())
        return {"ok": True, "available": available,
                "dll": find_dtwain_dll(dll_path),
                "reason": "" if available else "no TWAIN driver found"}
    except TwainError as exc:
        return {"ok": True, "available": False,
                "dll": find_dtwain_dll(dll_path), "reason": str(exc)}
    except Exception as exc:
        return {"ok": True, "available": False,
                "dll": find_dtwain_dll(dll_path),
                "reason": f"{type(exc).__name__}: {exc}"}


def list_twain_sources(dll_path=None, binding=None):
    """List installed TWAIN source names (no dialog)."""
    return _run(dll_path, binding,
                lambda a: {"ok": True, "sources": list(a.list_sources())})


def select_twain_source(name=None, dll_path=None, binding=None):
    """Select a source by name, or show the DSM dialog (name=None)."""
    def _select(active):
        handle, selected = active.select_source(name)
        if not handle:
            return _err("no_source",
                        f"no TWAIN source named {name!r}" if name
                        else "no TWAIN source selected")
        return {"ok": True, "source": selected}
    return _run(dll_path, binding, _select)


def acquire_twain_image(source=None, show_ui=False, dll_path=None,
                        binding=None, out_dir=None):
    """Acquire ONE image; returns control after it.

    ``source``: a name, or None for the DSM selection dialog.
    Returns ``{"ok": True, "image", "info"}`` or a structured error
    (``not_windows`` / ``dll_missing`` / ``init_failed`` /
    ``no_source`` / ``acquire_failed`` / ``twain_failed``).
    """
    tmp_path, keep_file = None, bool(out_dir)

    def _acquire(active):
        nonlocal tmp_path
        handle, selected = active.select_source(source)
        if not handle:
            return _err("no_source",
                        f"no TWAIN source named {source!r}" if source
                        else "no TWAIN source selected")
        if out_dir:
            target = Path(out_dir)
            target.mkdir(parents=True, exist_ok=True)
            tmp_path = target / "twain_capture.png"
        else:
            tmp_path = Path(tempfile.mkdtemp(prefix="twain_")) \
                / "capture.png"
        try:
            if not active.acquire_file(handle, str(tmp_path), show_ui):
                return _err("acquire_failed",
                            f"acquire failed, DTWAIN error "
                            f"{active.last_error()}")
            image = Image.open(tmp_path)
            image.load()
            image = image.copy()
            return {"ok": True, "image": image,
                    "info": {"source": selected or source,
                             "width": image.width,
                             "height": image.height,
                             "mode": image.mode,
                             "file": str(tmp_path) if keep_file else None}}
        finally:
            if tmp_path and not keep_file:
                try:
                    tmp_path.unlink()
                    tmp_path.parent.rmdir()
                except OSError:
                    pass

    return _run(dll_path, binding, _acquire)
