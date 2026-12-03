"""Round 63, Section B: the medicines expansion totals. 729 -> 781 entries
(+26 singles, +26 combos; combos 289 -> 315). The duplicate key is now
(generic, brand, form, strength): several strengths of one generic+brand
(Bisoprolol/Concor 1.25/2.5/5/10 mg) and several brands of one
generic+strength (Calcidal/Adcal-D3/Natecal, all 600 mg/400 IU) are
distinct products, so no two combos may share the same (component set,
brand, strength) -- the R61 component-set rule, widened with cause.
Supersedes tests/test_r61_meds_totals.py (deleted with cause)."""
from src.utils.medications import (list_medications, medication_for,
                                   search_medications)


def test_r63_total_781():
    meds = list_medications()
    assert len(meds) == 781, len(meds)
    combos = [m for m in meds if m.get("components")]
    assert len(combos) == 315, len(combos)


def test_r63_named_entries_present():
    meds = list_medications()

    def rows(generic, brand=None):
        return [m for m in meds if m["generic_en"] == generic
                and (brand is None or m.get("brand_en") == brand)]

    assert {m["strength"] for m in rows("Bisoprolol", "Concor")} == {
        "1.25 mg", "2.5 mg", "5 mg", "10 mg"}
    assert any(m["strength"] == "600 mg/400 IU"
               for m in rows("Calcium Carbonate + Cholecalciferol", "Calcidal"))
    assert any(m["strength"] == "322/0.35 mg"
               for m in rows("Ferrous Fumarate + Folic Acid", "Pregaday"))
    assert any(m["strength"] == "80 mg" for m in rows("Telmisartan", "Micardis"))
    assert any(m["strength"] == "100 mg" for m in rows("Allopurinol", "Zyloric"))
    assert any(m["strength"] == "5000 IU" for m in rows("Vitamin D3"))
    assert any(m["strength"] == "100 mg/200 mg/200 mcg"
               for m in rows("Thiamine + Pyridoxine + Cyanocobalamin", "Neurobion"))
    assert "Famotidine + Ibuprofen" not in [m["generic_en"] for m in meds]


def test_r63_no_component_set_duplicates():
    seen = {}
    for m in list_medications():
        comps = m.get("components")
        if not comps:
            continue
        key = (tuple(sorted(c.lower() for c in comps)),
               str(m.get("brand_en", "")).lower(),
               str(m.get("strength", "")).lower())
        assert key not in seen, (m["generic_en"], seen[key])
        seen[key] = m["generic_en"]


def test_r63_no_empty_form_or_strength():
    meds = list_medications()
    assert all(str(m.get("form", "")).strip() for m in meds)
    assert all(str(m.get("strength", "")).strip() for m in meds)


def test_r63_search_counts():
    # R63: Bisoprolol 4 singles (1.25/2.5/5/10 mg) + 5 combos;
    # beta-blocker class 21 (R61) + 3 new singles + 2 new combos = 26.
    assert len(search_medications("Bisoprolol")) == 9
    assert len(search_medications("beta-blocker")) == 26
    assert len(search_medications("Calcidal")) == 1
    assert len(search_medications("vitamin D3")) == 5


def test_r63_medication_for_picks_exact_strength():
    # R63: the dose suffix disambiguates records sharing generic+brand.
    assert medication_for("Bisoprolol (Concor) — Tablet 2.5 mg")["strength"] == "2.5 mg"
    assert medication_for("Bisoprolol (Concor) — Tablet 10 mg")["strength"] == "10 mg"
    inj = medication_for("Thiamine + Pyridoxine + Cyanocobalamin (Neurobion)"
                         " — Injection 100 mg/100 mg/1000 mcg per 3 ml ampoule")
    assert inj is not None and inj["form"] == "Injection"
    assert inj["strength"] == "100 mg/100 mg/1000 mcg per 3 ml ampoule"


def test_r63_medication_for_brandless_head():
    # R63: a display head with NO brand ("Vitamin D3 — Capsule 5000 IU")
    # must resolve to the capsule, not to the first record (Vidrop drops).
    got = medication_for("Vitamin D3 — Capsule 5000 IU")
    assert got is not None and got["form"] == "Capsule"
    assert got["strength"] == "5000 IU"
    assert medication_for("Vitamin D3 — Drops 2800 IU/ml")["brand_en"] == "Vidrop"


def test_r63_medication_for_strength_only_dose():
    # R63: a prescription line stores only the strength ("2.5 mg", no
    # form); resolving it must still pick the exact strength record,
    # so the edit form shows the line's own variant, not the first.
    got = medication_for("Bisoprolol (Concor) — 2.5 mg")
    assert got is not None and got["strength"] == "2.5 mg"
    assert got["form"] == "Tablet"
