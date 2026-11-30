"""Round 58 section C: owner-ordered template text edits.

Seed texts exact (old gone, new present, deletes gone, the new
geriatric pair added), and the stored-row migration (round-49
pattern): exact-match renames/deletes only, user rows untouched,
collisions delete the stale row, idempotent on a second run.
"""
import json, sqlite3
from pathlib import Path

from src.models import phrases, specialty_templates as tpl
from src.models import template_r58 as r58
from src.models.database import get_connection
from src.models.template_cleanup import OVERRIDES_FILE as TC_OVERRIDES

DATA = Path(__file__).resolve().parent.parent / "src" / "data"

OLD_NEW_PHRASES = {
    ("complaint", "ألم مستمر في السن الأمامي"): "ألم مستمر في السن",
    ("diagnosis", "التهاب دواعم السن"): "التهاب الأنسجة الداعمة حول السن",
    ("diagnosis", "التهاب لب السن"): "التهاب لب",
    ("procedure", "حشوة ملغم"): "حشوة أملغم",
}
OLD_NEW_SPECIALTY = {
    ("endodontics", "complaint", "خراج لثوي بجانب السن"): "خراج بجانب السن",
    ("oral_surgery", "diagnosis", "التهاب السنخ الجاف"): "التهاب سنخ جاف",
    ("endodontics", "diagnosis", "التهاب لب غير قابل للعكس"): "التهاب لب غير ردود",
    ("endodontics", "diagnosis", "التهاب لب قابل للعكس"): "التهاب لب ردود",
    ("periodontics", "diagnosis", "التهاب دواعم السن"): "التهاب الأنسجة الداعمة حول السن",
    ("periodontics", "diagnosis", "التهاب دواعم عدواني"): "التهاب أنسجة داعمة حول السن شبابي",
    ("pediatric", "procedures", "ساد الشقوق"): "تطبيق مادة سادة لاصقة",
}
DELETED_SPECIALTY = {
    ("oral_surgery", "symptoms", "السنخ الجاف"),
    ("endodontics", "symptoms", "ألم لب غير قابل للعكس"),
    ("prosthodontics", "symptoms", "فقدان البعد العمودي"),
}
NEW_PAIR = ("periodontics", "diagnosis", "chronic periodontitis",
            "التهاب أنسجة داعمة حول السن كهلي")


def _seed_pairs():
    phr = json.loads((DATA / "phrases_seed.json").read_text(encoding="utf-8"))
    spec = json.loads((DATA / "specialties.json").read_text(encoding="utf-8"))
    out = []
    for cat, items in phr.items():
        out += [(("phrases", cat, t)) for t in items]
    for sp in spec["specialties"]:
        for cat, items in sp["phrases"].items():
            for ph in items:
                out.append((sp["id"], cat, ph.get("ar", ""), ph.get("en", "")))
    return out


def test_seed_texts_exact():
    pairs = _seed_pairs()
    ars = [p[2] for p in pairs]
    for (cat, old), new in OLD_NEW_PHRASES.items():
        assert old not in ars, f"old phrase seed still present: {old}"
        assert new in ars, f"new phrase seed missing: {new}"
    for (sp, cat, old), new in OLD_NEW_SPECIALTY.items():
        assert not any(len(p) == 4 and p[0] == sp and p[1] == cat and p[2] == old for p in pairs), f"old seed present: {sp}/{cat} {old}"
        assert any(len(p) == 4 and p[0] == sp and p[1] == cat and p[2] == new for p in pairs), f"new seed missing: {sp}/{cat} {new}"
    for sp, cat, old in DELETED_SPECIALTY:
        assert not any(len(p) == 4 and p[0] == sp and p[1] == cat and p[2] == old
                       for p in pairs), f"deleted seed still present: {sp}/{cat} {old}"
    assert any(len(p) == 4 and p[0] == NEW_PAIR[0] and p[1] == NEW_PAIR[1]
               and p[3] == NEW_PAIR[2] and p[2] == NEW_PAIR[3] for p in pairs), \
        "new chronic periodontitis pair missing from specialties.json"
    # EN texts are unchanged by the renames.
    assert any(len(p) == 4 and p[2] == "التهاب الأنسجة الداعمة حول السن"
               and p[3] == "Periodontitis" for p in pairs)
    assert any(len(p) == 4 and p[2] == "تطبيق مادة سادة لاصقة"
               and p[3] == "Fissure sealant" for p in pairs)


def _phrase_rows(conn):
    return sorted((r["category"], r["text"]) for r in
                  conn.execute("SELECT category, text FROM reusable_phrases"))


def test_migration_phrases_r58():
    phrases.ensure_tables()
    conn = get_connection()
    try:
        conn.execute("DELETE FROM reusable_phrases")
        ins = ("INSERT INTO reusable_phrases(category,text,usage_count,last_used)"
               " VALUES(?,?,1,'2026-01-01')")
        for (cat, old) in OLD_NEW_PHRASES:
            conn.execute(ins, (cat, old))
        # Numbered copies of old seeds (round-49 shape): matched on
        # the cleaned text, renamed or clash-deleted like exact rows.
        conn.execute(ins, ("complaint", "ألم مستمر في السن ٤٦ الأمامي"))
        conn.execute(ins, ("diagnosis", "التهاب لب السن ٤٦"))
        # Collision pairs: the new text already stored -> old deleted.
        conn.execute(ins, ("complaint", "ألم مستمر في السن"))
        conn.execute(ins, ("diagnosis", "التهاب الأنسجة الداعمة حول السن"))
        conn.execute(ins, ("complaint", "شكوى خاصة بالمريض"))  # user row
        conn.commit()
        phrases.seed_if_empty()  # hook: apply_phrase_edits()
        rows = _phrase_rows(conn)
        for (cat, _old), new in OLD_NEW_PHRASES.items():
            assert (cat, new) in rows, (cat, new)
            assert rows.count((cat, new)) == 1, (cat, new, rows)
        assert ("complaint", "ألم مستمر في السن الأمامي") not in rows
        assert ("complaint", "ألم مستمر في السن ٤٦ الأمامي") not in rows
        assert ("diagnosis", "التهاب لب السن ٤٦") not in rows
        assert ("complaint", "شكوى خاصة بالمريض") in rows  # byte-identical
        snap = _phrase_rows(conn)
        phrases.seed_if_empty()  # second run: no-op
        assert _phrase_rows(conn) == snap
    finally:
        conn.execute("DELETE FROM reusable_phrases"); conn.commit(); conn.close()
        phrases.seed_if_empty()  # restore full seeds for other tests


def _mem():
    conn = sqlite3.connect(":memory:"); conn.row_factory = sqlite3.Row; return conn


def test_migration_specialty_r58():
    conn = _mem()
    tpl.ensure_tables(conn)  # seeds all built-in pairs (new seeds)
    ins = ("INSERT INTO specialty_templates(specialty,category,text_en,text_ar,is_custom)"
           " VALUES(?,?,?,?,?)")
    # ADD pair: remove it; the migration must re-insert it into a
    # non-empty table (ensure_tables seeds only an empty table).
    conn.execute("DELETE FROM specialty_templates WHERE specialty='periodontics'"
                 " AND category='diagnosis' AND text_ar='التهاب أنسجة داعمة حول السن كهلي'")
    # Rename path: drop the new row, leave only its old text.
    conn.execute("DELETE FROM specialty_templates WHERE specialty='endodontics'"
                 " AND category='diagnosis' AND text_ar='التهاب لب غير ردود'")
    conn.execute(ins, ("endodontics", "diagnosis", "Irreversible pulpitis",
                       "التهاب لب غير قابل للعكس", 0))
    # Delete path: a stored copy of a removed seed.
    conn.execute(ins, ("oral_surgery", "symptoms", "Dry socket", "السنخ الجاف", 0))
    # Numbered copies of an old seed / a removed seed (round-49 shape).
    conn.execute(ins, ("endodontics", "diagnosis", "Irreversible pulpitis",
                       "التهاب لب غير قابل للعكس ١١", 0))
    conn.execute(ins, ("oral_surgery", "symptoms", "Dry socket", "السنخ الجاف ٤٦", 0))
    # Collision: old + new both present -> old deleted.
    conn.execute(ins, ("periodontics", "diagnosis", "Periodontitis",
                       "التهاب دواعم السن", 0))
    # Custom row with an old text: never touched.
    conn.execute(ins, ("general", "complaint", "My custom note",
                       "خراج لثوي بجانب السن", 1))
    conn.commit()
    tpl.ensure_tables(conn)  # hook: apply_specialty_edits()
    rows = [dict(r) for r in conn.execute("SELECT * FROM specialty_templates")]
    pairs = [(r["text_en"], r["text_ar"]) for r in rows]
    assert ("Irreversible pulpitis", "التهاب لب غير ردود") in pairs
    assert pairs.count(("Irreversible pulpitis", "التهاب لب غير ردود")) == 1
    assert not any(r["text_ar"] in ("التهاب لب غير قابل للعكس", "التهاب لب غير قابل للعكس ١١") and not r["is_custom"] for r in rows)
    assert ("Dry socket", "السنخ الجاف") not in pairs
    assert ("Dry socket", "السنخ الجاف ٤٦") not in pairs
    assert pairs.count(("Periodontitis", "التهاب الأنسجة الداعمة حول السن")) == 1
    assert ("chronic periodontitis", "التهاب أنسجة داعمة حول السن كهلي") in pairs
    custom = [r for r in rows if r["is_custom"]]
    assert custom and custom[0]["text_ar"] == "خراج لثوي بجانب السن"
    snap = sorted((r["specialty"], r["category"], r["text_en"], r["text_ar"],
                   r["is_custom"]) for r in rows)
    tpl.ensure_tables(conn)  # second run: no-op
    rows2 = [dict(r) for r in conn.execute("SELECT * FROM specialty_templates")]
    assert sorted((r["specialty"], r["category"], r["text_en"], r["text_ar"],
                   r["is_custom"]) for r in rows2) == snap
    conn.close()


def test_override_rekeyed_r58():
    tmp = Path("/tmp/r58_e/user_templates_test.json")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps({"overrides": [
        {"category": "diagnosis", "en": "Periodontitis",
         "ar": "التهاب دواعم السن", "new_ar": "تشخيصي المعدل"},
        {"category": "symptoms", "en": "Dry socket",
         "ar": "السنخ الجاف", "new_ar": "ملاحظتي"},
        {"category": "complaint", "en": "Something else", "ar": "شيء آخر"},
    ]}, ensure_ascii=False, indent=1), encoding="utf-8")
    old_tpl, old_tc, old_r58 = tpl.USER_TEMPLATES_FILE, TC_OVERRIDES, r58.OVERRIDES_FILE
    tpl.USER_TEMPLATES_FILE = tmp
    r58.OVERRIDES_FILE = tmp
    import src.models.template_cleanup as tc
    tc.OVERRIDES_FILE = tmp
    try:
        tpl.ensure_tables(_mem())  # hook: apply_override_edits()
        ov = tpl.find_override("diagnosis", "Periodontitis",
                               "التهاب الأنسجة الداعمة حول السن")
        assert ov is not None and ov.get("new_ar") == "تشخيصي المعدل"
        assert tpl.find_override("diagnosis", "Periodontitis",
                                 "التهاب دواعم السن") is None
        data = json.loads(tmp.read_text(encoding="utf-8"))
        keys = [(o.get("category"), o.get("ar")) for o in data["overrides"]]
        assert ("symptoms", "السنخ الجاف") in keys  # delete-keyed: left alone
        assert ("complaint", "شيء آخر") in keys
        assert r58.apply_override_edits() == 0  # idempotent
    finally:
        tpl.USER_TEMPLATES_FILE = old_tpl
        tc.OVERRIDES_FILE = old_tc
        r58.OVERRIDES_FILE = old_r58
        tmp.unlink(missing_ok=True)
