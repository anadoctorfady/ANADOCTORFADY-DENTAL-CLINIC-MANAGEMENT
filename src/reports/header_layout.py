"""H: per-line print-header layout.

Each header line -- logo, clinic name, doctor name, address,
phones -- has its OWN position (left/centre/right) and layout:
a new line, or BESIDE the previous line on the same row.
Settings keys header_<line>_position / header_<line>_beside;
unset position falls back to the round-74 print_header_position,
beside defaults off, so existing clinics print exactly as
before until they choose.

adds three lines in the same system: the syndicate
prescription header image on top, then specialty & certificates
text and the name/specialty/certificates image under the doctor
name. All start empty, so defaults are unchanged.
"""
from reportlab.lib.units import mm
from reportlab.platypus import Table, TableStyle

LINES = ("syndicate", "logo", "clinic", "doctor", "specialty",
         "cert_image", "address", "phones")
TEXT_W_MM = 186.0
POSITIONS = ("left", "center", "right")


def _get(key, default=""):
    try:
        from src.config.settings import get_setting
        return get_setting(key, default) or default
    except Exception:
        return default


def line_position(line):
    """This line's position; unset -> round-74 global -> center."""
    v = str(_get("header_%s_position" % line, "") or ""
            ).strip().lower()
    if v in POSITIONS:
        return v
    v = str(_get("print_header_position", "center") or ""
            ).strip().lower()
    return v if v in POSITIONS else "center"


def line_beside(line):
    """True when this line sits beside the previous line."""
    if line == LINES[0]:
        return False
    return str(_get("header_%s_beside" % line, "0") or "0"
               ).strip() in ("1", "true", "yes")


def group_lines(present):
    """Group present line names into rows: a beside line joins
    the previous row; anything else starts a new row."""
    rows = []
    for line in LINES:
        if line not in present:
            continue
        if rows and line_beside(line):
            rows[-1].append(line)
        else:
            rows.append([line])
    return rows


def _fit_cell_images(cells, col_w):
    """Shrink any image wider than its column (beside-previous
    row) proportionally, so a stretched header image is never
    clipped by its cell; the chosen size returns on its own row."""
    for cell in cells:
        for flow in (cell if isinstance(cell, list) else [cell]):
            w = getattr(flow, "drawWidth", None)
            if w and w > col_w - 4:
                flow.drawHeight *= (col_w - 4) / w
                flow.drawWidth = col_w - 4


def row_table(cells):
    """One header row of side-by-side cells (each a flowable or
    list of flowables), equal columns across the text width."""
    width = TEXT_W_MM * mm / len(cells)
    _fit_cell_images(cells, width)
    table = Table([[c if isinstance(c, list) else [c]
                    for c in cells]],
                  colWidths=[width] * len(cells))
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return table


def preview_header_lines(clinic=""):
    """Plain-text header mirror: beside lines join with ' | ',
    stacked lines stay separate (defaults = round-74 preview)."""
    from src.reports.centre_contact import centre_contact_lines
    from src.reports.print_header import doctor_name, specialty
    contact = centre_contact_lines()
    phones = [v for v in contact[1:] if v]
    # R78B: specialty text joins the mirror; header IMAGES stay
    # out of the plain text, exactly like the logo always has.
    values = {"clinic": clinic or "", "doctor": doctor_name(),
              "specialty": specialty(),
              "address": contact[0],
              "phones": " · ".join(phones)}
    present = {k for k, v in values.items() if v}
    out = []
    for row in group_lines(present):
        if row == ["phones"]:
            out += phones  # default: one line per number
        else:
            out.append(" | ".join(values[k] for k in row))
    return out
