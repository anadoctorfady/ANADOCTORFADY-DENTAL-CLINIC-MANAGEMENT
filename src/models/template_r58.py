"""Round 58 section C: owner-ordered template text edits.

The seed texts were renamed/deleted in phrases_seed.json and
specialties.json; this module migrates STORED rows the same way
(the round-49 template_cleanup pattern): a stored row whose text
EXACTLY matches an old seed text is renamed to the new text, and
a stored row exactly matching a removed seed text is deleted.
User-edited rows (any other text) are never touched. Idempotent.

- reusable_phrases: keyed by (category, text); UNIQUE collision
  deletes the stale row instead of renaming it. A stored row
  carrying a stray tooth number on an OLD seed text (the round-49
  shape, e.g. "… ٤٦ الأمامي") is matched on its CLEANED text and
  renamed too: the round-49 pass only rewrites to a CURRENT seed,
  so without this the numbered copy of a renamed seed would
  survive both passes.
- specialty_templates: keyed by (specialty, category, text_ar),
  built-in rows only (is_custom=0); the EN text is unchanged by
  the renames, so only text_ar moves. Numbered copies match on
  the cleaned Arabic text, as for phrases. The NEW periodontics pair
  is INSERTed (INSERT OR IGNORE): ensure_tables seeds only an
  empty table, so existing clinics would never receive it.
- overrides (user_templates.json): keys are re-keyed like round
  49 (an override keyed by a renamed seed still applies). An
  override keyed by a DELETED seed text is left alone -- user
  data; it simply never matches again.
"""
import json
from pathlib import Path

from src.models.database import get_connection
from src.models.template_cleanup import OVERRIDES_FILE, clean_text

PHRASE_RENAMES = {
    ("complaint", "ألم مستمر في السن الأمامي"): "ألم مستمر في السن",
    ("diagnosis", "التهاب دواعم السن"): "التهاب الأنسجة الداعمة حول السن",
    ("diagnosis", "التهاب لب السن"): "التهاب لب",
    ("procedure", "حشوة ملغم"): "حشوة أملغم",
}
SPECIALTY_RENAMES = {
    ("endodontics", "complaint", "خراج لثوي بجانب السن"): "خراج بجانب السن",
    ("oral_surgery", "diagnosis", "التهاب السنخ الجاف"): "التهاب سنخ جاف",
    ("endodontics", "diagnosis", "التهاب لب غير قابل للعكس"): "التهاب لب غير ردود",
    ("endodontics", "diagnosis", "التهاب لب قابل للعكس"): "التهاب لب ردود",
    ("periodontics", "diagnosis", "التهاب دواعم السن"): "التهاب الأنسجة الداعمة حول السن",
    ("periodontics", "diagnosis", "التهاب دواعم عدواني"): "التهاب أنسجة داعمة حول السن شبابي",
    ("pediatric", "procedures", "ساد الشقوق"): "تطبيق مادة سادة لاصقة",
}
SPECIALTY_DELETES = {
    ("oral_surgery", "symptoms", "السنخ الجاف"),
    ("endodontics", "symptoms", "ألم لب غير قابل للعكس"),
    ("prosthodontics", "symptoms", "فقدان البعد العمودي"),
}
SPECIALTY_ADDS = [
    ("periodontics", "diagnosis", "chronic periodontitis",
     "التهاب أنسجة داعمة حول السن كهلي"),
]
# Override keys carry (category, en, ar) but no specialty; every
# old Arabic text below is unique per category across both seed
# files (the دواعم السن pair appears twice with the same target),
# so (category, old ar) re-keys them all.
OVERRIDE_RENAMES = {(c, o): n for (c, o), n in PHRASE_RENAMES.items()}
OVERRIDE_RENAMES.update(
    {(c, o): n for (_s, c, o), n in SPECIALTY_RENAMES.items()})


def apply_phrase_edits(conn=None):
    """Rename stored reusable_phrases rows; returns rows changed."""
    own = conn is None
    if own:
        conn = get_connection()
    changed = 0
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, category, text FROM reusable_phrases")]
    except Exception:
        if own:
            conn.close()
        return 0
    for r in rows:
        text = r["text"] or ""
        new = PHRASE_RENAMES.get((r["category"], text))
        if new is None:
            # Numbered copy of an old seed: match on the cleaned text.
            new = PHRASE_RENAMES.get((r["category"], clean_text(text)))
        if new is None or new == text:
            continue
        clash = conn.execute(
            "SELECT id FROM reusable_phrases WHERE category=? AND text=? AND id<>?",
            (r["category"], new, r["id"])).fetchone()
        if clash:
            conn.execute("DELETE FROM reusable_phrases WHERE id=?", (r["id"],))
        else:
            conn.execute("UPDATE reusable_phrases SET text=? WHERE id=?",
                         (new, r["id"]))
        changed += 1
    # Always commit: even a 0-row INSERT OR IGNORE opens a write
    # transaction on the caller's connection; leaving it open
    # locks later writers on the same database file.
    conn.commit()
    if own:
        conn.close()
    return changed


def apply_specialty_edits(conn):
    """Rename/delete stored built-in specialty rows + insert the
    new periodontics pair; returns rows changed."""
    changed = 0
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, specialty, category, text_en, text_ar "
            "FROM specialty_templates WHERE is_custom=0")]
    except Exception:
        return 0
    for r in rows:
        ar = r["text_ar"] or ""
        key = (r["specialty"], r["category"], ar)
        # Numbered copies match on the cleaned Arabic text.
        ckey = (r["specialty"], r["category"], clean_text(ar))
        if key in SPECIALTY_DELETES or ckey in SPECIALTY_DELETES:
            conn.execute("DELETE FROM specialty_templates WHERE id=?", (r["id"],))
            changed += 1
            continue
        new = SPECIALTY_RENAMES.get(key) or SPECIALTY_RENAMES.get(ckey)
        if new is None or new == ar:
            continue
        clash = conn.execute(
            "SELECT id FROM specialty_templates WHERE specialty=? AND category=? "
            "AND text_en=? AND text_ar=? AND id<>?",
            (r["specialty"], r["category"], r["text_en"] or "", new, r["id"])).fetchone()
        if clash:
            conn.execute("DELETE FROM specialty_templates WHERE id=?", (r["id"],))
        else:
            conn.execute("UPDATE specialty_templates SET text_ar=? WHERE id=?",
                         (new, r["id"]))
        changed += 1
    for sp, cat, en, ar in SPECIALTY_ADDS:
        cur = conn.execute(
            "INSERT OR IGNORE INTO specialty_templates"
            "(specialty,category,text_en,text_ar,is_custom) VALUES(?,?,?,?,0)",
            (sp, cat, en, ar))
        changed += cur.rowcount
    # Always commit (see apply_phrase_edits): never leave a write
    # transaction open on the caller's connection.
    conn.commit()
    return changed


def apply_override_edits(path=None):
    """Re-key overrides pointing at a renamed seed text; returns
    keys changed (delete-keyed overrides are left alone)."""
    path = Path(path) if path else OVERRIDES_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        ovs = data.get("overrides", []) if isinstance(data, dict) else []
    except Exception:
        return 0
    out, seen, changed = [], set(), 0
    for o in ovs:
        if isinstance(o, dict):
            new = OVERRIDE_RENAMES.get((o.get("category") or "", o.get("ar") or ""))
            if new is not None and o.get("ar") != new:
                o = {**o, "ar": new}
                changed += 1
            key = (o.get("category"), o.get("en"), o.get("ar"))
            if key in seen:
                continue  # two old keys renamed to one seed: keep first
            seen.add(key)
        out.append(o)
    if changed:
        path.write_text(json.dumps({"overrides": out}, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    return changed


def run_all_r58(conn=None):
    """All three r58 passes; returns (phrases, specialty, overrides)."""
    own = conn is None
    if own:
        conn = get_connection()
    try:
        p = apply_phrase_edits(conn)
        s = apply_specialty_edits(conn)
    finally:
        if own:
            conn.close()
    return p, s, apply_override_edits()
