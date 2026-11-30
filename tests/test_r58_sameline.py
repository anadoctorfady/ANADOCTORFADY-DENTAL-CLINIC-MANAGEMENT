"""Round 58 section B: same-line entry beside the tooth number.

Tooth numbers form the line's head; template picks join with " + "
on the same line; a long line wraps visually (word wrap), not
logically; the diseases/allergies EntryTextAdapter keeps its
comma join (parse_list splits on commas). GUI tests skip
gracefully when no display is available.
"""
import tkinter as tk

from src.models.database import get_setting, set_setting
from src.ui import chart_status, entry_line
from src.ui.patient_diseases import EntryTextAdapter
from src.ui.phrase_picker import _insert, open_template_picker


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


def test_entry_line_units():
    assert entry_line.split_head("16, 11 Toothache") == (["16", "11"], "Toothache")
    assert entry_line.split_head("Toothache, 16, 11") == ([], "Toothache, 16, 11")
    assert entry_line.split_head("16, 11") == (["16", "11"], "")
    assert entry_line.split_head("50 mg twice daily") == ([], "50 mg twice daily")
    assert entry_line.split_head("") == ([], "")
    assert entry_line.insert_teeth("Toothache", ["16", "11"]) == "16, 11 Toothache"
    assert entry_line.insert_teeth("16, 11 Toothache", ["11", "16"]) == "16, 11 Toothache"
    assert entry_line.insert_teeth("", ["16"]) == "16"
    assert entry_line.append_pick("16, 11 Toothache", "Swelling") == "16, 11 Toothache + Swelling"
    assert entry_line.append_pick("16, 11", "Toothache") == "16, 11 Toothache"
    assert entry_line.append_pick("", "Toothache") == "Toothache"
    assert entry_line.replace_pick("16, 11 Toothache + Swelling", "Abscess") == "16, 11 Abscess"
    assert entry_line.scrub_teeth("16, 11 Toothache + Swelling", {"16", "11"}) == "Toothache + Swelling"
    assert entry_line.scrub_teeth("Toothache, 16, 11", {"16", "11"}) == "Toothache"
    assert entry_line.scrub_teeth("16 Toothache", {"11"}) == "16 Toothache"


def test_pick_beside_tooth_number():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        tab = type("T", (), {})()
        for attr in chart_status.FIELD_ATTRS:
            w = tk.Text(root); w.pack(); setattr(tab, attr, w)
        txt = tab.txt_complaint
        chart_status.insert_selected_teeth(tab, ["16", "11"])
        assert txt.get("1.0", "end-1c") == "16, 11"
        _insert(txt, "Toothache", "Append")
        assert txt.get("1.0", "end-1c") == "16, 11 Toothache"
        _insert(txt, "Swelling", "Append")
        assert txt.get("1.0", "end-1c") == "16, 11 Toothache + Swelling"
        _insert(txt, "Abscess", "Replace")
        assert txt.get("1.0", "end-1c") == "16, 11 Abscess"
        chart_status.remove_teeth_from_fields(tab, ["16", "11"])
        assert txt.get("1.0", "end-1c") == "Abscess"
    finally:
        root.destroy()


def test_picker_inserts_beside_tooth_number():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    prev = get_setting("language", "en")
    try:
        set_setting("language", "en")
        txt = tk.Text(root); txt.pack()
        txt.insert("1.0", "16, 11")
        win = open_template_picker(root, "complaint", txt,
                                   current_user="fady", lang="en")
        root.update_idletasks()
        box = next(w for w in _walk(win) if isinstance(w, tk.Listbox))
        first = box.get(0).lstrip("⭐ ").strip()
        assert first, "picker pool empty"
        box.selection_set(0)
        ins = next(w for w in _walk(win) if isinstance(w, tk.Button)
                   and str(w.cget("text")).startswith("Insert"))
        ins.invoke(); root.update_idletasks()
        assert txt.get("1.0", "end-1c") == f"16, 11 {first}", txt.get("1.0", "end-1c")
        assert not win.winfo_exists()
    finally:
        set_setting("language", prev if prev is not None else "en")
        root.destroy()


def test_adapter_keeps_comma_join():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        entry = tk.Entry(root); entry.pack()
        ad = EntryTextAdapter(entry)
        _insert(ad, "DIABETES MELLITUS", "Append")
        _insert(ad, "HYPERTENSION", "Append")
        assert entry.get() == "DIABETES MELLITUS, HYPERTENSION", entry.get()
    finally:
        root.destroy()


def test_long_line_wraps_visually_not_logically():
    root = _root()
    if root is None:
        print("SKIP (no display)"); return
    try:
        txt = tk.Text(root, width=20, wrap="word"); txt.pack()
        long_pick = ("A very long template pick that will certainly overflow "
                     "a narrow field and wrap onto the next visual line")
        _insert(txt, "16, 11", "Replace")
        _insert(txt, long_pick, "Append")
        root.update()
        stored = txt.get("1.0", "end-1c")
        assert "\n" not in stored, "stored text must stay one logical line"
        assert stored == "16, 11 " + long_pick
        assert txt.count("1.0", "end", "displaylines")[0] > 1, \
            "long line did not wrap visually"
    finally:
        root.destroy()
