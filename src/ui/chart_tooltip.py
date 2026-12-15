"""Treated-tooth history text for the chart: ALL entries for a
tooth (procedures, diagnoses, every financial stage/payment),
newest first; tooltip + double-click popup. <200 lines."""
import tkinter as tk

from src.config.theme import current
from src.ui.rounded import rounded_button
from src.ui.rounded_lists import RoundedText
from src.models.database import get_connection

_SOURCES = (("procedures", "procedure_done", "procedure"),
            ("diagnoses", "diagnosis", "diagnosis"))
_L = {  # bilingual literals (this module owns no strings file)
    "en": {"title": "Tooth {n} - treatment history",
           "none": "No recorded procedures for this tooth.",
           "diag": "[Diagnosis] ", "close": "Close",
           "money": "[Payment] total {total:,.0f}, "
                    "paid {paid:,.0f}, remaining {rem:,.0f}"},
    "ar": {"title": "السن {n} - سجل العلاج",
           "none": "لا توجد إجراءات مسجلة لهذا السن.",
           "diag": "[تشخيص] ", "close": "إغلاق",
           "money": "[دفعة] الإجمالي {total:,.0f}، "
                    "المدفوع {paid:,.0f}، المتبقي {rem:,.0f}"},
}


def _lang(lang):
    return _L.get(lang) or _L["en"]


def tooth_history(patient_file, tooth):
    """All saved procedure/diagnosis entries for ONE tooth,
    newest first: [{date, text, kind}], kind procedure|diagnosis.
    A row counts when `tooth` is in its comma-joined tooth_number
    list (exact token match, so tooth 1 never matches 11/16)."""
    tooth = str(tooth)
    if not patient_file or not tooth:
        return []
    out = []
    try:
        conn = get_connection(); cur = conn.cursor()
        for table, col, kind in _SOURCES:
            cur.execute(f"SELECT id, visit_date, tooth_number, {col} "
                        f"FROM {table} WHERE patient_file=?",
                        (patient_file,))
            for rid, date, raw, text in cur.fetchall():
                teeth = [n.strip() for n in str(raw or "").split(",")]
                if tooth in teeth and str(text or "").strip():
                    out.append({"id": rid, "date": str(date or ""),
                                "text": str(text).strip(), "kind": kind})
        # ALL financial stages for this tooth (owner 2026-12-14):
        # every session + standalone payment whose tooth list
        # contains the tooth, never only the latest.
        cur.execute("SELECT id, visit_date, tooth_number, "
                    "total_cost, paid_amount, remaining, note "
                    "FROM financials WHERE patient_file=?",
                    (patient_file,))
        for rid, date, raw, tot, paid, rem, note in cur.fetchall():
            teeth = [n.strip() for n in str(raw or "").split(",")]
            if tooth in teeth:
                out.append({"id": rid, "date": str(date or ""),
                            "text": str(note or "").strip(),
                            "kind": "money",
                            "total": float(tot or 0),
                            "paid": float(paid or 0),
                            "remaining": float(rem or 0)})
        conn.close()
    except Exception:
        return []
    out.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
    return out


def treated_details(patient_file):
    """{tooth: [entries newest first]} for every treated tooth of
    this patient ({} when the patient has none) -- the chart's
    per-tooth text source for tooltips, badges and popups."""
    if not patient_file:
        return {}
    details = {}
    try:
        conn = get_connection(); cur = conn.cursor()
        teeth = set()
        for table in ("procedures", "diagnoses", "financials"):
            cur.execute(f"SELECT tooth_number FROM {table} "
                        "WHERE patient_file=?", (patient_file,))
            for (raw,) in cur.fetchall():
                teeth.update(n.strip() for n in str(raw or "").split(",")
                             if n.strip())
        conn.close()
    except Exception:
        return {}
    for tooth in sorted(teeth):
        entries = tooth_history(patient_file, tooth)
        if entries:
            details[tooth] = entries
    return details


def format_history(tooth, entries, lang="en"):
    """Header + one 'date - text' line per entry (ALL entries)."""
    s = _lang(lang)
    lines = [s["title"].format(n=tooth)]
    if not entries:
        lines.append(s["none"])
    for e in entries:
        if e.get("kind") == "money":
            line = s["money"].format(total=e.get("total", 0),
                                     paid=e.get("paid", 0),
                                     rem=e.get("remaining", 0))
            if e.get("text"):
                line += " - " + e["text"]
            lines.append(f"{e.get('date', '')} - {line}")
            continue
        prefix = s["diag"] if e.get("kind") == "diagnosis" else ""
        lines.append(f"{e.get('date', '')} - {prefix}{e.get('text', '')}")
    return "\n".join(lines)


def tooltip_text(patient_file, tooth, lang="en"):
    """Hover-tooltip content: the tooth's full procedure history."""
    return format_history(tooth, tooth_history(patient_file, tooth), lang)


def popup_text(patient_file, tooth, lang="en"):
    """Click-popup content: same full history as the tooltip."""
    return format_history(tooth, tooth_history(patient_file, tooth), lang)


class ToothTooltip:
    """One reusable hover tooltip Toplevel (chart-owned)."""

    def __init__(self, master):
        self.master = master
        self.win = None

    def show(self, x, y, text):
        self.hide()
        th = current()
        try:
            win = tk.Toplevel(self.master)
        except Exception:
            return
        win.overrideredirect(True)
        win.geometry(f"+{int(x) + 14}+{int(y) + 18}")
        tk.Label(win, text=text, bg=th["panel"], fg=th["text"],
                 justify="left", relief="solid", borderwidth=1,
                 font=("Segoe UI", 9), padx=8, pady=6).pack()
        self.win = win

    def hide(self):
        if self.win is not None:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


def open_history_popup(parent, tooth, entries, lang="en"):
    """Small popup listing one tooth's procedures with dates.
    Returns the Toplevel (None when there is nothing to show)."""
    if not entries:
        return None
    s = _lang(lang)
    th = current()
    win = tk.Toplevel(parent)
    win.title(s["title"].format(n=tooth))
    win.configure(bg=th["bg"])
    # Rounded wrappers only (round-13/21 rule: no bare tk.Text /
    # tk.Button in src/ui -- test_rounded_all_static guards it).
    txt = RoundedText(win, width=52, height=min(max(len(entries) + 2, 4), 14),
                      bg=th["panel"], fg=th["text"], font=("Segoe UI", 10),
                      wrap="word")
    txt.pack(fill="both", expand=True, padx=10, pady=10)
    txt.insert("1.0", format_history(tooth, entries, lang))
    txt.configure(state="disabled")
    rounded_button(win, text=s["close"], command=win.destroy,
                   bg=th["card"], fg=th["text"]).pack(pady=(0, 10))
    return win
