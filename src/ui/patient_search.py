"""Advanced patient search panel (r16; balances/show-all r78).

Left column under quick-search: five fields + Search/Clear;
criteria read by App.load_patients via get_criteria.
"""
import tkinter as tk
from src.config.strings import t
from src.config.strings_r16_patients import tr as _tr16
from src.config.strings_r18_patients import tr as _tr18
from src.config.strings_r73 import tr as _tr73
from src.config.strings_r78a import tr as _tr78
from src.config.theme import current, mode, name_colors, debt_red, credit_color, finance_tokens
from src.models.patient_balances import balance_rows
from src.ui import debtors_view as _dv
from src.ui import patient_list_all as _all
from src.ui.rounded import rounded_button; from src.ui.zebra import zebra_tree
from src.ui.rounded_widgets import RoundedEntry


class AdvancedSearchPanel(tk.Frame):
    def __init__(self, parent, app, on_search, **kw):
        th = current()
        super().__init__(parent, bg=th["list_bg"], **kw)
        self.app = app; self.lang = getattr(app, "lang", "en")
        self._on_search = on_search
        tk.Label(self, text=_tr16("search.advanced", self.lang),
                 bg=th["list_bg"], fg=th["text"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 4))
        # Each entry lives INSIDE its label row (packing an entry
        # created with parent=self into the row would lay it out in
        # the panel instead -- the staircase bug seen in shot r16_01).
        for key, attr in (("search.first", "e_first"), ("search.father", "e_father"), ("search.grandfather", "e_grand"), ("search.family", "e_family"), ("search.phone", "e_phone")):
            row = tk.Frame(self, bg=th["list_bg"]); row.pack(fill="x", pady=1)
            tk.Label(row, text=_tr18(key, self.lang), bg=th["list_bg"], fg=th["text"], font=("Segoe UI", 9), width=14, anchor="w").pack(side="left")
            w = RoundedEntry(row, font=("Segoe UI", 9)); w.pack(side="left", fill="x", expand=True); w.bind("<Return>", lambda e: self._on_search()); setattr(self, attr, w)
        btns = tk.Frame(self, bg=th["list_bg"]); btns.pack(fill="x", pady=4)
        rounded_button(btns, text=_tr16("search.btn", self.lang),
                       bg=th["accent"], fg="white",
                       font=("Segoe UI", 9, "bold"), padx=14,
                       command=self._search_clicked).pack(side="left", padx=(0, 6))
        rounded_button(btns, text=_tr16("search.clear", self.lang),
                       bg=th["panel"], fg=th["text"],
                       font=("Segoe UI", 9), padx=14,
                       command=self.clear).pack(side="left")
        # /73/78: Balances toggle. ON = every non-deleted
        # patient with a NON-ZERO balance: debtors (red) AND
        # prepaid/credit (teal + mark, signed amount) -- credit
        # is never hidden. Sort toggle: most-indebted first
        # (remaining DESC, credit last); default file-number.
        # Show-all (r78): every patient by file number, no cap,
        # with count. The two views are mutually exclusive.
        self.debtors_only = False
        self.debtors_sort_by_debt = False
        self.show_all = False
        row = tk.Frame(self, bg=th["list_bg"]); row.pack(fill="x", pady=(4, 0))
        self.btn_debtors = rounded_button(
            row, text=_tr78("patients.balances_only", self.lang),
            bg=th["panel"], fg=th["text"], font=("Segoe UI", 9), padx=14,
            command=self.toggle_debtors)
        self.btn_debtors.pack(side="left", fill="x", expand=True)
        self.btn_sort_debt = rounded_button(
            row, text=_tr73("patients.debtors_sort_debt", self.lang),
            bg=th["panel"], fg=th["text"], font=("Segoe UI", 9), padx=14,
            command=self.toggle_sort_debt, state="disabled")
        self.btn_sort_debt.pack(side="left", fill="x", expand=True, padx=(6, 0))
        row2 = tk.Frame(self, bg=th["list_bg"]); row2.pack(fill="x", pady=(4, 0))
        self.btn_show_all = rounded_button(
            row2, text=_tr78("patients.show_all", self.lang),
            bg=th["panel"], fg=th["text"], font=("Segoe UI", 9), padx=14,
            command=self.toggle_show_all)
        self.btn_show_all.pack(side="left", fill="x", expand=True)
        self.lbl_count = tk.Label(row2, text="", bg=th["list_bg"],
                                  fg=th["muted"], font=("Segoe UI", 9, "bold"))
        self.lbl_count.pack(side="left", padx=(8, 0))
        self._wrap_load_patients()
        tk.Label(self, text=_tr16("search.hint", self.lang),
                 bg=th["list_bg"], fg=th["muted"],
                 font=("Segoe UI", 8), wraplength=340,
                 justify="left").pack(anchor="w", pady=(2, 0))

    def get_criteria(self):
        """Non-empty criteria as {first, father, grand, family, phone}."""
        out = {}
        for key, w in (("first", self.e_first), ("father", self.e_father), ("grand", self.e_grand), ("family", self.e_family), ("phone", self.e_phone)):
            v = w.get().strip()
            if v: out[key] = v
        return out

    def clear(self):
        """Empty all fields and refresh the list (open patient only)."""
        for w in (self.e_first, self.e_father, self.e_grand, self.e_family, self.e_phone): w.delete(0, tk.END)
        self._search_clicked()

    # --- debtors-only filter --------------------------------

    def _search_clicked(self):
        """Search/Clear: refresh, re-apply balances if ON."""
        if self.show_all:
            self._show_all_off()
        self._on_search()
        if self.debtors_only:
            self._fill_debtors()

    def _wrap_load_patients(self):
        """Wrap app.load_patients ONCE so balances/show-all
        survive shell refreshes; OFF = pure pass-through."""
        app = self.app
        if app is None or not hasattr(app, "load_patients"):
            return
        if getattr(app, "_load_patients_base", None) is not None:
            return  # already wrapped by an earlier panel (rebuild)
        app._load_patients_base = app.load_patients

        def _wrapped(*a, **k):
            app._load_patients_base(*a, **k)
            panel = getattr(app, "adv_search", None)
            if panel is not None and getattr(panel, "debtors_only", False):
                panel._fill_debtors()
            elif panel is not None and getattr(panel, "show_all", False):
                q = app.search_var.get().strip() if hasattr(app, "search_var") else ""
                if q or panel.get_criteria():
                    panel._show_all_off()  # typing a search exits show-all
                else:
                    panel._fill_all()

        app.load_patients = _wrapped

    def debtor_rows(self):
        """Non-zero balances file ASC: debtors AND credit (r78)."""
        return balance_rows()

    def _fill_debtors(self):
        """Fill the tree with balances (debt red, credit teal +
        mark, signed amount); file ASC or most-indebted."""
        tree = getattr(self.app, "tree", None)
        if tree is None:
            return
        for i in tree.get_children(): tree.delete(i)
        _dv.set_remain_column(tree, _tr73("patients.debtors_remaining", self.lang), True)
        palette = name_colors(mode() == "dark")
        for idx, c in enumerate(palette):
            tree.tag_configure(f"name_{idx}", foreground=c,
                               font=("Segoe UI", 9, "bold"))
        # debt rows red; credit rows teal (credit_color).
        tree.tag_configure("debt", foreground=debt_red(mode() == "dark"),
                           font=("Segoe UI", 9, "bold"))
        tree.tag_configure("credit", foreground=credit_color(mode() == "dark"),
                           font=("Segoe UI", 9, "bold"))
        # G: long names shrink a point instead of clipping.
        tree.tag_configure("longname", font=("Segoe UI", 8, "bold"))
        rows = self.debtor_rows()
        if self.debtors_sort_by_debt: rows.sort(key=lambda r: r["remaining"], reverse=True)
        has_remain = "remain" in tree["columns"]
        for i, r in enumerate(rows):
            credit = r.get("is_credit", r["remaining"] < 0)
            name = _dv.credit_name(r["full_name"], self.lang) if credit else r["full_name"]
            values = (r["file_number"], name, r["mobile1"] or "")
            if has_remain: values += (_dv.format_signed(r["remaining"]),)
            tags = (f"name_{i % len(palette)}", "credit" if credit else "debt") + \
                (("longname",) if len(name or "") > 26 else ())
            tree.insert("", "end", values=values, tags=tags)
        zebra_tree(tree)

    def toggle_sort_debt(self):
        """Flip sort: file ASC or remaining DESC (credit last)."""
        self.debtors_sort_by_debt = not self.debtors_sort_by_debt
        key = "patients.debtors_sort_debt_on" if self.debtors_sort_by_debt else "patients.debtors_sort_debt"
        self.btn_sort_debt.config(text=_tr73(key, self.lang))
        if self.debtors_only: self._fill_debtors()

    def toggle_debtors(self):
        """Flip balances ON/OFF (ON: finance accent pair, sort
        enabled; OFF: normal list, remain column hidden)."""
        th = current()
        self.debtors_only = not self.debtors_only
        if self.debtors_only:
            if self.show_all: self._show_all_off()
            fin = finance_tokens(mode() == "dark")
            self.btn_debtors.config(text=_tr78("patients.balances_only_on", self.lang), bg=fin["accent"], fg=fin["btn_text"])
            self.btn_sort_debt.config(state="normal")
            self._fill_debtors()
        else:
            self.btn_debtors.config(text=_tr78("patients.balances_only", self.lang), bg=th["panel"], fg=th["text"])
            self.btn_sort_debt.config(state="disabled")
            _dv.set_remain_column(getattr(self.app, "tree", None), "", False)
            self._on_search()

    # show-all delegates (logic in patient_list_all).
    def _fill_all(self): _all.fill_all_with_count(self)
    def _show_all_off(self): _all.show_all_off(self)
    def toggle_show_all(self): _all.toggle_show_all(self)
