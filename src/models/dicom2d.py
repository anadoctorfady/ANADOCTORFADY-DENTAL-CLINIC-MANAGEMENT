"""Dependency-free DICOM 2D slice reader (clean-room, PS3.5/PS3.6 only).
Renders one slice to an 8-bit grayscale PIL image with rescale, window /
level and MONOCHROME1 applied. No pydicom needed. Element parsing lives
in dicom_parse.py; this module loads the file, decodes pixels
(uncompressed, RLE lossless, JPEG baseline via Pillow) and renders them.
The public API never raises: bad files return {"ok": False,...}.
JPEG 2000 / JPEG lossless are honestly "unsupported"."""
import io
import struct

from PIL import Image

from src.models.dicom_load import _err, _load, probe_dicom
from src.models.dicom_parse import TS_EXPLICIT_BE

__all__ = ["probe_dicom", "read_dicom_slice"]


def _packbits(data):
    """One DICOM RLE segment: PackBits-style runs (128 = no-op)."""
    out, i, n = bytearray(), 0, len(data)
    while i < n:
        b = data[i]
        i += 1
        if b <= 127:
            out += data[i:i + b + 1]
            i += b + 1
        elif b >= 129:
            if i < n:
                out += bytes([data[i]]) * (257 - b)
            i += 1
    return bytes(out)


def _rle_decode(frame, count, bits):
    """One RLE frame -> bytes (8-bit) or list of ints (16-bit).
    Segment 0 holds the most significant byte of each pixel."""
    if len(frame) < 8:
        raise ValueError("short RLE frame")
    nseg = struct.unpack_from("<I", frame, 0)[0]
    if nseg < 1 or nseg > 15 or len(frame) < 4 + 4 * nseg:
        raise ValueError("bad RLE header")
    offs = struct.unpack_from("<%dI" % nseg, frame, 4)
    segs = []
    for i, off in enumerate(offs):
        end = offs[i + 1] if i + 1 < nseg else len(frame)
        segs.append(_packbits(frame[off:end]))
    if bits == 8:
        if len(segs[0]) < count:
            raise ValueError("short RLE segment")
        return segs[0][:count]
    if len(segs) < 2 or len(segs[0]) < count or len(segs[1]) < count:
        raise ValueError("short RLE segment")
    return [segs[0][i] << 8 | segs[1][i] for i in range(count)]


def _decode_raw(raw, count, bits, endian, signed, stored, high):
    """Uncompressed pixels -> bytes (8-bit) or list of ints (16-bit),
    honouring BitsStored / HighBit / PixelRepresentation."""
    if bits == 8:
        return raw[:count]
    vals = struct.unpack(endian + "%dH" % count, raw[:2 * count])
    shift = max(0, high - stored + 1)
    mask = (1 << stored) - 1
    top = 1 << (stored - 1)

    def conv(v):
        s = (v >> shift) & mask if shift else v & mask
        return s - (1 << stored) if signed and s >= top else s

    return [conv(v) for v in vals]


def _render(values, rows, cols, stored, signed, slope, intercept,
            center, width, mono1):
    """Stored pixel values -> 8-bit grayscale PIL image (window applied).
    Without a stored window, the window spans the data's own range."""
    smin = -(1 << (stored - 1)) if signed else 0
    smax = (1 << (stored - 1)) - 1 if signed else (1 << stored) - 1
    dmin, dmax = min(values), max(values)
    if center is None or not width:
        lo = dmin * slope + intercept
        hi = dmax * slope + intercept
        if lo > hi:
            lo, hi = hi, lo
        center, width = (lo + hi) / 2, (hi - lo) or 1.0
    lo = center - width / 2
    span = width or 1.0
    lut = [min(255, max(0, int((s * slope + intercept - lo) / span * 255 + 0.5)))
           for s in range(smin, smax + 1)]
    if mono1:
        lut = [255 - x for x in lut]
    if isinstance(values, (bytes, bytearray)):
        out = bytes(values).translate(bytes(lut))
    else:
        out = bytes(lut[v - smin] for v in values)
    return Image.frombytes("L", (cols, rows), out)


def read_dicom_slice(path):
    """Render one 2D slice: {"ok": True, "image": PIL.Image, "info": {...}}
    or {"ok": False, "kind": "unsupported"|"corrupt"|"no-pixels",
    "message":...}. First frame only for multi-frame files. Never raises."""
    res = _load(path)
    if isinstance(res, dict):
        return res
    info, pixels = res
    rows, cols = info["rows"], info["columns"]
    count = rows * cols
    signed = info["pixel_representation"] == 1
    try:
        if info["kind"] == "raw":
            endian = ">" if info["transfer_syntax"] == TS_EXPLICIT_BE else "<"
            values = _decode_raw(pixels[1], count, info["bits_allocated"],
                                 endian, signed, info["bits_stored"],
                                 info["high_bit"])
        elif info["kind"] == "rle":
            values = _rle_decode(pixels[1][0], count, info["bits_allocated"])
        else:  # jpeg baseline: Pillow decodes the frame, then window it
            with Image.open(io.BytesIO(pixels[1][0])) as im:
                values = im.convert("L").tobytes()
            info["bits_allocated"] = 8
            info["bits_stored"] = 8
            info["high_bit"] = 7
            signed = False
    except Exception as exc:  # bad pixels, bad JPEG frame, truncated data
        return _err("corrupt", "cannot decode DICOM pixels: %s" % exc)
    try:
        image = _render(values, rows, cols, info["bits_stored"], signed,
                        info["rescale_slope"], info["rescale_intercept"],
                        info["window_center"], info["window_width"],
                        info["photometric"] == "MONOCHROME1")
    except Exception as exc:
        return _err("corrupt", "cannot render DICOM slice: %s" % exc)
    return {"ok": True, "image": image, "info": info}
