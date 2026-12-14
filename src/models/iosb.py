"""(B): live X-ray sensor capture -.iosb decode (model layer).

CLEAN-ROOM NOTE: written from the factual format description only
(width/height float32 at 0x2C/0x30, plane size uint32 at 0x94,
processed 16-bit little-endian pixels from 0x98, raw plane + trailing
metadata ignored). No code was copied, translated or adapted from any
other application, and no third-party DLL is used: decompression goes
through the public ``zstandard`` PyPI package, imported lazily inside
func:`decompress_iosb` so the app still starts when it is missing.

The sensor app may move/delete the file within seconds, so callers
should snapshot the file bytes into memory first (see
func:`decompress_iosb_file`, which reads the whole file at once) and
only then decompress. Every function here returns a structured dict
(``{"ok": True,...}`` / ``{"ok": False, "code":..., "error":...}``)
and never raises on bad input.
"""
import array
import math
import struct
import sys
from pathlib import Path

from PIL import Image

HEADER_SIZE = 0x98
OFF_WIDTH = 0x2C
OFF_HEIGHT = 0x30
OFF_PLANE = 0x94
MAX_DIMENSION = 10000
# A decompressed.iosb holds a header + processed plane + raw plane +
# trailing metadata; even a 10000x10000 sensor stays under this cap.
MAX_DECOMPRESSED = 512 * 1024 * 1024


class IosbError(Exception):
    """Raised only by the ``*_or_raise`` helpers; the dict API never raises."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _err(code, message):
    return {"ok": False, "code": code, "error": message}


def parse_iosb(raw):
    """Parse DECOMPRESSED.iosb bytes -> 16-bit grayscale PIL image.

    Returns ``{"ok": True, "image": Image("I;16"), "width": w,
    "height": h, "plane_size": n, "min": lo, "max": hi}`` or a
    structured error dict. ``image`` is mode ``'I;16'``; note Pillow
    re-reads a saved 16-bit PNG as mode ``'I'`` with identical values.
    """
    try:
        if not isinstance(raw, (bytes, bytearray)):
            return _err("not_bytes", "decompressed .iosb must be bytes")
        if len(raw) < HEADER_SIZE:
            return _err("too_short",
                        f"decompressed data is {len(raw)} bytes, "
                        f"shorter than the {HEADER_SIZE}-byte header")
        width_f = struct.unpack_from("<f", raw, OFF_WIDTH)[0]
        height_f = struct.unpack_from("<f", raw, OFF_HEIGHT)[0]
        if not (math.isfinite(width_f) and math.isfinite(height_f)):
            return _err("bad_dimensions", "width/height are not finite")
        if width_f != int(width_f) or height_f != int(height_f):
            return _err("bad_dimensions",
                        "width/height must be whole numbers")
        width, height = int(width_f), int(height_f)
        if not (1 <= width <= MAX_DIMENSION
                and 1 <= height <= MAX_DIMENSION):
            return _err("bad_dimensions",
                        f"dimensions {width}x{height} out of range "
                        f"1..{MAX_DIMENSION}")
        plane_size = struct.unpack_from("<I", raw, OFF_PLANE)[0]
        expected = width * height * 2
        if plane_size != expected:
            return _err("plane_size_mismatch",
                        f"plane size {plane_size} != "
                        f"width*height*2 ({expected})")
        if len(raw) < HEADER_SIZE + plane_size:
            return _err("truncated_pixels",
                        "decompressed data ends inside the pixel plane")
        pixels = array.array("H")
        pixels.frombytes(bytes(raw[HEADER_SIZE:HEADER_SIZE + plane_size]))
        if sys.byteorder == "big":
            pixels.byteswap()
        image = Image.frombytes("I;16", (width, height), pixels.tobytes())
        return {"ok": True, "image": image, "width": width,
                "height": height, "plane_size": plane_size,
                "min": min(pixels) if pixels else 0,
                "max": max(pixels) if pixels else 0}
    except Exception as exc:  # never crash on bad input
        return _err("parse_failed", f"{type(exc).__name__}: {exc}")


def decompress_iosb(data):
    """Decompress zstd-compressed.iosb bytes, then parse them.

    Same dict shape as:func:`parse_iosb`. ``"zstandard_missing"``
    when the optional ``zstandard`` package is not installed;
    ``"decompress_failed"`` for corrupt/truncated zstd input.
    """
    try:
        import zstandard
    except Exception:
        return _err("zstandard_missing",
                    "the 'zstandard' package is not installed; "
                    "add it to requirements and reinstall")
    try:
        raw = zstandard.ZstdDecompressor().decompress(
            data, max_output_size=MAX_DECOMPRESSED)
    except Exception as exc:
        return _err("decompress_failed", f"{type(exc).__name__}: {exc}")
    result = parse_iosb(raw)
    result["decompressed_bytes"] = len(raw)
    return result


def decompress_iosb_file(path):
    """Snapshot a.iosb file into memory, then decompress + parse it.

    The whole file is read at once so a later move/delete by the
    sensor app cannot lose the capture. Adds ``"source"`` to the
    result dict; ``"read_failed"`` when the file cannot be read.
    """
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        return _err("read_failed", f"cannot read {path}: {exc}")
    result = decompress_iosb(data)
    result["source"] = str(path)
    return result


def write_iosb_png(image, path):
    """Write a 16-bit grayscale PIL image as PNG. Returns a result dict."""
    try:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, format="PNG")
        return {"ok": True, "path": str(target),
                "bytes": target.stat().st_size}
    except Exception as exc:
        return _err("write_failed", f"{type(exc).__name__}: {exc}")


def iosb_to_png(data, out_path):
    """One step: decompress.iosb bytes and write the 16-bit PNG.

    Returns the parse result dict plus ``"path"``/``"bytes"`` on
    success; on failure the parse/decompress error dict unchanged.
    """
    result = decompress_iosb(data)
    if not result.get("ok"):
        return result
    saved = write_iosb_png(result["image"], out_path)
    if not saved.get("ok"):
        return saved
    result["path"] = saved["path"]
    result["bytes"] = saved["bytes"]
    return result
