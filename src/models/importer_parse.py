"""date + tooth parsing for the importer (split from
importer_core.py, 200-line rule). Pure helpers, no DB.

Dates: the source program stores text dates such as
"2024/02/21 01:47" (YYYY/MM/DD HH:MM) and "2024/03/27"; slash
and dash variants, day-first and month-first, with optional
time, are all accepted. Empty -> None.
Teeth: free-text field, codes often concatenated with no
separator ("353637" = 35,36,37); see parse_teeth.
"""
import re
from datetime import date, datetime

# FDI tooth numbers: permanent 11-18/21-28/31-38/41-48,
# deciduous 51-55/61-65/71-75/81-85.
FDI = frozenset(
    [q * 10 + n for q in (1, 2, 3, 4) for n in range(1, 9)]
    + [q * 10 + n for q in (5, 6, 7, 8) for n in range(1, 6)])


_DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
    "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M",
    "%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M",
    "%Y/%m/%d %I:%M:%S %p", "%Y/%m/%d %I:%M %p",
    "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
    "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M",
    "%m/%d/%Y", "%m-%d-%Y",
    "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
    "%d/%m/%y", "%m/%d/%y", "%y-%m-%d",
    "%d/%m/%Y %I:%M:%S %p", "%m/%d/%Y %I:%M:%S %p",
    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
)
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
                           "01234567890123456789")


def parse_date(value):
    """Text date -> ISO 'YYYY-MM-DD' or None (see parse_datetime)."""
    return parse_datetime(value)[0]


def parse_datetime(value):
    """Text date -> (ISO 'YYYY-MM-DD' or None, 'HH:MM' or '').

    Round 86: current_treat.treat_date carries the EXACT work
    time ("2024/02/21 01:47"); the time is preserved, never
    dropped. '' when the source has no time part (a plain date,
    or a datetime at midnight -- a date-typed value). Defensive:
    day-first before month-first (the region writes d/m/Y); an
    impossible day-first date falls through to month-first.
    Arabic-Indic digits tolerated. Never raises."""
    if value is None:
        return None, ""
    if isinstance(value, datetime):
        tm = value.strftime("%H:%M") if (value.hour or value.minute
                                        or value.second) else ""
        return value.strftime("%Y-%m-%d"), tm
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d"), ""
    s = str(value).strip().translate(_AR_DIGITS)
    if not s:
        return None, ""
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(\d{2}:\d{2}:\d{2})\.\d+$", r"\1", s)
    for fmt in _DATE_FORMATS:
        try:
            d = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if 1900 <= d.year <= 2100:
            tm = d.strftime("%H:%M") if ":" in s else ""
            return d.strftime("%Y-%m-%d"), tm
    # Last resort: first YYYY-MM-DD / YYYY/MM/DD run in longer text.
    m = re.search(r"(19|20)\d\d[-/.]\d{1,2}[-/.]\d{1,2}", s)
    if m:
        raw = re.sub(r"[/.]", "-", m.group(0))
        try:
            return datetime.strptime(raw, "%Y-%m-%d") \
                .date().isoformat(), ""
        except ValueError:
            return None, ""
    return None, ""


def valid_tooth(value):
    """FDI tooth as int, or None when empty/invalid. Accepts ints
    and digit strings ('36', ' 36 '); anything else is invalid and
    the caller keeps the raw text in the note instead."""
    if value is None:
        return None
    if isinstance(value, float) and value == int(value):
        value = int(value)
    if isinstance(value, int):
        return value if value in FDI else None
    s = str(value).strip().translate(_AR_DIGITS)
    if s.isdigit():
        n = int(s)
        return n if n in FDI else None
    return None


def parse_teeth(value):
    """(codes, leftover): FDI codes from a free-text tooth field.

    The source program concatenates codes with no separator
    ("353637" = 35,36,37; "1516172425" = 15,16,17,24,25) and
    also writes spaced lists ("16 17", "45 46 47"). Each digit
    group splits into 2-digit codes; valid unique codes keep
    their order. Junk is ignored and flagged via leftover=True:
    invalid pairs ("99"), single digits, odd trailing digits
    ("48 46 45 4", "11221"), and repeated-digit placeholders
    ("000", "555", "444"). Empty/None -> ([], False)."""
    if value is None:
        return [], False
    if isinstance(value, float) and value == int(value):
        value = int(value)
    if isinstance(value, int):
        value = str(value)
    s = str(value).strip().translate(_AR_DIGITS)
    if not s:
        return [], False
    codes, leftover = [], False
    for group in re.findall(r"\d+", s):
        if len(group) > 2 and len(set(group)) == 1:
            leftover = True  # placeholder like 000 / 555 / 4444
            continue
        if len(group) == 1:
            leftover = True
            continue
        for i in range(0, len(group) - 1, 2):
            n = int(group[i:i + 2])
            if n in FDI:
                if n not in codes:
                    codes.append(n)
                else:
                    leftover = True  # duplicate code dropped
            else:
                leftover = True
        if len(group) % 2:
            leftover = True  # odd trailing digit
    if re.search(r"[^\d\s,;/.\-]", s):
        leftover = True  # non-numeric text was present
    return codes, leftover

