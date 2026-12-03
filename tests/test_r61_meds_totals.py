"""Round 61, Section A: the FDC expansion totals. 463 -> 729 entries
(+87 singles, +180 combos; combos 110 -> 289). One order-duplicate
('Famotidine + Ibuprofen', twin of 'Ibuprofen + Famotidine') was
removed after the merge, so the file holds 729, not 730. The owner's
four Bisoprolol entries must be present exactly once each, and no two
combos may share the same component set in a different order."""
from src.utils.medications import list_medications

_BISO = ["Bisoprolol", "Amlodipine + Bisoprolol",
         "Bisoprolol + Hydrochlorothiazide", "Bisoprolol + Perindopril"]


def test_r61_total_729():
    meds = list_medications()
    assert len(meds) == 729, len(meds)
    combos = [m for m in meds if m.get("components")]
    assert len(combos) == 289, len(combos)


def test_r61_bisoprolol_four_present_once():
    names = [m["generic_en"] for m in list_medications()]
    for want in _BISO:
        assert names.count(want) == 1, want
    assert "Famotidine + Ibuprofen" not in names  # order-duplicate removed
    assert names.count("Ibuprofen + Famotidine") == 1


def test_r61_no_component_set_duplicates():
    seen = {}
    for m in list_medications():
        comps = m.get("components")
        if not comps:
            continue
        key = tuple(sorted(c.lower() for c in comps))
        assert key not in seen, (m["generic_en"], seen[key])
        seen[key] = m["generic_en"]


def test_r61_no_empty_form_or_strength():
    meds = list_medications()
    assert all(str(m.get("form", "")).strip() for m in meds)
    assert all(str(m.get("strength", "")).strip() for m in meds)
