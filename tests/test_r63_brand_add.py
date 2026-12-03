"""Round 63 item B9: a drug can be added BY BRAND NAME even when its
generic composition already exists. The duplicate key is now
(generic, brand, form, strength): a new brand of an existing generic
is allowed, and so is a new strength of an existing generic+brand; an
exact match, or a brand-less add of an existing (generic, form,
strength), is still refused. The owner case: Calcidal (brand) for
Calcium Carbonate + Cholecalciferol, whose generic is already listed
brand-less in the seed file.
"""
from src.utils import medications
from src.utils.medications import (add_user_medication, list_medications,
    list_user_medications, remove_user_medication, search_medications,
    get_medication, medication_for)

BRAND = "TestBrand63"
CALC_GENERIC = "Calcium Carbonate + Cholecalciferol"
CALC_BRAND = "Calcidal63"


def _cleanup():
    remove_user_medication("Amoxicillin", brand=BRAND)
    remove_user_medication(CALC_GENERIC, brand=CALC_BRAND)
    medications._CACHE = None


def test_brand_variant_of_existing_generic_allowed():
    _cleanup()
    try:
        ok, msg = add_user_medication({
            "generic_en": "Amoxicillin", "generic_ar": "أموكسيسيلين",
            "brand_en": BRAND, "brand_ar": "", "category": "Antibiotic",
            "form": "Capsule", "strength": "500 mg", "class": "Penicillin"})
        assert ok, msg
        assert any(m["generic_en"] == "Amoxicillin"
                   and m["brand_en"] == BRAND for m in list_user_medications())
        # Both variants live in the merged list now.
        variants = [m for m in list_medications()
                    if m["generic_en"] == "Amoxicillin"]
        assert {m["brand_en"] for m in variants} >= {"Amoxil", BRAND}
        # Brand names are searchable in the picker.
        assert any(m["brand_en"] == BRAND for m in search_medications(BRAND))
        # The display resolves brand-aware: the brand variant's record,
        # not the first same-generic one.
        got = medication_for(f"Amoxicillin ({BRAND}) — Capsule 500 mg")
        assert got is not None and got["brand_en"] == BRAND
        assert medication_for("Amoxicillin")["brand_en"] == "Amoxil"
        assert get_medication("Amoxicillin")["brand_en"] == "Amoxil"
    finally:
        _cleanup()
    assert not any(m["brand_en"] == BRAND for m in list_medications())


def test_exact_pair_and_brandless_duplicate_still_refused():
    _cleanup()
    try:
        ok, _m = add_user_medication({"generic_en": "Amoxicillin",
                                      "brand_en": "Amoxil"})
        assert ok is False  # same generic+brand, no form/strength given
        ok, _m = add_user_medication({"generic_en": "Amoxicillin",
                                      "brand_en": ""})
        assert ok is False  # brand-less add of an existing generic
        ok, _m = add_user_medication({"generic_en": "Amoxicillin",
                                      "brand_en": BRAND})
        assert ok is True
        ok, _m = add_user_medication({"generic_en": "Amoxicillin",
                                      "brand_en": BRAND})
        assert ok is False  # the same brand variant twice
    finally:
        _cleanup()


def test_remove_only_one_brand_variant():
    _cleanup()
    try:
        ok, msg = add_user_medication({
            "generic_en": "Amoxicillin", "generic_ar": "",
            "brand_en": BRAND, "brand_ar": "", "category": "Antibiotic",
            "form": "Capsule", "strength": "500 mg", "class": "Penicillin"})
        assert ok, msg
        assert remove_user_medication("Amoxicillin", brand=BRAND) is True
        assert not any(m["brand_en"] == BRAND for m in list_medications())
        assert get_medication("Amoxicillin") is not None  # seed survives
    finally:
        _cleanup()


def test_owner_calcidal_case():
    """The owner's own example: CALCIDAL is a brand of the already
    listed Calcium Carbonate + Cholecalciferol (600 mg/400 IU). R63
    merged the real Calcidal into the seed file, so this test pins
    the seed entry AND that a further brand of the same generic is
    still addable."""
    _cleanup()
    try:
        seed = [m for m in list_medications()
                if m.get("brand_en") == "Calcidal"]
        assert len(seed) == 1, seed
        assert seed[0]["generic_en"] == CALC_GENERIC
        assert seed[0]["strength"] == "600 mg/400 IU"
        assert any(m["generic_en"] == CALC_GENERIC
                   for m in search_medications("Calcidal"))
        ok, msg = add_user_medication({
            "generic_en": CALC_GENERIC,
            "generic_ar": "كربونات الكالسيوم + كوليكالسيفيرول",
            "brand_en": CALC_BRAND, "brand_ar": "كالسيدال",
            "category": "Supplement", "form": "Tablet",
            "strength": "600 mg/400 IU", "class": "Vitamin"})
        assert ok, msg
        assert any(m["brand_en"] == CALC_BRAND
                   for m in search_medications(CALC_BRAND))
    finally:
        _cleanup()
