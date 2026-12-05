"""Round 64, item B: medication entry became very slow -- regression
tests with timing bars. Root cause (profiled): check_interactions()
took ~1.9 s per drug selection because _expand() scanned all 781
drugs on EVERY _matches() call (26,550 calls, 79M _norm calls for one
check). Fixed with a one-pass class/category index + a memoized
_matches(); get_medication()/search_medications() now use a shared
name/normed index. Correctness must stay IDENTICAL: the golden alert
tuples below were captured from the pre-fix engine.

Bars (this machine, Xvfb :98): cold check < 500 ms (was 1961 ms),
warm check < 100 ms (was ~1961 ms), 781 get_medication lookups <
200 ms, search < 100 ms (was ~11.5 ms), picker keystroke < 250 ms
(was ~26 ms). Bars are ~10x the measured post-fix times so a shared
display does not flake them; they still catch a return to seconds.
"""
import time
import tkinter as tk
import uuid

from src.models.interactions import (check_interactions,
                                     invalidate_drug_caches, _expand)
from src.utils.medications import (add_user_medication, get_medication,
                                   list_medications,
                                   remove_user_medication,
                                   search_medications)
from tests.test_r16_print import isolated_db

PATIENT = ["Warfarin", "Metformin", "Atorvastatin", "Amlodipine",
           "Omeprazole", "Levothyroxine", "Losartan", "Metoprolol",
           "Aspirin", "Simvastatin"]
PRESCRIBED = ["Ibuprofen", "Clarithromycin", "Sertraline",
              "Ciprofloxacin", "Tramadol"]


def _keys(alerts):
    return [(a["severity"], a["drug_a"], a["drug_b"]) for a in alerts]


def test_r64_check_interactions_timing_and_golden():
    """Cold check < 500 ms, warm check < 100 ms, alerts identical
    to the pre-fix engine (2 alerts: Warfarin + penicillin allergy)."""
    invalidate_drug_caches()  # cold: index + memo rebuild inside the call
    t0 = time.perf_counter()
    cold = check_interactions("Amoxicillin", PATIENT, ["Penicillin"],
                              PRESCRIBED)
    cold_ms = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter()
    warm = check_interactions("Amoxicillin", PATIENT, ["Penicillin"],
                              PRESCRIBED)
    warm_ms = (time.perf_counter() - t0) * 1000
    assert _keys(cold) == [("severe", "Warfarin", "Amoxicillin"),
                           ("severe", "Amoxicillin", "Penicillin allergy")]
    assert _keys(warm) == _keys(cold)
    assert cold_ms < 500, f"cold check {cold_ms:.1f} ms (was ~1961 ms)"
    assert warm_ms < 100, f"warm check {warm_ms:.1f} ms"


def test_r64_check_interactions_ibuprofen_golden():
    """8 alerts, same severities and pairs as the pre-fix engine."""
    a = check_interactions("Ibuprofen", PATIENT, [], PRESCRIBED)
    assert _keys(a) == [
        ("severe", "Warfarin", "Ibuprofen"),
        ("severe", "Antiplatelet", "NSAID"),
        ("severe", "Ciprofloxacin", "NSAID"),
        ("moderate", "Metformin", "Ibuprofen"),
        ("moderate", "ARB", "NSAID"),
        ("moderate", "Aspirin", "Ibuprofen"),
        ("moderate", "SSRI", "NSAID"),
        ("moderate", "Fluoroquinolone", "NSAID")]


def test_r64_check_interactions_paracetamol_clarithromycin_golden():
    """Class-level pairs still match: Paracetamol vs Warfarin
    (Analgesic), Clarithromycin vs two statins (Macrolide x2)."""
    assert _keys(check_interactions("Paracetamol", PATIENT, [], PRESCRIBED)) == [
        ("moderate", "Warfarin", "Analgesic")]
    assert _keys(check_interactions(
        "Clarithromycin", ["Atorvastatin", "Simvastatin"], [], [])) == [
        ("severe", "Statin", "Macrolide"),
        ("severe", "Statin", "Macrolide")]


def test_r64_get_medication_and_search_timing():
    """Indexed lookups: 781 get_medication calls + searches in ms,
    with the same result sets as the linear scans (R61/R63 counts)."""
    meds = list_medications()
    assert len(meds) == 781
    t0 = time.perf_counter()
    for m in meds:
        assert get_medication(m["generic_en"]) is not None
    lookups_ms = (time.perf_counter() - t0) * 1000
    assert get_medication("NoSuchDrug") is None
    assert get_medication("") is None
    t0 = time.perf_counter()
    hits_a = search_medications("a")
    hits_amox = search_medications("amox")
    search_ms = (time.perf_counter() - t0) * 1000
    assert len(hits_a) == 776
    assert len(hits_amox) == 3
    assert len(search_medications("beta-blocker")) == 26
    assert len(search_medications("Bisoprolol")) == 9
    assert lookups_ms < 200, f"781 lookups {lookups_ms:.1f} ms"
    assert search_ms < 100, f"searches {search_ms:.1f} ms (was ~11.5 ms each)"


def test_r64_class_index_invalidation():
    """A user drug added mid-session joins its class at once (the
    Statin + Macrolide severe alert appears), and leaves it again on
    remove -- the memo/index must never serve a stale drug list.
    (Macrolide, not NSAID: NSAID is a static legacy CLASSES token,
    so its expansion never consults the index.)"""
    suffix = uuid.uuid4().hex[:8]
    generic = f"R64Test{suffix}"
    try:
        assert _keys(check_interactions(generic, ["Atorvastatin"], [], [])) == []
        before = len(_expand("Macrolide"))
        ok, _msg = add_user_medication(
            {"generic_en": generic, "brand_en": "R64Brand",
             "category": "Antibiotic", "class": "Macrolide",
             "form": "Tablet", "strength": "100 mg"})
        assert ok, _msg
        assert len(_expand("Macrolide")) == before + 1
        assert _keys(check_interactions(generic, ["Atorvastatin"], [], [])) == [
            ("severe", "Statin", "Macrolide")]
    finally:
        remove_user_medication(generic, brand="R64Brand")
        assert generic not in [m["generic_en"]
                               for m in list_medications()
                               if m["generic_en"].startswith("R64Test")]
    assert _keys(check_interactions(generic, ["Atorvastatin"], [], [])) == []


def test_r64_picker_keystroke_timing():
    """One keystroke in the Templates picker (781 rows rebuilt +
    zebra) stays well under a frame budget -- it was ~26 ms; the
    2 s the owner felt was the engine, not this refresh."""
    with isolated_db():
        from src.ui.medication_picker import open_medication_picker
        root = tk.Tk()
        try:
            entry = tk.Entry(root)
            entry.pack()
            t0 = time.perf_counter()
            win = open_medication_picker(root, entry, "en")
            root.update()
            open_ms = (time.perf_counter() - t0) * 1000
            assert win.listbox.size() == 781
            win.search.delete(0, tk.END)
            win.search.insert(0, "a")
            win.search.entry.focus_force()
            t0 = time.perf_counter()
            win.search.entry.event_generate("<KeyRelease>", when="now")
            root.update()
            key_ms = (time.perf_counter() - t0) * 1000
            assert win.listbox.size() == 776
            assert open_ms < 1000, f"picker open {open_ms:.1f} ms"
            assert key_ms < 250, f"keystroke refresh {key_ms:.1f} ms"
        finally:
            root.destroy()
