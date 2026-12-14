"""Section B: centre logo in the print preview window.

The four PDFs already embed the logo, but every print
preview renders PLAIN TEXT only (print_preview._lines / the
*_preview_lines helpers), so a set logo never showed in the window
the user actually looks at -- his prescription preview showed the
plain centred name/contact lines with no logo, although the logo
was set. preview_logo_label packs one centred logo image above
the preview text when a logo is set, and packs nothing (returning
None) when unset, so the no-logo preview is unchanged.

the syndicate header image and the certificates image
pack the same way, in header order, each at its line position and
stretch size fitted to the window width (never clipped). Returns
the logo label when a logo is set, else the first image label,
else None. <200 lines.
"""
import tkinter as tk

MAX_W, MAX_H = 160, 64  # thumbnail box; aspect preserved
# preview follows the chosen print size/position (px boxes).
_SIZE_PX = {"small": (100, 40), "medium": (MAX_W, MAX_H),
            "large": (220, 88)}
_IMAGE_PX = {"syndicate": (460, 100), "cert_image": (300, 120)}
_ANCHOR = {"left": "w", "center": "center", "right": "e"}
_ORDER = ("syndicate", "logo", "cert_image")


def preview_logo_label(parent):
    """Header image labels packed into `parent` in header order,
    or None when no header image is set / readable. Each
    PhotoImage is kept on its label (lbl.image) so Tk does not
    garbage-collect it; bg matches the preview window."""
    from src.reports.header_images import (
        get_image_path, preview_size_px)
    from src.reports.header_layout import line_position
    from src.reports.print_header import header_logo_size
    labels = {}
    for kind in _ORDER:
        path = get_image_path(kind)
        if path is None:
            continue
        default_px = (_SIZE_PX.get(header_logo_size(),
                                   (MAX_W, MAX_H))
                      if kind == "logo" else _IMAGE_PX[kind])
        try:
            from PIL import Image, ImageTk
            im = Image.open(path)
            # Fit the window: stretched images scale down to the
            # preview width instead of clipping at its edge.
            w, h = preview_size_px(kind, im.width, im.height,
                                   default_px, 620)
            im = im.resize((w, h))
            # master=parent: a bare PhotoImage binds to Tk's
            # default root, which in a multi-root process (the
            # gate) is a different interpreter than the label's.
            photo = ImageTk.PhotoImage(im, master=parent)
        except Exception:
            continue
        lbl = tk.Label(
            parent, image=photo, bg=parent.cget("bg"),
            anchor=_ANCHOR.get(line_position(kind), "center"))
        lbl.image = photo
        lbl.pack(fill="x", padx=12, pady=(2, 0))
        labels[kind] = lbl
    if "logo" in labels:
        return labels["logo"]
    return next(iter(labels.values()), None)
