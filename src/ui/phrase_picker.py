"""Template picker for the clinical tab (Item 5, 2026-11-08). <200 lines.

Every field gets a SMALL picker button beside it opening one dialog
over the COMBINED pool (reusable phrases + ALL specialties' seeds +
custom templates). Round 43: the field's own Arabic | English toggle."""
import tkinter as tk
from tkinter import ttk, messagebox
from src.config.theme import current
from src.config.strings import t
from src.models.database import get_setting
from src.models.field_lang import field_template_lang
from src.models.phrases import search_phrases, save_phrase, toggle_favorite, search_text_matches; from src.ui.zebra import zebra_listbox
from src.models import specialty_templates as tpl
from src.models.database import get_connection
from src.models.clipboard_history import add_clip, list_clips, clear_clips
from src.ui.rounded import rounded_button
from src.ui.rounded_widgets import RoundedEntry; from src.ui.rounded_lists import RoundedCombobox, RoundedListbox
_CAT = {"symptom": "symptoms", "procedure": "procedures",
        "symptoms": "symptoms", "procedures": "procedures",
        "complaint": "complaint", "diagnosis": "diagnosis"}

def combined_templates(category, query="", lang=None):
    """Combined pool for one field: [{text, display, favorite}].
    Reusable phrases first (favorites on top), then the all-specialties
    seed pool (overrides applied, deleted dropped), then custom
    templates. Every row shows ONE language only (round 43: THIS
    field's language — field_lang.field_template_lang: the field's
    own choice, else the round-31 default). Deduped (R21)."""
    lang = lang or field_template_lang(category)
    out, seen = [], set()

    def _add(text, display, fav=False):
        key = (display or text or "").strip().lower()
        if text and key not in seen:
            seen.add(key)
            out.append({"text": text, "display": display or text, "favorite": fav})
    for r in search_phrases(category, query, limit=50, lang=lang):
        _add(r["text"], r["text"], bool(r.get("is_favorite")))
    try:
        conn = get_connection()
        try:
            rows = tpl.effective_pool(conn, category, lang)
        finally:
            conn.close()
        for r in rows:
            if not search_text_matches(r["text"], query):
                continue
            _add(r["text"], r["text"])
    except Exception:
        pass
    return out

def _insert(widget, text, mode):
    """Round 58: in a real text widget the pick lands beside the
    tooth-number head on the same line (" + " join, entry_line).
    The EntryTextAdapter (diseases/allergies) is NOT a Tk widget
    and keeps its old comma path (parse_list splits on commas)."""
    if callable(getattr(widget, "winfo_class", None)):
        from src.ui.entry_line import append_pick, replace_pick
        cur = widget.get("1.0", tk.END).strip()
        new = replace_pick(cur, text) if mode == "Replace" else append_pick(cur, text)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", new)
    elif mode == "Replace":
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text)
    else:
        cur = widget.get("1.0", tk.END).strip()
        widget.insert(tk.END, ("" if not cur else "\n") + text)
_CAT_AR = {"complaint": "dlg.cat_complaint", "symptom": "dlg.cat_symptom", "disease": "dlg.cat_disease",
            "symptoms": "dlg.cat_symptom", "diagnosis": "dlg.cat_diagnosis", "referral": "dlg.cat_referral",
            "allergy": "dlg.cat_allergy", "procedure": "dlg.cat_procedure", "procedures": "dlg.cat_procedure"}


def open_template_picker(parent, category, text_widget, current_user=None, lang=None):
    """Small dialog: search the combined pool, insert (Append/Replace), or save the field's text as a template."""
    lang = lang or get_setting("language", "en") or "en"
    tl = {"v": field_template_lang(category)}  # R43: per-field, toggle below
    th = current()
    win = tk.Toplevel(parent)
    win.title(t("dlg.pp_title", lang).format(
        category=t(_CAT_AR[category], lang) if category in _CAT_AR else category))
    win.geometry("560x420")
    win.configure(bg=th["bg"])
    head = tk.Frame(win, bg=th["bg"])
    head.pack(fill="x", padx=8, pady=6)
    tk.Label(head, text=t("dlg.pp_heading", lang),  # R15: text colour, 13.56:1
             bg=th["bg"], fg=th["text"], font=("Segoe UI", 10, "bold")).pack(side="left")
    # Round 43: THIS field's Arabic | English toggle (heading row).
    from src.ui.template_lang_ui import build_lang_toggle
    _toggle, _mark = build_lang_toggle(
        head, lambda: category,
        lambda new: (tl.update(v=new), refresh()))
    _toggle.pack(side="right")
    win.field_lang_toggle = _toggle  # for tests
    top = tk.Frame(win, bg=th["bg"])
    top.pack(fill="x", padx=8, pady=2)
    tk.Label(top, text=t("dlg.pp_search", lang), bg=th["bg"], fg=th["text"]).pack(side="left")
    search = RoundedEntry(top, width=30, bg=th["bg"])
    search.pack(side="left", padx=4)
    rounded_button(top, text=t("tpl_search", lang), relief="flat", command=lambda: refresh()).pack(side="left", padx=2)  # R21 + live KeyRelease below
    mode = RoundedCombobox(top, values=["Append", "Replace"], width=7, state="readonly", bg=th["bg"])
    mode.set("Append")
    mode.pack(side="left", padx=4)
    box = RoundedListbox(win, height=14, font=("Segoe UI", 10), bg=th["bg"], fg=th["text"])  # R15: app MAIN colour
    box.pack(fill="both", expand=True, padx=8, pady=4)
    state = {"rows": []}

    def refresh(_e=None):
        state["rows"] = combined_templates(category, search.get(), tl["v"])
        box.delete(0, tk.END)
        for r in state["rows"]:
            box.insert(tk.END, ("⭐ " if r["favorite"] else "") + r["display"])
        zebra_listbox(box)  # R21 item 6

    def insert_sel(_e=None):
        sel = box.curselection()
        if not sel: return
        _insert(text_widget, state["rows"][sel[0]]["text"], mode.get())
        win.destroy()

    def save_current():
        txt = text_widget.get("1.0", tk.END).strip()
        if len(txt) < 3:
            messagebox.showwarning(t("dlg.tm_empty_title", lang), t("dlg.pp_empty_msg", lang))
            return
        save_phrase(category, txt)
        en, ar = (txt, "") if tl["v"] == "en" else ("", txt)  # the field's language only
        try:
            conn = get_connection()
            try: tpl.add_template(conn, "general", _CAT.get(category, category), en, ar, created_by=current_user or "")
            finally: conn.close()
        except Exception: pass
        refresh()
        messagebox.showinfo(t("dlg.pp_saved_title", lang), t("dlg.pp_saved_msg", lang))

    def fav():
        sel = box.curselection()
        if not sel: return
        rows = search_phrases(category, state["rows"][sel[0]]["text"], limit=5)
        if rows:
            toggle_favorite(rows[0]["id"])
        refresh()
    search.bind("<KeyRelease>", refresh)
    box.bind("<Double-Button-1>", insert_sel)
    btns = tk.Frame(win, bg=th["bg"])
    btns.pack(fill="x", padx=8, pady=6)
    rounded_button(btns, text=t("dlg.pp_insert", lang), bg="#7A3F16", fg="white",
              relief="flat", command=insert_sel).pack(side="left", padx=2)
    rounded_button(btns, text=t("dlg.pp_save_template", lang), relief="flat",
              command=save_current).pack(side="left", padx=2)
    rounded_button(btns, text=t("dlg.pp_favorite", lang), relief="flat",
              command=fav).pack(side="left", padx=2)
    rounded_button(btns, text=t("dlg.pp_close", lang), relief="flat",
              command=win.destroy).pack(side="right", padx=2)
    refresh()
    return win

def attach_picker_button(parent, category, text_widget, current_user=None):
    """The SMALL picker button that sits beside a clinical field."""
    return rounded_button(parent, text=t("dlg.pp_picker_btn", get_setting("language", "en") or "en"), relief="flat", command=lambda: open_template_picker(parent, category, text_widget, current_user))

def show_clipboard_panel(root, get_target=None, lang=None):
    """Clipdiary-like panel: last 20 clips, click to paste; polls the clipboard every 2s."""
    lang = lang or get_setting("language", "en") or "en"
    win = tk.Toplevel(root); th = current(); win.configure(bg=th["bg"]); win.title(t("dlg.pp_clip_title", lang))
    win.geometry("520x380")
    box = RoundedListbox(win, font=("Segoe UI", 10), bg=th["bg"], fg=th["text"]); box.pack(fill="both", expand=True, padx=6, pady=6)
    state = {"rows": [], "last_sys": "", "open": True}
    def refresh():
        state["rows"] = list_clips(20); box.delete(0, tk.END)
        for r in state["rows"]:
            box.insert(tk.END, r["text"].replace("\n", " ")[:90])
        zebra_listbox(box)  # R24 audit: clipboard panel was missing zebra
    def paste(_e=None):
        sel = box.curselection()
        if not sel: return
        text = state["rows"][sel[0]]["text"]
        w = root.focus_get()
        if isinstance(w, tk.Text): _insert(w, text, "Append")
        elif isinstance(w, tk.Entry): w.insert(tk.END, text)
        elif get_target: _insert(get_target(), text, "Append")
        else:
            try: root.clipboard_clear(); root.clipboard_append(text)
            except Exception: pass
    def poll():
        if not state["open"]: return
        try:
            cur = root.clipboard_get()
            if cur and cur != state["last_sys"]:
                state["last_sys"] = cur; add_clip(cur); refresh()
        except Exception: pass
        win.after(2000, poll)
    box.bind("<<ListboxSelect>>", paste)
    box.bind("<Double-Button-1>", paste)
    rounded_button(win, text=t("dlg.pp_clip_clear", lang), command=lambda: (clear_clips(), refresh())).pack(side="left", padx=6, pady=4)
    rounded_button(win, text=t("dlg.pp_clip_refresh", lang), command=refresh).pack(side="left", padx=6, pady=4)
    win.protocol("WM_DELETE_WINDOW", lambda: (state.update(open=False), win.destroy()))
    refresh(); poll()
    return win
