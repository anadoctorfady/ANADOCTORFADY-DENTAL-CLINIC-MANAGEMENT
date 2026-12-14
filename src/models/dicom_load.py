"""Clean-room DICOM file loading (PS3.5 / PS3.6).

Reads a file's bytes, parses meta + dataset via dicom_parse.py, and
validates the tags a 2D slice render needs. Returns (info, pixels) or an
error dict {"ok": False, "kind":..., "message":...}; never raises out
of the public API. pixels is ("raw", bytes) or ("frames", [bytes,...])
for encapsulated data (the basic offset table fragment is dropped)."""
import struct
from pathlib import Path

from src.models.dicom_parse import (_Reader, _ds, _parse_meta,
                                    _read_fragments, _skip, _syntax, _txt, _us)


def _err(kind, message):
    return {"ok": False, "kind": kind, "message": message}


def _load(path):
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        return _err("corrupt", "cannot read file: %s" % exc)
    if len(data) < 132:
        return _err("corrupt", "file too small to be DICOM")
    if data[128:132] == b"DICM":
        pos = 132
    elif data[:4] == struct.pack("<HH", 0x0002, 0x0000):
        pos = 0  # no preamble: meta starts at once
    else:
        return _err("corrupt", "missing DICM prefix - not a DICOM file")
    try:
        ts, pos = _parse_meta(data, pos)
        kind, explicit, endian, unsup = _syntax(ts)
        if unsup:
            return _err("unsupported", unsup)
        r = _Reader(data, pos, explicit, endian)
        tags, pixels = {}, None
        while True:
            el = r.element()
            if el is None:
                break
            g, e, _vr, val, ln = el
            if (g, e) == (0x7FE0, 0x0010):
                pixels = ("frames", _read_fragments(r)[1:]) if val is None else ("raw", val)
                break
            if val is None:
                _skip(r, (0xFFFE, 0xE0DD))
            else:
                tags[(g, e)] = val
    except (ValueError, struct.error, IndexError, UnicodeDecodeError) as exc:
        return _err("corrupt", "cannot parse DICOM: %s" % exc)
    u = lambda key, default=0: _us(tags.get(key), endian, default)
    f = lambda key, default=None: _ds(tags.get(key), default)
    info = {"rows": u((0x0028, 0x0010)), "columns": u((0x0028, 0x0011)),
            "modality": _txt(tags.get((0x0008, 0x0060))),
            "transfer_syntax": ts, "transfer_syntax_uid": ts,
            "bits_allocated": u((0x0028, 0x0100), 8),
            "bits_stored": u((0x0028, 0x0101)),
            "high_bit": u((0x0028, 0x0102)),
            "pixel_representation": u((0x0028, 0x0103)),
            "samples_per_pixel": u((0x0028, 0x0002), 1),
            "photometric": _txt(tags.get((0x0028, 0x0004))) or "MONOCHROME2",
            "rescale_slope": f((0x0028, 0x1053), 1.0),
            "rescale_intercept": f((0x0028, 0x1052), 0.0),
            "window_center": f((0x0028, 0x1050)),
            "window_width": f((0x0028, 0x1051)),
            "frames": _txt(tags.get((0x0028, 0x0008))) or "1",
            "kind": kind}
    if not info["rows"] or not info["columns"]:
        return _err("corrupt", "DICOM is missing Rows / Columns")
    if pixels is None:
        return _err("no-pixels", "DICOM has no pixel data")
    if info["samples_per_pixel"] != 1:
        return _err("unsupported", "colour DICOM (SamplesPerPixel %d) is not supported - open externally" % info["samples_per_pixel"])
    if info["bits_allocated"] not in (8, 16):
        return _err("unsupported", "BitsAllocated %d is not supported - open externally" % info["bits_allocated"])
    if not info["bits_stored"]:
        info["bits_stored"] = info["bits_allocated"]
    if not info["high_bit"]:
        info["high_bit"] = info["bits_stored"] - 1
    if pixels[0] == "raw":
        need = info["rows"] * info["columns"] * (info["bits_allocated"] // 8)
        if len(pixels[1]) < need:
            return _err("corrupt", "pixel data is truncated")
    elif not pixels[1]:
        return _err("no-pixels", "DICOM has no image frames")
    info["window"] = "given" if info["window_center"] is not None and info["window_width"] else "auto"
    return info, pixels


def probe_dicom(path):
    """Header-only check: {"ok": True, "info": {...}} or an error dict.
    No pixel decoding, so it is cheap enough for preview_available."""
    res = _load(path)
    if isinstance(res, dict):
        return res
    info, _pixels = res
    return {"ok": True, "info": info}
