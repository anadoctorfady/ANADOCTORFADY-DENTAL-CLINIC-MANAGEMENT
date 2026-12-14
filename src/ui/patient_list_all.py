"""Show-all-patients list fill.

One click lists EVERY live patient ordered by file_number --
no 500 cap, gaps/duplicates visible -- with the true count
shown beside the button. Rows insert in chunks on idle ticks
(2,000 at a time) so a ~200k-patient clinic never freezes the
window; a generation counter cancels a stale fill the moment
another fill/search supersedes it. The vivid row tag is
applied AT INSERT (row_tag), never by a post-pass over 200k
rows. <200 lines."""
from src.config.theme import debt_red, mode, name_colors
from src.models.finance import debtor_files
from src.models.patients_all import all_patients
from src.ui import debtors_view as _dv
from src.ui.vivid_rows import PALETTE, TEXT_ON_VIVID, row_tag

CHUNK = 2000


def fill_all(panel):
    """Replace the shell tree with all patients; return count.
    The first chunk lands synchronously (small clinics see the
    whole list at once); the rest follow on after ticks."""
    tree = getattr(panel.app, "tree", None)
    if tree is None:
        return 0
    rows = all_patients()
    panel._all_generation = getattr(panel, "_all_generation", 0) + 1
    generation = panel._all_generation
    for i in tree.get_children():
        tree.delete(i)
    _dv.set_remain_column(tree, "", False)
    palette = name_colors(mode() == "dark")
    for idx, c in enumerate(palette):
        tree.tag_configure(f"name_{idx}", foreground=c,
                           font=("Segoe UI", 9, "bold"))
    tree.tag_configure("debt", foreground=debt_red(mode() == "dark"),
                       font=("Segoe UI", 9, "bold"))
    tree.tag_configure("longname", font=("Segoe UI", 8, "bold"))
    for i, bg in enumerate(PALETTE):
        tree.tag_configure(f"vivid{i}", background=bg,
                           foreground=TEXT_ON_VIVID)
    owing = debtor_files()  # one grouped query, red debt names
    has_remain = "remain" in tree["columns"]

    def insert_chunk(start):
        if generation != getattr(panel, "_all_generation", None):
            return  # superseded by a newer fill/search
        if not getattr(panel, "show_all", False):
            return
        for i in range(start, min(start + CHUNK, len(rows))):
            r = rows[i]
            values = (r["file_number"], r["full_name"],
                      r["mobile1"] or "")
            if has_remain:
                values += ("",)
            tags = [row_tag(i), f"name_{i % len(palette)}"]
            if r["file_number"] in owing:
                tags.append("debt")
            if len(r["full_name"] or "") > 26:
                tags.append("longname")
            tree.insert("", "end", values=values, tags=tuple(tags))
        nxt = start + CHUNK
        if nxt < len(rows):
            tree.after(1, insert_chunk, nxt)

    insert_chunk(0)
    return len(rows)


def cancel_fill(panel):
    """Stop any in-flight chunked fill (toggle off / search)."""
    panel._all_generation = getattr(panel, "_all_generation", 0) + 1


def fill_all_with_count(panel):
    from src.config.strings_r78a import tr as _tr78
    count = fill_all(panel)
    panel.lbl_count.config(text=_tr78(
        "patients.show_all_count", panel.lang).format(count=count))


def show_all_off(panel):
    """Leave show-all (button/count/chunked fill reset)."""
    from src.config.strings_r78a import tr as _tr78
    from src.config.theme import current
    panel.show_all = False
    cancel_fill(panel)
    th = current()
    panel.btn_show_all.config(text=_tr78("patients.show_all", panel.lang),
                              bg=th["panel"], fg=th["text"])
    panel.lbl_count.config(text="")


def toggle_show_all(panel):
    """ON: every live patient by file number (no cap) + count.
    OFF: back to the normal search/list behaviour exactly.
    Mutually exclusive with the balances view."""
    from src.config.strings_r78a import tr as _tr78
    from src.config.theme import finance_tokens, mode
    if panel.show_all:
        show_all_off(panel)
        panel._on_search()
        return
    if panel.debtors_only:
        panel.toggle_debtors()  # restores the normal list first
    panel.show_all = True
    fin = finance_tokens(mode() == "dark")
    panel.btn_show_all.config(
        text=_tr78("patients.show_all_on", panel.lang),
        bg=fin["accent"], fg=fin["btn_text"])
    fill_all_with_count(panel)
