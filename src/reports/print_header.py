"""the fixed print-header template for ALL printouts.

One place decides how the clinic identity block (logo, clinic
name, doctor name, address/phones) sits at the top of every
printed document -- patient report, prescription (both paths),
invoice and referral. The user picks in Settings:
  print_header_position left | center | right (default center)
  print_logo_size small | medium | large (default medium)
  doctor_name free text, starts EMPTY (distinct from
                         clinic_name: the centre vs the doctor)
Defaults reproduce the pre-round-74 header exactly (logo centred
at 38x22mm, name centred 18pt, contact centred), so existing
clinics see no change until they choose. Text alignment follows
the chosen position; paragraphs wrap inside the page margins.
The app name stays 7pt in the footer corner (settled, untouched).

syndicate prescription header image, specialty &
certificates text, name/specialty/certificates image -- new
header lines in the same per-line system, all empty by default,
plus per-image stretch (header_images). <200 lines.
"""
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

from src.reports.centre_logo import LOGO_SIZES_MM, logo_header_flowables
from src.reports.pdf_styles import FONT_AR_B, FONT_EN_B
from src.utils.arabic import ar, has_arabic

POSITIONS = ("left", "center", "right")
SIZES = tuple(LOGO_SIZES_MM)  # small, medium, large
_ALIGN = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}


def _get(key, default=""):
    try:
        from src.config.settings import get_setting
        return get_setting(key, default) or default
    except Exception:
        return default


def header_position():
    """Chosen header position; anything unknown -> center."""
    v = str(_get("print_header_position", "center") or "").strip().lower()
    return v if v in POSITIONS else "center"


def header_logo_size():
    """Chosen logo size; anything unknown -> medium (the old size)."""
    v = str(_get("print_logo_size", "medium") or "").strip().lower()
    return v if v in SIZES else "medium"


def doctor_name():
    """The doctor's printed name, "" when unset (starts empty)."""
    return str(_get("doctor_name", "") or "").strip()


def specialty():
    """Specialty & certificates text, "" when unset."""
    return str(_get("doctor_specialty", "") or "").strip()


def has_header_extras():
    """True when any R78B line (syndicate/cert image, specialty)
    is set -- printouts with no clinic name still show them."""
    if specialty():
        return True
    from src.reports.header_images import get_image_path
    return bool(get_image_path("syndicate")
                or get_image_path("cert_image"))


def header_align(position=None):
    """Paragraph alignment for a position (default: the setting)."""
    return _ALIGN.get(position or header_position(), TA_CENTER)


def logo_flowables():
    """[logo, spacer] at the logo line's position/size, else []."""
    from src.reports.header_layout import line_position
    return logo_header_flowables(line_position("logo"),
                                 header_logo_size())


def name_paragraph(st, text, font, size=18):
    """The 18pt header name/title, aligned with the header. The
    caller passes already-shaped text + its script's bold font
    (the pdf_common rule); wrapping keeps long names in margins."""
    from src.reports.header_layout import line_position
    style = ParagraphStyle("PrintHeaderName", parent=st["title_en"],
                           fontName=font,
                           alignment=_ALIGN[line_position("clinic")],
                           fontSize=size, leading=size + 4,
                           textColor=HexColor("#1C1C1E"))
    return Paragraph(f"<b>{text}</b>", style)


def doctor_flowables(st):
    """[doctor name 12pt bold] aligned with the header, else [].
    Script follows the value: an Arabic doctor name is shaped and
    takes the Arabic bold font even in an English document."""
    name = doctor_name()
    if not name:
        return []
    if has_arabic(name):
        text, font = ar(name), FONT_AR_B
    else:
        text, font = name, FONT_EN_B
    para = name_paragraph(st, text, font, size=12)
    from src.reports.header_layout import line_position
    para.style = ParagraphStyle(
        "PrintHeaderDoctor", parent=para.style,
        alignment=_ALIGN[line_position("doctor")])
    return [para]


def specialty_flowables(st):
    """[specialty & certificates 11pt] at its line position,
    else []. Script follows the value, like the doctor name."""
    text = specialty()
    if not text:
        return []
    from src.reports.header_layout import line_position
    from src.reports.pdf_styles import FONT_AR, FONT_EN
    if has_arabic(text):
        shown, font = ar(text), FONT_AR
    else:
        shown, font = text, FONT_EN
    style = ParagraphStyle(
        "PrintHeaderSpecialty", parent=st["small"], fontName=font,
        alignment=_ALIGN[line_position("specialty")], fontSize=11,
        leading=15, textColor=HexColor("#1C1C1E"))
    return [Paragraph(shown, style)]


def contact_flowables(st):
    """Address/phone lines aligned with the header ([] when unset)."""
    from src.reports.centre_contact import centre_contact_flowables
    return centre_contact_flowables(st, alignment=header_align())


# --- H: per-line position + beside-previous layout ---
from src.reports.header_layout import (  # noqa: E402
    LINES, group_lines, line_beside, line_position, row_table)


def line_align(line):
    """Paragraph alignment for one header line."""
    return _ALIGN.get(line_position(line), TA_CENTER)


def _contact_part(st, values, line):
    from src.reports.centre_contact import contact_paragraphs
    return contact_paragraphs(st, values, alignment=line_align(line))


def address_flowables(st):
    from src.reports.centre_contact import centre_contact_lines
    return _contact_part(st, centre_contact_lines()[:1], "address")


def phones_flowables(st):
    from src.reports.centre_contact import centre_contact_lines
    return _contact_part(st, centre_contact_lines()[1:], "phones")


def header_flowables(st, clinic_para=None):
    """The whole header block: syndicate image / logo / clinic /
    doctor / specialty / certificates image / address / phones,
    each at its own position, beside-lines sharing a row.
    Defaults (new lines empty, all centred, stacked) reproduce
    /75 exactly."""
    from src.reports.header_images import image_header_flowables
    items = {
        "syndicate": image_header_flowables(
            "syndicate", line_position("syndicate")),
        "logo": logo_header_flowables(line_position("logo"),
                                      header_logo_size()),
        "clinic": [clinic_para] if clinic_para is not None else [],
        "doctor": doctor_flowables(st),
        "specialty": specialty_flowables(st),
        "cert_image": image_header_flowables(
            "cert_image", line_position("cert_image")),
        "address": address_flowables(st),
        "phones": phones_flowables(st),
    }
    present = {k for k, v in items.items() if v}
    out = []
    for row in group_lines(present):
        if len(row) == 1:
            out += items[row[0]]
        else:
            out.append(row_table([items[k] for k in row]))
    return out
