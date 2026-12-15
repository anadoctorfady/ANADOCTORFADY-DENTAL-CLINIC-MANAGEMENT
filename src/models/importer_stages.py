"""Treatment-stage writing for the النواجذ import (rounds 85-86).

current_treat is AUTHORITATIVE for completed work (owner: it
contains everything -- date, tooth, payments, exact work time).
Each completed row = one real History stage: procedures row
(visit_date = treat_date WITH exact time when recorded, e.g.
"2024-02-21 01:47"; tooth/procedure exactly as recorded) plus a
session financial row same stamp/tooth, total 0, paid =
paid_amount, so the payment attaches to its stage in History
and still lists in the payments review. Proposed Treatment
rows are only the undated plan (total = price, paid 0, blank
visit_date, visible proposed-plan marker, sorts after dated
stages) -- they never hide or replace completed detail.
Balance exact: sum(proposed price) - sum(completed paid) ==
sum(financial totals) - sum(financial paids); one financial
row per source row, nothing double-counted. Unclear teeth are
kept EXACTLY as recorded, visible, never dropped. Ledger-
guarded: re-import duplicates nothing, a deleted half heals
alone joining the ORIGINAL batch (undo unchanged), a pre-r85
money-only row gains its stage in place, and a pre-r86
date-only stage upgrades in place to the exact stamp."""

from src.config.strings import t
from src.models import importer_ledger as ledger
from src.models.importer_core import money, parse_datetime, parse_teeth
from src.models.importer_patient import _s
from src.models.session_money import _insert_money


def tooth_display(raw):
    """(shown, codes, leftover): clean codes comma-joined;
    unclear values exactly as recorded; empty stays empty."""
    codes, leftover = parse_teeth(raw)
    if codes and not leftover:
        return ",".join(str(c) for c in codes), codes, leftover
    return _s(raw), codes, leftover


def _batch_of(conn, key, table, tid):
    row = conn.execute(
        "SELECT imported_at FROM import_ledger WHERE key=? "
        "AND target_table=? AND target_id=?",
        (key, table, tid)).fetchone()
    return row[0] if row else None


def _stage(conn, fid, lkey, table, source_id, date, tooth,
           proc_text, proc_note, total, paid, fin_note, stats,
           now, entered_by, base, already_key, count_key,
           convert_old=False):
    """Write one stage (procedure + session money), healing
    either half alone. Counts under count_key only when the
    money row is newly created (the source row is new)."""
    fin_tid = ledger.existing_target(conn, lkey, "financials", fid)
    proc_tid = ledger.existing_target(conn, lkey, "procedures", fid)
    upgraded = False
    if " " in (date or ""):
        # Pre-r86 stage: upgrade plain-day halves IN PLACE to
        # the exact stamp (only when stored == that plain day;
        # a user-edited date is never overwritten).
        for tbl, tid in (("procedures", proc_tid),
                         ("financials", fin_tid)):
            if tid is None:
                continue
            cur = conn.execute(
                f"UPDATE {tbl} SET visit_date=? WHERE id=? "
                "AND patient_file=? AND visit_date=?",
                (date, tid, fid, date[:10]))
            if cur.rowcount:
                upgraded = True
                if tbl == "financials":
                    stats["_sync"].append(("financials", tid))
    if fin_tid is not None and proc_tid is not None:
        if upgraded:
            stats["completed_times"] += 1
        stats[already_key] += 1
        return False
    if convert_old and fin_tid is not None:
        # Pre-round-85 shape: standalone payment, no stage.
        # Attach it to the stage being healed, in place.
        cur = conn.execute(
            "UPDATE financials SET row_kind='session', "
            "tooth_number=? WHERE id=? AND patient_file=? "
            "AND COALESCE(row_kind,'session')='payment'",
            (tooth, fin_tid, fid))
        if cur.rowcount:
            stats["completed_converted"] += 1
            stats["_sync"].append(("financials", fin_tid))
    if proc_tid is None:
        cur = conn.execute(
            "INSERT INTO procedures(patient_file, visit_date, "
            "tooth_number, procedure_done, notes, author, "
            "created_at) VALUES(?,?,?,?,?,?,?)",
            (fid, date, tooth, proc_text, proc_note,
             entered_by, now))
        batch = now
        if fin_tid is not None:
            batch = _batch_of(conn, lkey, "financials",
                              fin_tid) or now
            stats["healed_sessions"] += 1
        ledger.record(conn, lkey, table, source_id,
                      "procedures", cur.lastrowid, batch,
                      created=1)
    if fin_tid is not None:
        if " " in (date or ""):
            stats["completed_times"] += 1
        return True
    if proc_tid is not None:
        stats["healed_sessions"] += 1
    rid = _insert_money(conn, fid, date, tooth, total, paid,
                        base, 1.0, (date or "")[:10], base, "",
                        entered_by,
                        row_kind="session", note=fin_note,
                        queue=False)
    batch = now
    if proc_tid is not None:
        batch = _batch_of(conn, lkey, "procedures",
                          proc_tid) or now
    ledger.record(conn, lkey, table, source_id, "financials",
                  rid, batch, created=1)
    stats["_sync"].append(("financials", rid))
    stats[count_key] += 1
    if " " in (date or ""):
        stats["completed_times"] += 1
    return True


def _note_with_raw(note, raw, codes, leftover, lang):
    if _s(raw) and (not codes or leftover):
        return note + " (%s %s)" % (t("import.tooth_word", lang),
                                    _s(raw))
    return note


def _count_tooth(stats, raw, codes, leftover):
    if not codes and _s(raw):
        stats["invalid_teeth"] += 1
    if _s(raw) and (not codes or leftover):
        stats["raw_teeth_preserved"] += 1


def write_proposed(conn, fid, rows, stats, occ, lang,
                   entered_by, now, base):
    """Treatment rows: undated proposed plan, price as total."""
    for row in rows:
        lkey = occ.next(ledger.row_key(
            "Treatment", row, row.get("tooth"),
            row.get("price"), row.get("treatment")))
        tooth, codes, leftover = tooth_display(row.get("tooth"))
        text = _s(row.get("treatment"))
        marker = t("import.proposed_plan_marker", lang)
        proc_text = text + " — " + marker if text else marker
        note = _note_with_raw(t("import.proposed_note", lang),
                              row.get("tooth"), codes, leftover,
                              lang)
        if _stage(conn, fid, lkey, "Treatment", row.get("id"),
                  "", tooth, proc_text, note,
                  money(row.get("price")), 0.0, note, stats, now,
                  entered_by, base, "already_sessions",
                  "sessions"):
            _count_tooth(stats, row.get("tooth"), codes, leftover)
            stats["proposed_undated"] += 1


def write_completed(conn, fid, rows, stats, occ, lang,
                    entered_by, now, base, visit_date, today_iso):
    """current_treat rows: dated stage + its payment attached."""
    for row in rows:
        lkey = occ.next(ledger.row_key(
            "current_treat", row, row.get("treat_date"),
            row.get("tooth_number"), row.get("current_treat"),
            row.get("paid_amount")))
        tooth, codes, leftover = tooth_display(row.get("tooth_number"))
        date, tm = parse_datetime(row.get("treat_date"))
        fallback = date is None and bool(_s(row.get("treat_date")))
        if date is None:
            # No readable treat date: the patient's real visit
            # date, never the import date when a visit exists.
            date = visit_date or today_iso
            tm = ""
        # Exact work time exactly as recorded in current_treat.
        stamp = date + " " + tm if tm else date
        text = _s(row.get("current_treat"))
        completed = t("import.completed_note", lang)
        proc_text = text if text else completed
        proc_note = _note_with_raw(completed, row.get("tooth_number"),
                                   codes, leftover, lang)
        fin_note = (text + " — " + completed) if text else completed
        if tooth:
            fin_note += " (%s %s)" % (
                t("import.tooth_word", lang), tooth)
        if _stage(conn, fid, lkey, "current_treat",
                  row.get("id"), stamp, tooth, proc_text,
                  proc_note, 0.0, money(row.get("paid_amount")),
                  fin_note, stats, now, entered_by, base,
                  "already_payments", "payments",
                  convert_old=True):
            _count_tooth(stats, row.get("tooth_number"), codes, leftover)
            if fallback:
                stats["date_fallbacks"] += 1
