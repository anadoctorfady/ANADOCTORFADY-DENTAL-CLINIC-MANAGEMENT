"""Clean-room DICOM element parser (PS3.5 data elements, PS3.6 tags).

No third-party DICOM code, no pydicom. Reads the file meta (group 0002,
always explicit VR little endian) and dataset elements (implicit /
explicit VR, little / big endian), including sequences and encapsulated
(encapsulated = fragmented) pixel data. File loading and rendering live
in dicom2d.py. Never raises out of the helpers used by dicom2d."""
import struct

TS_IMPLICIT_LE = "1.2.840.10008.1.2"
TS_EXPLICIT_LE = "1.2.840.10008.1.2.1"
TS_EXPLICIT_BE = "1.2.840.10008.1.2.2"
TS_RLE = "1.2.840.10008.1.2.5"
TS_JPEG_BASELINE = "1.2.840.10008.1.2.4.50"
_TS_RAW = {TS_IMPLICIT_LE, TS_EXPLICIT_LE, TS_EXPLICIT_BE}
_TS_JPEG2000 = {"1.2.840.10008.1.2.4.90", "1.2.840.10008.1.2.4.91",
                "1.2.840.10008.1.2.4.92", "1.2.840.10008.1.2.4.93"}
_TS_JPEG_LOSSLESS = {"1.2.840.10008.1.2.4.57", "1.2.840.10008.1.2.4.70"}
_LONG_VRS = {"OB", "OW", "OF", "SQ", "UC", "UR", "UT", "UN"}


class _Reader:
    """Sequential DICOM element reader over bytes."""

    def __init__(self, data, pos, explicit, endian):
        self.d = data
        self.pos = pos
        self.explicit = explicit
        self.e = endian

    def _u16(self):
        v = struct.unpack_from(self.e + "H", self.d, self.pos)[0]
        self.pos += 2
        return v

    def _u32(self):
        v = struct.unpack_from(self.e + "I", self.d, self.pos)[0]
        self.pos += 4
        return v

    def skip(self, n):
        if self.pos + n > len(self.d):
            raise ValueError("truncated file")
        self.pos += n

    def element(self):
        """-> (group, elem, vr, value|None, length) or None at end of data.
        value is None for undefined-length elements (and item tags)."""
        if self.pos + 8 > len(self.d):
            return None
        g, el = self._u16(), self._u16()
        if g == 0xFFFE:  # item / delimitation tag: 4-byte length follows
            return g, el, "ITEM", None, self._u32()
        if self.explicit:
            vr = self.d[self.pos:self.pos + 2].decode("ascii", "replace")
            self.pos += 2
            if vr in _LONG_VRS:
                self.pos += 2  # reserved bytes
                ln = self._u32()
            else:
                ln = self._u16()
        else:
            vr, ln = "", self._u32()
        if ln == 0xFFFFFFFF:
            return g, el, vr, None, ln
        if self.pos + ln > len(self.d):
            raise ValueError("truncated element")
        val = self.d[self.pos:self.pos + ln]
        self.pos += ln
        return g, el, vr, val, ln


def _skip(r, end):
    """Skip a sequence (or undefined-length item) until its end tag."""
    while True:
        el = r.element()
        if el is None:
            raise ValueError("unterminated sequence")
        g, e, _vr, val, ln = el
        if (g, e) == end:
            return
        if g == 0xFFFE and e == 0xE000:
            if ln == 0xFFFFFFFF:
                _skip(r, (0xFFFE, 0xE00D))
            else:
                r.skip(ln)
        elif val is None:  # undefined-length element (a sequence)
            _skip(r, (0xFFFE, 0xE0DD))


def _read_fragments(r):
    """Fragments of undefined-length (encapsulated) pixel data."""
    frags = []
    while True:
        el = r.element()
        if el is None:
            raise ValueError("truncated pixel data")
        g, e, _vr, _val, ln = el
        if (g, e) == (0xFFFE, 0xE0DD):
            return frags
        if (g, e) != (0xFFFE, 0xE000) or ln == 0xFFFFFFFF:
            raise ValueError("bad encapsulated pixel data")
        if r.pos + ln > len(r.d):
            raise ValueError("truncated fragment")
        frags.append(r.d[r.pos:r.pos + ln])
        r.pos += ln


def _parse_meta(data, pos):
    """File meta (group 0002, always explicit VR LE). -> (ts_uid, data_pos).
    Peeks the group first: a big-endian dataset's first element would
    misread as a huge length under little endian, so it must never be
    parsed as a meta element."""
    r = _Reader(data, pos, True, "<")
    ts = TS_IMPLICIT_LE
    while True:
        if r.pos + 4 > len(data):
            break
        if struct.unpack_from("<H", data, r.pos)[0] != 0x0002:
            break  # first dataset element: leave pos for the dataset parse
        el = r.element()
        if el is None:
            break
        g, e, _vr, val, ln = el
        if val is None:
            _skip(r, (0xFFFE, 0xE0DD))
        elif (g, e) == (0x0002, 0x0010):
            ts = val.decode("ascii", "ignore").strip("\x00 ").strip()
    return ts, r.pos


def _syntax(ts):
    """-> (kind, explicit, endian, unsupported_message)."""
    if ts in _TS_RAW:
        return "raw", ts != TS_IMPLICIT_LE, ">" if ts == TS_EXPLICIT_BE else "<", None
    if ts == TS_RLE:
        return "rle", False, "<", None
    if ts == TS_JPEG_BASELINE:
        return "jpeg", True, "<", None
    if ts in _TS_JPEG2000:
        return None, None, None, "JPEG 2000 is not supported - open externally"
    if ts in _TS_JPEG_LOSSLESS:
        return None, None, None, "JPEG lossless is not supported - open externally"
    if ts.startswith("1.2.840.10008.1.2.4."):
        return None, None, None, "JPEG transfer syntax is not supported - open externally"
    return None, None, None, "transfer syntax %s is not supported - open externally" % ts


def _us(val, endian, default=0):
    if not val or len(val) < 2:
        return default
    return struct.unpack_from(endian + "H", val, 0)[0]


def _ds(val, default=None):
    """Decimal String, first value. NUL padding must be stripped: plain
    strip leaves "\\x00" behind and float then fails."""
    if not val:
        return default
    try:
        return float(val.decode("ascii", "ignore").split("\\")[0].strip("\x00 ").strip())
    except ValueError:
        return default


def _txt(val):
    return val.decode("ascii", "ignore").strip("\x00 ").strip() if val else ""
