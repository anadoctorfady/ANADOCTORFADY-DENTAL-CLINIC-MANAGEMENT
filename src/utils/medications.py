"""Medications: src/data/medications.json + user-added drugs in src/data/user_medications.json."""
import json
from pathlib import Path
from src.models.phrases import normalize_search_text
_DATA = Path(__file__).resolve().parent.parent / "data" / "medications.json"
_USER = Path(__file__).resolve().parent.parent / "data" / "user_medications.json"
_CACHE = None

def _load():
    global _CACHE
    if _CACHE is None:
        items = list(json.loads(_DATA.read_text(encoding="utf-8")))
        try: user = json.loads(_USER.read_text(encoding="utf-8"))
        except Exception: user = []
        seen = {_key4(m) for m in items}
        seed_generics = {str(m.get("generic_en", "")).lower() for m in items}
        for m in user if isinstance(user, list) else []:
            k = _key4(m)
            if k in seen or (not str(m.get("brand_en", "")).strip() and str(m.get("generic_en", "")).lower() in seed_generics): continue
            items.append(m); seen.add(k)
        _CACHE = items
        try: from src.models.interactions import invalidate_drug_caches; invalidate_drug_caches()  # R30
        except Exception: pass
    return _CACHE

_IX = None; _IX_FOR = None
def _index():
    """(name -> record, [normed field values per record]) for the current
    drug list (R64: get_medication/search were linear scans with per-call
    normalization). Rebuilt when the list rebuilds."""
    global _IX, _IX_FOR
    meds = _load()
    if _IX_FOR is not meds:
        ix, normed = {}, []
        for m in meds:
            vals = [str(m.get(f, "") or "") for f in ("generic_en", "generic_ar", "brand_en", "brand_ar", "category", "class")]
            for v in vals:
                if v: ix.setdefault(v.lower(), m); ix.setdefault(v, m)
            normed.append([_norm(v) for v in vals])
        _IX, _IX_FOR = (ix, normed), meds
    return _IX

def _key4(m):
    """Record identity: generic + brand + form + strength (R63; shorter keys collapse real products)."""
    return tuple(str(m.get(f, "")).strip().lower() for f in ("generic_en", "brand_en", "form", "strength"))

def list_medications(): return _load()

def _ix_drop():
    from src.models.interactions import invalidate_drug_caches; invalidate_drug_caches()

def list_user_medications():  # drugs the doctor added (from the user file only)
    try: data = json.loads(_USER.read_text(encoding="utf-8"))
    except Exception: return []
    return data if isinstance(data, list) else []

def _lang(lang):  # R17: messages are single-language; lang=None -> app language
    if lang in ("en", "ar"): return lang
    try:
        from src.models.database import get_setting
        return "ar" if (get_setting("language", "en") or "en") == "ar" else "en"
    except Exception: return "en"

def add_user_medication(item, lang=None):  # persist one user drug (generic_en required); returns (ok, message). R63: duplicate key is (generic, brand, form, strength) -- new brand/strength allowed; exact match or brand-less duplicate refused
    global _CACHE
    generic = str((item or {}).get("generic_en", "")).strip()
    ar = _lang(lang) == "ar"
    if len(generic) < 2:
        return False, ("أدخل الاسم العلمي للدواء" if ar else "Enter the drug's scientific (generic) name")
    _brand = str(item.get("brand_en", "")).strip().lower()
    _form = str(item.get("form", "")).strip().lower()
    _str = str(item.get("strength", "")).strip().lower()
    if any(str(m.get("generic_en", "")).lower() == generic.lower()
           and (not _brand or _brand == str(m.get("brand_en", "")).lower())
           and (not _form or _form == str(m.get("form", "")).strip().lower())
           and (not _str or _str == str(m.get("strength", "")).strip().lower())
           for m in list_medications()):
        return False, (f"موجود مسبقاً: {generic}" if ar else f"Already in the list: {generic}")
    entry = {"generic_en": generic}
    for _k in ("generic_ar", "brand_en", "brand_ar", "category", "form", "strength", "class"):
        entry[_k] = str(item.get(_k, "")).strip()
    entry["category"] = entry["category"] or "Other"
    user = list_user_medications()
    user.append(entry)
    _USER.parent.mkdir(parents=True, exist_ok=True)
    _USER.write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    _CACHE = None  # reload merges the new drug on the next lookup
    _ix_drop()  # R30: allergy caches snapshot the drug list — drop them now
    return True, (f"تمت إضافة {generic}" if ar else f"Added: {generic}")

def remove_user_medication(generic, brand=None):  # delete a user-added drug (seed drugs can never be deleted). With brand: only that brand variant; without: all variants
    global _CACHE
    g = str(generic or "").strip().lower()
    b = None if brand is None else str(brand).strip().lower()
    user = [m for m in list_user_medications() if str(m.get("generic_en", "")).lower() != g
            or (b is not None and str(m.get("brand_en", "")).lower() != b)]
    if len(user) == len(list_user_medications()):
        return False
    _USER.write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    _CACHE = None
    _ix_drop()  # R30: same staleness guard as add_user_medication
    return True

def _norm(text): return normalize_search_text(text).replace("-", "").replace(" ", "")  # R61: shared Arabic folding + hyphen/space-insensitive

def search_medications(query):
    """Match generic/brand EN+AR, category/class; hyphen/space-insensitive so 'beta-blocker', 'beta blocker' and 'BetaBlocker' all match the class. R64: normed values from the shared index."""
    q = _norm(query)
    if not q:
        return list(_load())
    _ix, normed = _index()
    scored = []
    for it, vals in zip(_load(), normed):
        if any(v == q for v in vals):
            scored.append((0, it))
        elif any(v.startswith(q) for v in vals):
            scored.append((1, it))
        elif any(q in v for v in vals):
            scored.append((2, it))
    return [it for _s, it in sorted(scored, key=lambda t: t[0])]

def get_medication(generic):
    g = (generic or "").strip().lower()
    return _index()[0].get(g) if g else None

def list_by_category(category):
    return _load() if not category or category == "All" else [m for m in _load() if m.get("category") == category]

def categories():
    return ["All"] + sorted({m.get("category") for m in _load()})

def _dose(item):  # 'Form Strength' suffix for one record ('Tablet 500 mg')
    return " ".join(p for p in (str(item.get("form", "")).strip(), str(item.get("strength", "")).strip()) if p)

def display(item, lang=None):  # R24 item 7: drug name in ONE language; the " — Form Strength" suffix has NO parentheses, keeping the EN prefix and dose parsing byte-identical
    dose = _dose(item)
    if _lang(lang) == "ar":
        base = str(item.get("generic_ar", "") or "").strip() or item["generic_en"]
    else:
        brand = str(item.get("brand_en", "") or "").strip()
        base = item["generic_en"] + (f" ({brand})" if brand else "")
    return f"{base} — {dose}" if dose else base

def strength_for(generic):  # stored strength ("500 mg", "1 g", "0.3%"); first match when several strengths exist; "" when unknown
    m = get_medication(generic)
    return str(m.get("strength", "")).strip() if m else ""

def _match(field, value):  # first drug whose `field` equals value (case-insensitive)
    v = (value or "").strip()
    if not v: return None
    return next((m for m in _load() if (fv := str(m.get(field, "") or "")) and (fv == v or fv.lower() == v.lower())), None)

def _resolve_head(head):
    """One display head (dose suffix stripped) -> drug, by LOOKUP in a fixed order: exact generic_en/ar, "X (Y)" outer as generic_en, brand_en/ar."""
    for field in ("generic_en", "generic_ar"):
        if (m := _match(field, head)): return m
    outer, inner = head, ""
    if " (" in head:
        # R63: last " (" only -- the brand is the last parenthetical; generics may carry their own, e.g. "Iron (III) ...".
        outer = head.rsplit(" (", 1)[0].strip()
        inner = head.rsplit(" (", 1)[1].strip().rstrip(")").strip()
        if inner:  # R63: a "(Brand)" in the display picks that brand's record first, not the first same-generic one
            for m in _load():
                if m["generic_en"].lower() == outer.lower() and str(m.get("brand_en", "")).lower() == inner.lower():
                    return m
        m = _match("generic_en", outer)
        if m: return m
    for field in ("brand_en", "brand_ar"):
        m = _match(field, head) or (_match(field, inner) if inner else None)
        if m: return m
    return None

def medication_for(value):  # display string ("Generic (Brand) — Form Strength") -> exact record; the dose suffix disambiguates same-generic records (a head with no brand matches any brand)
    v = (value or "").strip()
    if not v: return None
    parts = v.split(" — ")
    m = _resolve_head(parts[0].strip())
    if m is None or len(parts) < 2: return m
    dose = parts[1].strip()
    hit = next((x for x in _load() if x["generic_en"].lower() == m["generic_en"].lower()
                and ((" (" not in parts[0]) or str(x.get("brand_en", "")).lower() == str(m.get("brand_en", "")).lower())
                and (_dose(x) == dose or str(x.get("strength", "")).strip() == dose)), None)
    return hit or m

def generic_for(value):  # display/brand/generic -> canonical generic_en, by lookup; only a wholly unknown drug falls back to the head-before-" (" behaviour
    v = (value or "").strip()
    if not v: return ""
    head = v.split(" — ")[0].strip()  # drop the " — Form Strength"
    heads = [p.strip() for p in head.split(" / ")] if " / " in head else []  # legacy bilingual: "EN (Brand) / AR"
    heads.append(head)
    for h in heads:
        m = _resolve_head(h) if h else None
        if m: return m["generic_en"]
    fallback = heads[0]
    return fallback.rsplit(" (", 1)[0].strip() if " (" in fallback else fallback  # R63: brand is the last "(...)" (see _resolve_head)

def display_for(generic, lang=None):
    m = get_medication(generic)
    return display(m, lang) if m else (generic or "")
