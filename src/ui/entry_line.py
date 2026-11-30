"""Round 58 section B: one-line clinical entry composition.

A clinical entry field holds ONE line per tooth: the selected tooth
numbers form the line's HEAD (comma-joined, each at most once),
then the picked template texts follow on the SAME line, joined
with " + ". A second pick appends " + <text>" on that line; only
the widget's word-wrap drops overflow onto the next visual line
(the stored text stays one logical line).

Pure text helpers (no Tk): chart_status (tooth auto-insert +
jaw toggle-off scrub) and phrase_picker._insert (Append/Replace)
both compose through here, so the two paths can never drift.
Legacy text is understood both ways: numbers at the END
("Toothache, 16, 11") are still scrubbed, and a field whose text
does not START with tooth numbers simply has no head.
"""
import re

from src.models.template_cleanup import FDI

# template_cleanup.FDI holds ints; entry text holds strings.
_FDI = {str(n) for n in FDI}

_HEAD_RE = re.compile(r"^\s*((?:\d{2}\s*,\s*)*\d{2})\s*,?\s*")


def split_head(text):
    """(head, rest): leading FDI tooth numbers, then the rest text.

    Head tokens are the leading comma-joined 2-digit numbers that
    are all FDI numbers; a leading number that is not FDI (such
    as a dose) leaves the head empty.
    """
    text = (text or "").strip()
    if not text:
        return [], ""
    m = _HEAD_RE.match(text)
    if not m:
        return [], text
    head = [t.strip() for t in m.group(1).split(",")]
    if not all(t in _FDI for t in head):
        return [], text
    return head, text[m.end():].strip()


def join_line(head, rest):
    """Recompose a field from its head and rest text."""
    head = [t for t in (head or [])]
    rest = (rest or "").strip()
    if head and rest:
        return ", ".join(head) + " " + rest
    if head:
        return ", ".join(head)
    return rest


def insert_teeth(cur, teeth):
    """Add newly selected tooth numbers to the line's head."""
    head, rest = split_head(cur)
    have = set(head)
    for n in (str(n) for n in (teeth or [])):
        if n and n not in have:
            head.append(n)
            have.add(n)
    return join_line(head, rest)


def append_pick(cur, pick):
    """Append one template pick on the same line (" + " join)."""
    head, rest = split_head(cur)
    pick = (pick or "").strip()
    if not pick:
        return join_line(head, rest)
    return join_line(head, (rest + " + " + pick) if rest else pick)


def replace_pick(cur, pick):
    """Replace the picks, keeping the tooth-number head."""
    head, _rest = split_head(cur)
    return join_line(head, (pick or "").strip())


def scrub_teeth(cur, drop):
    """Remove dropped tooth numbers: from the head, and from any
    legacy pure-number comma segment left in the rest text."""
    drop = {str(n) for n in (drop or [])}
    if not drop:
        return (cur or "").strip()
    head, rest = split_head(cur)
    head = [t for t in head if t not in drop]
    kept = []
    for seg in (rest or "").split(","):
        toks = seg.split()
        if toks and all(tok in drop for tok in toks):
            continue  # a pure auto-inserted number segment
        if seg.strip():
            kept.append(seg.strip())
    return join_line(head, ", ".join(kept))
