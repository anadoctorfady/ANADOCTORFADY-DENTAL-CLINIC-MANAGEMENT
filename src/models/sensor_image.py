"""(B): sensor image processing - smoothing + orientation.

Own implementation, Pillow + stdlib only (no numpy: it is not in
requirements.txt). Smoothing is an edge-preserving bilateral-STYLE
filter: a radius-controlled separable box blur is blended back with
the original through an edge mask (FIND_EDGES on the high byte,
inverted), so flat areas are smoothed and edges are kept. It is NOT
a per-pixel bilateral kernel -- that is too slow in pure Python at
sensor resolution -- but it is edge-preserving in the same sense:
pixels on a detected edge keep (nearly) their original value.

Orientation is applied exactly as specified: horizontal flip FIRST,
then clockwise rotation in 90-degree steps, stored per mouth
location. There are 8 locations, keyed by quadrant plus 'A' for
teeth 1-3 or 'P' for teeth 4-8 (e.g. '1P').
"""
import array

from PIL import Image, ImageFilter, ImageOps

LOCATION_KEYS = ("1A", "1P", "2A", "2P", "3A", "3P", "4A", "4P")
ROTATIONS = (0, 90, 180, 270)
SMOOTH_LEVELS = (0, 1, 2, 3, 4, 5)


def orientation_settings_key(location):
    """Settings key holding one location's orientation, e.g. '1P'."""
    if location not in LOCATION_KEYS:
        raise ValueError(f"location must be one of {LOCATION_KEYS}")
    return f"sensor_orientation_{location}"


def format_orientation(flip, rotation):
    """Encode orientation as the stored string, e.g. '1,90'."""
    if rotation not in ROTATIONS:
        raise ValueError(f"rotation must be one of {ROTATIONS}")
    return f"{1 if flip else 0},{rotation}"


def parse_orientation(value):
    """Decode a stored orientation string -> (flip: bool, rotation: int).

    Anything unparseable falls back to (False, 0) instead of raising,
    so one bad settings value can never block a capture.
    """
    try:
        flip_s, rot_s = str(value).split(",", 1)
        rotation = int(rot_s)
        if rotation not in ROTATIONS:
            return False, 0
        return flip_s.strip() == "1", rotation
    except Exception:
        return False, 0


def apply_orientation(image, flip=False, rotation=0):
    """Flip horizontally first, then rotate clockwise by 0/90/180/270."""
    if rotation not in ROTATIONS:
        raise ValueError(f"rotation must be one of {ROTATIONS}")
    out = image
    if flip:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    if rotation == 90:
        out = out.rotate(-90, expand=True)
    elif rotation == 180:
        out = out.rotate(180, expand=True)
    elif rotation == 270:
        out = out.rotate(-270, expand=True)
    return out


def _box_blur(values, width, height, radius, typecode):
    """Separable box blur (radius in pixels) over a flat pixel array.

    Two O(n) running-sum passes (horizontal, then vertical) with
    edge replication, so a 1-megapixel sensor image costs ~1 s in
    pure Python instead of minutes for a per-pixel kernel. Returns a
    new array of the same typecode; radius 0 returns a copy.
    """
    if radius <= 0:
        return array.array(typecode, values)
    size = width * height
    tmp = array.array(typecode, bytes(2 * size) if typecode == "H"
                      else bytes(size))
    out = array.array(typecode, bytes(2 * size) if typecode == "H"
                      else bytes(size))
    span = 2 * radius + 1
    for y in range(height):
        row = y * width
        total = 0
        for x in range(-radius, radius + 1):
            total += values[row + min(max(x, 0), width - 1)]
        for x in range(width):
            tmp[row + x] = total // span
            total += (values[row + min(x + radius + 1, width - 1)]
                      - values[row + max(x - radius, 0)])
    for x in range(width):
        total = 0
        for y in range(-radius, radius + 1):
            total += tmp[min(max(y, 0), height - 1) * width + x]
        for y in range(height):
            out[y * width + x] = total // span
            total += (tmp[min(y + radius + 1, height - 1) * width + x]
                      - tmp[max(y - radius, 0) * width + x])
    return out


def _edge_mask(image):
    """'L' mask: 255 where the image is flat (blur freely), 0 on edges.

    Edges are detected on the high byte only (for 16-bit images the
    low byte is mostly noise), with Pillow's C-speed FIND_EDGES.
    """
    if image.mode in ("I;16", "I"):
        hi = Image.frombytes("L", image.size, image.tobytes()[1::2])
    else:
        hi = image
    edges = hi.filter(ImageFilter.FIND_EDGES)
    return ImageOps.invert(edges)


def smooth_image(image, level):
    """Edge-preserving smoothing, level 0-5 (0 = identity, no change).

    Levels 1-5 blur with radius == level, blended through the edge
    mask. Works on modes 'I;16', 'I' (16-bit) and 'L' (8-bit); any
    other mode is returned unchanged (colour images get orientation
    only -- the UI layer decides that, this function never guesses).
    """
    if level not in SMOOTH_LEVELS:
        raise ValueError(f"smoothing level must be 0..5, got {level!r}")
    if level == 0:
        return image.copy()
    if image.mode in ("I;16", "I"):
        # Normalise "I" (32-bit) to "I;16" first: values are preserved
        # and "I" tobytes is 4 bytes/pixel, which the code below
        # (2 bytes/pixel, high byte at odd offsets) must not see.
        img16 = image if image.mode == "I;16" else image.convert("I;16")
        typecode, raw = "H", img16.tobytes()
        values = array.array("H")
        values.frombytes(raw)
        blurred = _box_blur(values, img16.width, img16.height,
                            level, typecode)
        blur_img = Image.frombytes("I;16", img16.size, blurred.tobytes())
        return Image.composite(blur_img, img16, _edge_mask(img16))
    if image.mode == "L":
        values = array.array("B", image.tobytes())
        blurred = _box_blur(values, image.width, image.height,
                            level, "B")
        blur_img = Image.frombytes("L", image.size, blurred.tobytes())
        return Image.composite(blur_img, image, _edge_mask(image))
    return image.copy()
