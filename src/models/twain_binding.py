"""(B): minimal ctypes binding to DTWAIN32U.DLL (Windows).

Own code -- no vendored binding file. Function names, signatures
and constants were verified from DTWAIN's official online help and
from ``dtwain.h`` (via the GitHub connector): DTWAIN is StdCall, so
this uses ``ctypes.WinDLL``; source enumeration is
DTWAIN_EnumSources(&array) with the array starting NULL (verified
from the BasicTwainInfo sample), names come from
DTWAIN_GetSourceProductName, selection is DTWAIN_SelectSource
(dialog) or DTWAIN_SelectSourceByNameW, acquisition is
DTWAIN_AcquireFileW to PNG. Verified constants: PNG file type 1000;
flags USENATIVE=1, USENAME=16; pixel type default=1000. The binding
is UNPROVEN against a real DLL/driver -- no Windows hardware here
-- and is only ever constructed on Windows (importing this module
on Linux is safe; ``ctypes`` is imported inside __init__).

Binding interface (also implemented by the test fake):
initialize/destroy/is_twain_available/list_sources/
select_source(name|None) -> (handle, name|None)/
acquire_file(handle, path, show_ui)/last_error.
"""
from src.models.twain_capture import TwainError

DTWAIN_PNG = 1000
DTWAIN_FILE_FLAGS = 1 | 16  # DTWAIN_USENATIVE | DTWAIN_USENAME
DTWAIN_PT_DEFAULT = 1000


class DtwainBinding:
    """Thin ctypes wrapper around DTWAIN32U.DLL (StdCall, Unicode)."""

    def __init__(self, dll_path):
        import ctypes
        self._ct = ctypes
        try:
            self._dll = ctypes.WinDLL(str(dll_path))
        except OSError as exc:
            raise TwainError("dll_load_failed",
                             f"cannot load {dll_path}: {exc}")
        self._setup()

    def _fn(self, *names):
        for name in names:
            func = getattr(self._dll, name, None)
            if func is not None:
                return func
        raise TwainError("missing_export",
                         f"DTWAIN DLL has none of {names}")

    def _setup(self):
        ct = self._ct
        self._is_available = self._fn("DTWAIN_IsTwainAvailable")
        self._is_available.restype = ct.c_int
        self._is_available.argtypes = []
        self._init = self._fn("DTWAIN_SysInitialize")
        self._init.restype = ct.c_int
        self._init.argtypes = []
        self._destroy = self._fn("DTWAIN_SysDestroy")
        self._destroy.restype = ct.c_int
        self._destroy.argtypes = []
        self._last_error = self._fn("DTWAIN_GetLastError")
        self._last_error.restype = ct.c_long
        self._last_error.argtypes = []
        self._enum = self._fn("DTWAIN_EnumSources")
        self._enum.restype = ct.c_int
        self._enum.argtypes = [ct.POINTER(ct.c_void_p)]
        self._count = self._fn("DTWAIN_ArrayGetCount")
        self._count.restype = ct.c_long
        self._count.argtypes = [ct.c_void_p]
        self._get_at = self._fn("DTWAIN_ArrayGetAtSource")
        self._get_at.restype = ct.c_int
        self._get_at.argtypes = [ct.c_void_p, ct.c_long,
                                 ct.POINTER(ct.c_void_p)]
        self._array_destroy = self._fn("DTWAIN_ArrayDestroy")
        self._array_destroy.restype = ct.c_int
        self._array_destroy.argtypes = [ct.c_void_p]
        self._product_name = self._fn("DTWAIN_GetSourceProductNameW",
                                      "DTWAIN_GetSourceProductName")
        self._product_name.restype = ct.c_int
        self._product_name.argtypes = [ct.c_void_p, ct.c_void_p,
                                       ct.c_long]
        self._select = self._fn("DTWAIN_SelectSource")
        self._select.restype = ct.c_void_p
        self._select.argtypes = []
        self._select_by_name = self._fn("DTWAIN_SelectSourceByNameW",
                                        "DTWAIN_SelectSourceByName")
        self._select_by_name.restype = ct.c_void_p
        self._select_by_name.argtypes = [ct.c_wchar_p]
        self._acquire = self._fn("DTWAIN_AcquireFileW",
                                 "DTWAIN_AcquireFile")
        self._acquire.restype = ct.c_int
        self._acquire.argtypes = [ct.c_void_p, ct.c_wchar_p, ct.c_long,
                                  ct.c_long, ct.c_long, ct.c_long,
                                  ct.c_int, ct.c_int,
                                  ct.POINTER(ct.c_long)]

    def is_twain_available(self):
        return bool(self._is_available())

    def initialize(self):
        return bool(self._init())

    def destroy(self):
        try:
            self._destroy()
        except Exception:
            pass

    def last_error(self):
        try:
            return int(self._last_error())
        except Exception:
            return 0

    def _source_name(self, handle):
        buf = self._ct.create_unicode_buffer(512)
        if not self._product_name(handle, buf, 512):
            return None
        return buf.value or None

    def list_sources(self):
        arr = self._ct.c_void_p()
        if not self._enum(self._ct.byref(arr)):
            raise TwainError("enum_failed",
                             "DTWAIN_EnumSources failed, error "
                             f"{self.last_error()}")
        try:
            names = []
            for i in range(int(self._count(arr))):
                handle = self._ct.c_void_p()
                if not self._get_at(arr, i, self._ct.byref(handle)):
                    continue
                name = self._source_name(handle.value)
                if name:
                    names.append(name)
            return names
        finally:
            self._array_destroy(arr)

    def select_source(self, name=None):
        if name:
            handle = self._select_by_name(name)
        else:
            handle = self._select()  # DSM "Select Source" dialog
        if not handle:
            return None, None
        return handle, self._source_name(handle) or name

    def acquire_file(self, handle, path, show_ui=False):
        status = self._ct.c_long(0)
        ok = self._acquire(handle, str(path), DTWAIN_PNG,
                           DTWAIN_FILE_FLAGS, DTWAIN_PT_DEFAULT, 1,
                           1 if show_ui else 0, 1,
                           self._ct.byref(status))
        return bool(ok)
