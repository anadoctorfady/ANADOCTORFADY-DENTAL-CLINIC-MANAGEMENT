"""Round 59 template additions + EN fix: seed texts exact (10 caries
classes I-VI, 6 new filling/X-ray types, composite + panoramic
renames, كهلي EN now "chronic periodontitis") and the stored-row
migration (round-49/58 pattern): new seeds INSERTed into non-empty
DBs, exact-match renames only, user rows untouched, collisions
delete the stale row, idempotent. Three asked items already existed,
so no duplicate is added ("حشوة مؤقتة" was a seed; "حشوة تجميلية"
-> "حشوة كمبوزت"; "صورة أشعة بانورامية" -> "أشعة بانورامية").
"""
import json, sqlite3
from pathlib import Path

from src.models import phrases, specialty_templates as tpl
from src.models import template_r59 as r59
from src.models.database import get_connection
from src.models.template_cleanup import OVERRIDES_FILE as TC_OVERRIDES

DATA = Path(__file__).resolve().parent.parent / "src" / "data"



def _spec_pairs():
    spec = json.loads((DATA / "specialties.json").read_text(encoding="utf-8"))
    return [(sp["id"], cat, ph.get("ar", ""), ph.get("en", ""))
            for sp in spec["specialties"]
            for cat, items in sp["phrases"].items() for ph in items]


def test_seed_texts_exact_r59():
    pairs = _spec_pairs()
    gen_diag = [(a, e) for (s, c, a, e) in pairs if s == "general" and c == "diagnosis"]
    gen_proc = [(a, e) for (s, c, a, e) in pairs if s == "general" and c == "procedures"]
    for ar, en in r59.CARIES:
        assert (ar, en) in gen_diag, (ar, en)
    for ar, en in r59.NEW_TREATMENTS:
        assert (ar, en) in gen_proc, (ar, en)
    # Renames: old gone, new present (specialty seeds).
    assert ("حشوة تجميلية", "Composite filling") not in gen_proc
    assert ("حشوة كمبوزت", "Composite filling") in gen_proc
    assert ("صورة أشعة بانورامية", "Panoramic X-ray") not in gen_proc
    assert ("أشعة بانورامية", "Panoramic radiograph") in gen_proc
    # Already-existed items appear exactly once -- never duplicated.
    assert gen_proc.count(("حشوة مؤقتة", "Temporary filling")) == 1
    assert gen_proc.count(("حشوة كمبوزت", "Composite filling")) == 1
    assert gen_proc.count(("أشعة بانورامية", "Panoramic radiograph")) == 1
    assert ("حشوة أملغم", "Amalgam filling") not in gen_proc  # amalgam lives in the phrases pool only
    # EN fix: no "Geriatric" anywhere; chronic with the كهلي Arabic.
    assert not any(e == "Geriatric periodontitis" for (_s, _c, _a, e) in pairs)
    assert ("التهاب أنسجة داعمة حول السن كهلي", "chronic periodontitis") in [
        (a, e) for (_s, _c, a, e) in pairs]
    # No duplicate seed pairs within one (specialty, category) -- the
    # same phrase legitimately recurs across specialties.
    for s, c in {(s, c) for (s, c, _a, _e) in pairs}:
        sub = [(a, e) for (s2, c2, a, e) in pairs if s2 == s and c2 == c]
        assert len(sub) == len(set(sub)), (s, c)
    # phrases_seed.json: renames only, counts unchanged.
    phr = json.loads((DATA / "phrases_seed.json").read_text(encoding="utf-8"))
    assert "حشوة تجميلية" not in phr["procedure"]
    assert "حشوة كمبوزت" in phr["procedure"]
    assert "صورة أشعة بانورامية" not in phr["service"]
    assert "Panoramic X-ray" not in phr["service"]
    assert "أشعة بانورامية" in phr["service"]
    assert "Panoramic radiograph" in phr["service"]
    assert phr["procedure"].count("حشوة مؤقتة") == 1
    assert phr["procedure"].count("حشوة أملغم") == 1  # amalgam: phrases pool only, never duplicated
    for cat, items in phr.items():
        assert len(items) == len(set(items)), cat


def _mem():
    conn = sqlite3.connect(":memory:"); conn.row_factory = sqlite3.Row; return conn


def _pairs(conn):
    return [(r["specialty"], r["category"], r["text_en"], r["text_ar"])
            for r in conn.execute("SELECT * FROM specialty_templates")]


def test_migration_specialty_r59():
    conn = _mem()
    tpl.ensure_tables(conn)  # seeds all built-in pairs (new seeds)
    ins = ("INSERT INTO specialty_templates(specialty,category,text_en,text_ar,is_custom)"
           " VALUES(?,?,?,?,?)")
    # ADDs: remove all 16; the migration must re-insert them into a
    # non-empty table (ensure_tables seeds only an empty table).
    for sp, cat, en, ar in r59.SPECIALTY_ADDS:
        conn.execute("DELETE FROM specialty_templates WHERE specialty=? AND category=? AND text_en=? AND text_ar=?", (sp, cat, en, ar))
    # Rename path: drop the new rows, leave only their old texts.
    conn.execute("DELETE FROM specialty_templates WHERE specialty='general' AND category='procedures' AND text_ar='حشوة كمبوزت'")
    conn.execute(ins, ("general", "procedures", "Composite filling", "حشوة تجميلية", 0))
    conn.execute("DELETE FROM specialty_templates WHERE specialty='general' AND category='procedures' AND text_ar='أشعة بانورامية'")
    conn.execute(ins, ("general", "procedures", "Panoramic X-ray", "صورة أشعة بانورامية", 0))
    # Numbered copy of an old seed (round-49 shape).
    conn.execute(ins, ("general", "procedures", "Composite filling", "حشوة تجميلية ١٦", 0))
    # EN fix: a stored row still carrying the old inferred EN.
    conn.execute("UPDATE specialty_templates SET text_en='Geriatric periodontitis' WHERE specialty='periodontics' AND category='diagnosis' AND text_ar='التهاب أنسجة داعمة حول السن كهلي'")
    # Collision: old + new both present -> old deleted.
    conn.execute(ins, ("general", "procedures", "Composite filling", "حشوة كمبوزت", 0))
    # Custom row with an old text: never touched.
    conn.execute(ins, ("general", "complaint", "My custom note", "حشوة تجميلية", 1))
    conn.commit()
    tpl.ensure_tables(conn)  # hook: apply_specialty_edits()
    pairs = _pairs(conn)
    for sp, cat, en, ar in r59.SPECIALTY_ADDS:
        assert (sp, cat, en, ar) in pairs, (sp, cat, en, ar)
        assert pairs.count((sp, cat, en, ar)) == 1, (sp, cat, en, ar)
    assert ("general", "procedures", "Composite filling", "حشوة كمبوزت") in pairs
    assert pairs.count(("general", "procedures", "Composite filling", "حشوة كمبوزت")) == 1
    assert not any(r["text_ar"] in ("حشوة تجميلية", "حشوة تجميلية ١٦") and not r["is_custom"] for r in conn.execute("SELECT * FROM specialty_templates"))
    assert ("general", "procedures", "Panoramic radiograph", "أشعة بانورامية") in pairs
    assert not any(a == "صورة أشعة بانورامية" for (_s, _c, _e, a) in pairs)
    assert ("periodontics", "diagnosis", "chronic periodontitis", "التهاب أنسجة داعمة حول السن كهلي") in pairs
    assert not any(e == "Geriatric periodontitis" for (_s, _c, e, _a) in pairs)
    custom = [r for r in conn.execute("SELECT * FROM specialty_templates") if r["is_custom"]]
    assert custom and custom[0]["text_ar"] == "حشوة تجميلية"
    snap = sorted((r["specialty"], r["category"], r["text_en"], r["text_ar"], r["is_custom"]) for r in conn.execute("SELECT * FROM specialty_templates"))
    tpl.ensure_tables(conn)  # second run: no-op
    rows2 = [dict(r) for r in conn.execute("SELECT * FROM specialty_templates")]
    assert sorted((r["specialty"], r["category"], r["text_en"], r["text_ar"], r["is_custom"]) for r in rows2) == snap
    conn.close()


def test_en_fix_collision_r59():
    """Old-EN row + new-EN row both stored: the old one is deleted,
    exactly one chronic row survives."""
    conn = _mem()
    tpl.ensure_tables(conn)
    ins = ("INSERT INTO specialty_templates(specialty,category,text_en,text_ar,is_custom)"
           " VALUES(?,?,?,?,?)")
    conn.execute(ins, ("periodontics", "diagnosis", "Geriatric periodontitis",
                       "التهاب أنسجة داعمة حول السن كهلي", 0))
    conn.commit()
    tpl.ensure_tables(conn)
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM specialty_templates WHERE text_ar='التهاب أنسجة داعمة حول السن كهلي'")]
    assert len(rows) == 1 and rows[0]["text_en"] == "chronic periodontitis"
    conn.close()


def test_migration_phrases_r59():
    phrases.ensure_tables()
    conn = get_connection()
    try:
        conn.execute("DELETE FROM reusable_phrases")
        ins = ("INSERT INTO reusable_phrases(category,text,usage_count,last_used)"
               " VALUES(?,?,1,'2026-01-01')")
        for (cat, old) in r59.PHRASE_RENAMES:
            conn.execute(ins, (cat, old))
        conn.execute(ins, ("procedure", "حشوة تجميلية ١٦"))  # numbered copy
        conn.execute(ins, ("procedure", "حشوة كمبوزت"))  # collision pair
        conn.execute(ins, ("procedure", "عبارة خاصة بالمريض"))  # user row
        conn.commit()
        phrases.seed_if_empty()  # hook: apply_phrase_edits()
        rows = sorted((r["category"], r["text"]) for r in conn.execute("SELECT category, text FROM reusable_phrases"))
        for (cat, _old), new in r59.PHRASE_RENAMES.items():
            assert (cat, new) in rows, (cat, new)
            assert rows.count((cat, new)) == 1, (cat, new, rows)
        assert ("procedure", "حشوة تجميلية") not in rows
        assert ("procedure", "حشوة تجميلية ١٦") not in rows
        assert ("procedure", "عبارة خاصة بالمريض") in rows  # byte-identical
        snap = rows
        phrases.seed_if_empty()  # second run: no-op
        assert sorted((r["category"], r["text"]) for r in conn.execute("SELECT category, text FROM reusable_phrases")) == snap
    finally:
        conn.execute("DELETE FROM reusable_phrases"); conn.commit(); conn.close()
        phrases.seed_if_empty()  # restore full seeds for other tests


def test_override_rekeyed_r59():
    tmp = Path("/tmp/r59_e/user_templates_test.json")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps({"overrides": [
        {"category": "procedure", "en": "Composite filling", "ar": "حشوة تجميلية", "new_ar": "تعديلي"},
        {"category": "procedures", "en": "Panoramic X-ray", "ar": "صورة أشعة بانورامية", "new_ar": "ملاحظتي"},
        {"category": "diagnosis", "en": "Something else", "ar": "شيء آخر"},
    ]}, ensure_ascii=False, indent=1), encoding="utf-8")
    old_tpl, old_tc, old_r59 = tpl.USER_TEMPLATES_FILE, TC_OVERRIDES, r59.OVERRIDES_FILE
    tpl.USER_TEMPLATES_FILE = tmp
    r59.OVERRIDES_FILE = tmp
    import src.models.template_cleanup as tc
    tc.OVERRIDES_FILE = tmp
    try:
        tpl.ensure_tables(_mem())  # hook: apply_override_edits()
        ov = tpl.find_override("procedure", "Composite filling", "حشوة كمبوزت")
        assert ov is not None and ov.get("new_ar") == "تعديلي"
        assert tpl.find_override("procedure", "Composite filling", "حشوة تجميلية") is None
        ov2 = tpl.find_override("procedures", "Panoramic radiograph",
                                "أشعة بانورامية")
        assert ov2 is not None and ov2.get("new_ar") == "ملاحظتي"
        data = json.loads(tmp.read_text(encoding="utf-8"))
        keys = [(o.get("category"), o.get("ar")) for o in data["overrides"]]
        assert ("diagnosis", "شيء آخر") in keys
        assert r59.apply_override_edits() == 0  # idempotent
    finally:
        tpl.USER_TEMPLATES_FILE = old_tpl
        tc.OVERRIDES_FILE = old_tc
        r59.OVERRIDES_FILE = old_r59
        tmp.unlink(missing_ok=True)
