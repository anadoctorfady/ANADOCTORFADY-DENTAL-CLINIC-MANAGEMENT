"""Round 58 section A: wheel inside dialogs.

A template picker / medication picker / template manager opened
from INSIDE a scroll page must scroll its OWN list with the wheel
(the round-56 delegate used to steal it for the page, because the
dialog's path inherits the page-canvas prefix). A main-page tree
still scrolls the page (control against overcorrection).
GUI tests skip gracefully when no display is available.
"""
import tkinter as tk
from tkinter import ttk

from src.ui.medication_picker import open_medication_picker
from src.ui.phrase_picker import open_template_picker
from src.ui.template_manager import open_template_manager
from src.ui.wheel_scroll import bind_canvas_wheel, install_page_wheel


def _root(w=1380, h=700):
    try:
        root = tk.Tk()
    except tk.TclError:
        return None
    root.deiconify(); root.geometry(f"{w}x{h}"); root.update()
    return root


def _walk(w):
    yield w
    for ch in w.winfo_children():
        yield from _walk(ch)


def _page(root):
    """A scrollable page; returns (canvas, inner frame)."""
    canvas = tk.Canvas(root)
    canvas.pack(fill="both", expand=True)
    inner = tk.Frame(canvas)
    canvas.create_window((0, 0), window=inner, anchor="nw")
    tk.Label(inner, text="\n".join(f"row {i}" for i in range(120))).pack()
    root.update_idletasks()
    canvas.config(scrollregion=canvas.bbox("all"))
    bind_canvas_wheel(canvas)
    root.update()
    assert canvas.yview()[1] < 1.0, "page not scrollable in setup"
    return canvas, inner


def _wheel_self(root, widget, page, label):
    """Wheel down/up over `widget`: the widget moves, the page must not."""
    assert widget.yview()[1] < 1.0, f"{label}: not scrollable in setup"
    p0, w0 = page.yview(), widget.yview()
    widget.event_generate("<MouseWheel>", delta=-120); root.update()
    assert widget.yview()[0] > w0[0], f"{label}: wheel did not move list"
    assert page.yview() == p0, f"{label}: wheel moved the page"
    widget.event_generate("<Button-5>"); root.update()
    assert widget.yview()[0] > w0[0], f"{label}: Button-5 did not move list"
    assert page.yview() == p0, f"{label}: Button-5 moved the page"
    mid = widget.yview()
    widget.event_generate("<MouseWheel>", delta=120); root.update()
    assert widget.yview()[0] < mid[0], f"{label}: wheel-up did not move list back"
    assert page.yview() == p0, f"{label}: wheel-up moved the page"
    widget.event_generate("<Button-4>"); root.update()
    assert page.yview() == p0, f"{label}: Button-4 moved the page"


def _listbox(win):
    return next(w for w in _walk(win) if isinstance(w, tk.Listbox))


def test_picker_list_wheels_itself_from_inside_page():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        install_page_wheel(root)
        page, inner = _page(root)
        target = tk.Text(inner); target.pack()
        win = open_template_picker(inner, "complaint", target,
                                   current_user="fady", lang="en")
        root.update()
        _wheel_self(root, _listbox(win), page, "phrase picker list")
        win.destroy()
    finally:
        root.destroy()


def test_meds_picker_list_wheels_itself_from_inside_page():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        install_page_wheel(root)
        page, inner = _page(root)
        entry = tk.Entry(inner); entry.pack()
        win = open_medication_picker(inner, entry, lang="en")
        root.update()
        _wheel_self(root, _listbox(win), page, "medication picker list")
        win.destroy()
    finally:
        root.destroy()


def test_manager_list_wheels_itself_from_inside_page():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        install_page_wheel(root)
        page, inner = _page(root)
        win = open_template_manager(inner, "fady", lang="en")
        root.update()
        _wheel_self(root, _listbox(win), page, "template manager list")
        win.destroy()
    finally:
        root.destroy()


def test_in_page_tree_still_scrolls_page():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        install_page_wheel(root)
        page, inner = _page(root)
        tr = ttk.Treeview(inner, columns=("a",), show="headings")
        tr.pack(fill="both", expand=True)
        for i in range(120):
            tr.insert("", "end", values=(f"r{i}",))
        root.update()
        p0, t0 = page.yview(), tr.yview()
        tr.event_generate("<MouseWheel>", delta=-120); root.update()
        assert page.yview()[0] > p0[0], "page did not scroll over in-page tree"
        assert tr.yview() == t0, "in-page tree moved (must scroll the page)"
    finally:
        root.destroy()
