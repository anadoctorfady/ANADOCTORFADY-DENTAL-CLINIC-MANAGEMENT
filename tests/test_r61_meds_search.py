"""Round 61, Section B: medication class-name search (owner's complaint).
'beta-blocker' / 'beta blocker' / 'BetaBlocker' must all match the class
stored as 'BetaBlocker' (hyphen/space-insensitive). Subset assertions so
Section A additions (new beta-blocker combos) keep passing: the known 10
must be present and every hit must carry class BetaBlocker. Arabic hamza
folding and existing brand/generic behaviour must keep working."""
from src.utils.medications import list_medications, search_medications

_BB = ["Atenolol", "Metoprolol", "Bisoprolol", "Carvedilol", "Propranolol",
       "Nebivolol", "Timolol", "Amlodipine + Bisoprolol",
       "Bisoprolol + Hydrochlorothiazide", "Nebivolol + Hydrochlorothiazide"]
_BISO = ["Bisoprolol", "Bisoprolol + Hydrochlorothiazide",
         "Bisoprolol + Perindopril", "Amlodipine + Bisoprolol"]


def _names(query):
    return [m["generic_en"] for m in search_medications(query)]


def _by_name(name):
    return next(m for m in list_medications() if m["generic_en"] == name)


def test_beta_blocker_hyphen():
    names = _names("beta-blocker")
    assert set(_BB) <= set(names)
    assert all(_by_name(n)["class"] == "BetaBlocker" for n in names)


def test_beta_blocker_space():
    names = _names("beta blocker")
    assert set(_BB) <= set(names)
    assert all(_by_name(n)["class"] == "BetaBlocker" for n in names)


def test_beta_blocker_camel():
    names = _names("BetaBlocker")
    assert set(_BB) <= set(names)
    assert all(_by_name(n)["class"] == "BetaBlocker" for n in names)


def test_bisoprolol_four():
    names = _names("Bisoprolol")
    assert set(_BISO) <= set(names)
    assert all("Bisoprolol" in n for n in names)


def test_bisoprolol_arabic():
    names = _names("بيسوبرولول")
    assert set(_BISO) <= set(names)
    assert all("Bisoprolol" in n for n in names)


def test_search_existing_behaviour():
    assert any(m["generic_en"] == "Amoxicillin-Clavulanate"
               for m in search_medications("Augmentin"))
    assert any(m["generic_en"] == "Amoxicillin"
               for m in search_medications("أموكسيسيلين"))
    assert len(search_medications("")) == len(list_medications())
    assert any(m["generic_en"] == "Lisinopril"
               for m in search_medications("ACE-I"))
