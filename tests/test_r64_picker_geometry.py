"""Round 64, item C: the "Templates -- Medication" popup clipped --
its list and its Insert / Copy / Paste / Close buttons ran past the
bottom edge of the owner's 1920x1080 screen. Root cause (reproduced
at Tk scaling 2.0, which simulates the owner's larger real-font
metrics): the dialog had a fixed 560x460 geometry while its content
requested more, and the packer gives the 14-row listbox its full
height first -- the button frame collapsed to 1px. There was also
no scrollbar on a 781-row list. Fix: size from content clamped to
the screen and centered, buttons packed side="bottom" before the
list frame (so the LIST, not the buttons, absorbs any shortfall),
and a vertical scrollbar.

These tests prove the whole popup -- list AND all four buttons --
stays on screen at the owner's scaling and at larger scalings, and
that the buttons survive a forced shortfall.
"""
import tkinter as tk

from src.config.strings import t
from tests.test_r16_print import isolated_db

BUTTON_KEYS = ("dlg.pp_insert", "dlg.pp_copy", "dlg.pp_paste", "dlg.pp_close")


def _tk():
    try:
        return tk.Tk()
    except tk.TclError:
        return None


def _open(lang="en", scaling=None):
    """Picker over a plain entry inside isolated_db; returns (win, root).
    `scaling` (if given) is set on this root before opening -- Tk
    scaling is per-interpreter, so it must be the picker's own root."""
    from src.ui.medication_picker import open_medication_picker
    root = _tk()
    assert root is not None, "no display"
    if scaling is not None:
        root.tk.call("tk", "scaling", scaling)
    entry = tk.Entry(root)
    entry.pack()
    win = open_medication_picker(root, entry, lang)
    root.update()
    return win, root


def _buttons(win, lang="en"):
    """The four bottom buttons, found by their localized text."""
    want = {t(k, lang) for k in BUTTON_KEYS}
    found = {}

    def _walk(w):
        try:
            if w.winfo_class() in ("Button", "RoundedButton") and w.cget("text") in want:
                found[w.cget("text")] = w
        except Exception:
            pass
        for c in w.winfo_children():
            _walk(c)

    _walk(win)
    return found


def _assert_on_screen(win, root):
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    assert (sw, sh) == (1920, 1080), f"screen is {sw}x{sh}, want 1920x1080"
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    assert x >= 0 and y >= 0, f"popup top-left off screen: +{x}+{y}"
    assert x + w <= sw and y + h <= sh, \
        f"popup bottom-right {x + w}x{y + h} past screen {sw}x{sh}"
    btns = _buttons(win)
    assert len(btns) == 4, f"expected 4 buttons, found {sorted(btns)}"
    for name, b in sorted(btns.items()):
        by, bh = b.winfo_rooty(), b.winfo_height()
        assert by >= y and by + bh <= y + h, \
            f"button {name!r} at {by}..{by + bh} outside popup {y}..{y + h}"
        assert by + bh <= sh, f"button {name!r} past screen bottom"


def test_r64_picker_fully_on_screen():
    """At the owner's scaling the whole popup -- list + all four
    buttons -- fits inside 1920x1080 (was: buttons cut at the edge)."""
    with isolated_db():
        win, root = _open()
        try:
            assert win.listbox.size() == 781
            assert hasattr(win, "scrollbar"), "no scrollbar on the list"
            _assert_on_screen(win, root)
        finally:
            root.destroy()


def test_r64_picker_on_screen_at_large_scaling():
    """Same guarantee at Tk scaling 2.5 (larger real-font metrics
    than the owner's): content requests ~693px, dialog stays
    centered and fully visible instead of running off the bottom."""
    with isolated_db():
        win, root = _open(scaling=2.5)
        try:
            assert win.listbox.size() == 781
            _assert_on_screen(win, root)
        finally:
            root.destroy()


def test_r64_picker_buttons_survive_deficit():
    """Window forced shorter than its content (the clamped-screen
    path): the buttons keep full height, the LIST shrinks."""
    with isolated_db():
        win, root = _open()
        try:
            natural = win.listbox.winfo_height()
            win.geometry("560x300")
            root.update()
            btns = _buttons(win)
            assert len(btns) == 4
            for name, b in sorted(btns.items()):
                assert b.winfo_height() >= 30, \
                    f"button {name!r} starved to {b.winfo_height()}px"
                assert b.winfo_rooty() + b.winfo_height() <= \
                    win.winfo_rooty() + win.winfo_height()
            assert win.listbox.winfo_height() < natural, \
                "listbox did not absorb the shortfall"
        finally:
            root.destroy()


def test_r64_picker_scrollbar_reaches_last_row():
    """The scrollbar actually scrolls: jump to the bottom and the
    last of the 781 rows is visible (before R64 there was no way
    to reach rows past the 14 visible ones except keys)."""
    with isolated_db():
        win, root = _open()
        try:
            lb = win.listbox.listbox
            assert lb.size() == 781
            lb.yview_moveto(1.0)
            root.update()
            assert lb.yview()[1] == 1.0, f"yview {lb.yview()}"
            assert lb.get(lb.size() - 1), "last row unreachable"
        finally:
            root.destroy()
