"""print-header images + stretch sizing.

Three header images share one storage pattern (the round-30
centre-logo pattern): the setting holds the stored filename and
the bytes live in DATA_DIR under a fixed name, so the full
backup/restore header-image globs carry them like the logo.
  logo centre_logo (existing, )
  syndicate syndicate_header_image (ترويسة وصفة النقابة)
  cert_image certificates_image (name/specialty/certificates)
New settings start EMPTY: no image, no stretch, so the header is
identical to until the user adds something.

Stretch: header_<kind>_width_mm / _height_mm, empty = automatic
(aspect-fit default box, old behaviour); width alone stretches
across the top keeping aspect; width+height is exact. Values
clamp to the 186mm text width / 80mm height: never clipped.
"""
import shutil
from pathlib import Path

from src.config.settings import DATA_DIR

KINDS = {  # kind -> (setting key, stored file stem)
    "logo": ("centre_logo", "centre_logo"),
    "syndicate": ("syndicate_header_image", "syndicate_header"),
    "cert_image": ("certificates_image", "certificates_image"),
}
ALLOWED_EXTS = {".png", ".jpg", ".jpeg"}
HALIGN = {"left": "LEFT", "center": "CENTER", "right": "RIGHT"}
# Automatic boxes (mm); logo keeps centre_logo.LOGO_SIZES_MM.
DEFAULT_BOX_MM = {"syndicate": (150.0, 35.0),
                  "cert_image": (90.0, 45.0)}
MIN_W_MM, MAX_W_MM = 10.0, 186.0  # A4 text width (12mm margins)
MIN_H_MM, MAX_H_MM = 5.0, 80.0
TEXT_W_MM = 186.0


def _get(key, default=""):
    from src.models.database import get_setting
    return get_setting(key, default)


def _set(key, value):
    from src.models.database import set_setting
    set_setting(key, value)


def get_image_path(kind):
    """Stored image path for `kind`, or None (unset/missing)."""
    name = str(_get(KINDS[kind][0], "") or "").strip()
    if not name:
        return None
    p = DATA_DIR / name
    return p if p.is_file() else None


def set_image(kind, source_path):
    """Validate + copy into DATA_DIR as <stem>.<ext> (round-30
    rules: invalid file stores NOTHING, raises ValueError)."""
    key, stem = KINDS[kind]
    src = Path(source_path)
    ext = src.suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise ValueError(
            "unsupported header image extension: %s" % (ext or "(none)"))
    from PIL import Image
    try:
        with Image.open(src) as im:
            im.verify()
    except Exception as e:
        raise ValueError("invalid header image: %s" % e) from e
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for old_ext in ALLOWED_EXTS:
        old = DATA_DIR / ("%s%s" % (stem, old_ext))
        if old_ext != ext and old.exists():
            try:
                old.unlink()
            except OSError:
                pass
    stored = "%s%s" % (stem, ext)
    shutil.copy2(src, DATA_DIR / stored)
    _set(key, stored)
    return stored


def clear_image(kind):
    """Remove the stored file (any extension) + the setting."""
    key, stem = KINDS[kind]
    name = str(_get(key, "") or "").strip()
    candidates = {DATA_DIR / name} if name else set()
    candidates |= {DATA_DIR / ("%s%s" % (stem, e))
                   for e in ALLOWED_EXTS}
    for p in candidates:
        try:
            if p.is_file():
                p.unlink()
        except OSError:
            pass
    _set(key, "")


def clamp_width(value):
    """Width mm clamped to the page, None when unset/invalid."""
    return _clamp(value, MIN_W_MM, MAX_W_MM)


def clamp_height(value):
    """Height mm clamped to the sane range, None when unset."""
    return _clamp(value, MIN_H_MM, MAX_H_MM)


def _clamp(value, lo, hi):
    try:
        v = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    return min(hi, max(lo, v))


def stretch_mm(kind):
    """(width_mm, height_mm) user stretch; each None = automatic."""
    return (clamp_width(_get("header_%s_width_mm" % kind, "")),
            clamp_height(_get("header_%s_height_mm" % kind, "")))


def image_size_mm(kind, px_w, px_h, default_box):
    """Printed (width, height) mm: no stretch aspect-fits the
    default box (old behaviour); width+height exact; one side
    set keeps aspect, capped inside the page, unclipped."""
    w, h = stretch_mm(kind)
    if w is not None and h is not None:
        return (w, h)
    if w is not None:
        return (w, min(MAX_H_MM, max(MIN_H_MM, w * px_h / px_w)))
    if h is not None:
        return (min(MAX_W_MM, max(MIN_W_MM, h * px_w / px_h)), h)
    scale = min(default_box[0] / px_w, default_box[1] / px_h)
    return (px_w * scale, px_h * scale)


def image_flowable(kind, position="center", default_box=None):
    """ReportLab Image at the kind's size/position, or None."""
    path = get_image_path(kind)
    if path is None:
        return None
    box = default_box or DEFAULT_BOX_MM.get(kind, (38.0, 22.0))
    try:
        from PIL import Image as PILImage
        with PILImage.open(path) as im:
            px_w, px_h = im.size
        if px_w <= 0 or px_h <= 0:
            return None
        from reportlab.lib.units import mm
        from reportlab.platypus import Image as RLImage
        w_mm, h_mm = image_size_mm(kind, px_w, px_h, box)
        flow = RLImage(str(path), width=w_mm * mm, height=h_mm * mm)
        flow.hAlign = HALIGN.get(position, "CENTER")
        return flow
    except Exception:
        return None


def image_header_flowables(kind, position="center",
                           default_box=None):
    """[image, small spacer] when set, else [] (no gap)."""
    flow = image_flowable(kind, position, default_box)
    if flow is None:
        return []
    from reportlab.lib.units import mm
    from reportlab.platypus import Spacer
    return [flow, Spacer(1, 2 * mm)]


def preview_size_px(kind, px_w, px_h, default_px, cell_w_px,
                    stretch=None):
    """Settings-preview (w, h) px: never wider than its cell, so
    the preview never clips even at maximum stretch. No stretch
    keeps the old thumbnail box; stretch scales mm at the preview
    box's 680px-per-186mm page scale, then fits the cell.
    `stretch` (w_mm, h_mm) overrides the saved settings so the
    live preview follows unsaved edits."""
    w_mm, h_mm = stretch if stretch is not None else stretch_mm(kind)
    w_mm, h_mm = clamp_width(w_mm), clamp_height(h_mm)
    if w_mm is None and h_mm is None:
        scale = min(default_px[0] / px_w, default_px[1] / px_h)
        w, h = px_w * scale, px_h * scale
    else:
        if w_mm is not None and h_mm is None:
            h_mm = min(MAX_H_MM, max(MIN_H_MM, w_mm * px_h / px_w))
        elif h_mm is not None and w_mm is None:
            w_mm = min(MAX_W_MM, max(MIN_W_MM, h_mm * px_w / px_h))
        w, h = w_mm * 680.0 / TEXT_W_MM, h_mm * 680.0 / TEXT_W_MM
    if w > cell_w_px:
        h = h * cell_w_px / w
        w = float(cell_w_px)
    return (max(1, int(round(w))), max(1, int(round(h))))
