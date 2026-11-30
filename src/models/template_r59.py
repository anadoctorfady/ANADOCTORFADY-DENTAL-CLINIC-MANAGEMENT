"""Round 59: owner-ordered template additions + EN fix.

Seeds in specialties.json / phrases_seed.json: the كهلي EN is now
"chronic periodontitis" (was the round-58 inferred "Geriatric
periodontitis"); 10 caries classes I-VI in general/diagnosis (his
surface words: mesial انسي / distal وحشي / buccal دهليزي / palatal
حنكي; I and VI carry no qualifier); filling + X-ray types in
general/procedures. Three asked items already existed, so no
duplicate is added: "حشوة مؤقتة" was already a seed; "حشوة
تجميلية" is renamed to his word "حشوة كمبوزت"; "صورة أشعة
بانورامية" is renamed to "أشعة بانورامية". Migration (round-49/58
pattern): exact-match renames/adds only, numbered copies match on
the cleaned text, collisions delete the stale row, user rows never
touched, idempotent; the 16 new seeds are INSERTed (ensure_tables
seeds only an empty table).
"""
import json
from pathlib import Path

from src.models.database import get_connection
from src.models.template_cleanup import OVERRIDES_FILE, clean_text

# (category, old text) -> new text, for reusable_phrases.
PHRASE_RENAMES = {
    ("procedure", "حشوة تجميلية"): "حشوة كمبوزت",
    ("service", "صورة أشعة بانورامية"): "أشعة بانورامية",
    ("service", "Panoramic X-ray"): "Panoramic radiograph",
}
# (specialty, category, old ar) -> (new ar, new en or None).
SPECIALTY_RENAMES = {
    ("general", "procedures", "حشوة تجميلية"): ("حشوة كمبوزت", None),
    ("general", "procedures", "صورة أشعة بانورامية"):
        ("أشعة بانورامية", "Panoramic radiograph"),
}
# (specialty, category, text_ar, old en, new en): EN-only fix.
SPECIALTY_EN_FIX = ("periodontics", "diagnosis",
                    "التهاب أنسجة داعمة حول السن كهلي",
                    "Geriatric periodontitis", "chronic periodontitis")
CARIES = [
    ("تسوس صنف أول", "Class I caries"),
    ("تسوس صنف ثانٍ انسي", "Class II caries, mesial"),
    ("تسوس صنف ثانٍ وحشي", "Class II caries, distal"),
    ("تسوس صنف ثالث انسي", "Class III caries, mesial"),
    ("تسوس صنف ثالث وحشي", "Class III caries, distal"),
    ("تسوس صنف رابع انسي", "Class IV caries, mesial"),
    ("تسوس صنف رابع وحشي", "Class IV caries, distal"),
    ("تسوس صنف خامس دهليزي", "Class V caries, buccal"),
    ("تسوس صنف خامس حنكي", "Class V caries, palatal"),
    ("تسوس صنف سادس", "Class VI caries"),
]
NEW_TREATMENTS = [
    ("حشوة زجاجية أيونية", "Glass ionomer filling"),
    ("حشوة خزفية", "Ceramic filling (inlay/onlay)"),
    ("أشعة ذروية", "Periapical radiograph"),
    ("أشعة عضّية", "Bitewing radiograph"),
    ("أشعة مقطعية مخروطية CBCT", "CBCT scan"),
    ("أشعة إطباقية", "Occlusal radiograph"),
]
SPECIALTY_ADDS = ([("general", "diagnosis", en, ar) for ar, en in CARIES]
                  + [("general", "procedures", en, ar)
                     for ar, en in NEW_TREATMENTS])
# Override keys are (category, en, ar). The composite rename moves
# only the Arabic side; the panoramic rename moves both sides.
OVERRIDE_AR_RENAMES = {(c, o): n for (c, o), n in PHRASE_RENAMES.items()}
OVERRIDE_AR_RENAMES.update(
    {(c, o): n[0] for (_s, c, o), n in SPECIALTY_RENAMES.items()})
OVERRIDE_FULL_RENAMES = {
    (cat, "Panoramic X-ray", "صورة أشعة بانورامية"):
        ("Panoramic radiograph", "أشعة بانورامية")
    for cat in ("procedure", "procedures")
}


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
    conn.commit()
    if own:
        conn.close()
    return changed


def apply_specialty_edits(conn):
    """Rename stored built-in specialty rows, fix the كهلي EN text,
    and insert the 16 new seeds; returns rows changed."""
    changed = 0
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, specialty, category, text_en, text_ar "
            "FROM specialty_templates WHERE is_custom=0")]
    except Exception:
        return 0
    for r in rows:
        ar = r["text_ar"] or ""
        en = r["text_en"] or ""
        key = (r["specialty"], r["category"], ar)
        ckey = (r["specialty"], r["category"], clean_text(ar))
        pair = SPECIALTY_RENAMES.get(key) or SPECIALTY_RENAMES.get(ckey)
        if pair is not None:
            new_ar, new_en = pair
            if new_ar == ar and (new_en is None or new_en == en):
                continue
            clash = conn.execute(
                "SELECT id FROM specialty_templates WHERE specialty=? AND category=? "
                "AND text_en=? AND text_ar=? AND id<>?",
                (r["specialty"], r["category"],
                 new_en if new_en is not None else en, new_ar, r["id"])).fetchone()
            if clash:
                conn.execute("DELETE FROM specialty_templates WHERE id=?", (r["id"],))
            elif new_en is None:
                conn.execute("UPDATE specialty_templates SET text_ar=? WHERE id=?",
                             (new_ar, r["id"]))
            else:
                conn.execute("UPDATE specialty_templates SET text_ar=?, text_en=? "
                             "WHERE id=?", (new_ar, new_en, r["id"]))
            changed += 1
            continue
        sp, cat, fix_ar, old_en, new_en = SPECIALTY_EN_FIX
        if (r["specialty"], r["category"], ar) == (sp, cat, fix_ar) \
                and en == old_en:
            clash = conn.execute(
                "SELECT id FROM specialty_templates WHERE specialty=? AND category=? "
                "AND text_en=? AND text_ar=? AND id<>?",
                (sp, cat, new_en, fix_ar, r["id"])).fetchone()
            if clash:
                conn.execute("DELETE FROM specialty_templates WHERE id=?", (r["id"],))
            else:
                conn.execute("UPDATE specialty_templates SET text_en=? WHERE id=?",
                             (new_en, r["id"]))
            changed += 1
    for sp, cat, en, ar in SPECIALTY_ADDS:
        cur = conn.execute(
            "INSERT OR IGNORE INTO specialty_templates"
            "(specialty,category,text_en,text_ar,is_custom) VALUES(?,?,?,?,0)",
            (sp, cat, en, ar))
        changed += cur.rowcount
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
            cat, en, ar = o.get("category") or "", o.get("en") or "", o.get("ar") or ""
            full = OVERRIDE_FULL_RENAMES.get((cat, en, ar))
            if full is not None:
                o = {**o, "en": full[0], "ar": full[1]}
                changed += 1
            else:
                new = OVERRIDE_AR_RENAMES.get((cat, ar))
                if new is not None and ar != new:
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

