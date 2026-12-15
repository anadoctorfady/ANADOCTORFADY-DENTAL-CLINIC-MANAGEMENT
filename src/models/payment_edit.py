"""Edit / delete ONE payment from Payments review (r87; r88
delete semantics). Permissions unchanged: finance.edit_amounts
(admin default / grant) AND the 24h rule; date admin-only.
Standalone: edit uncapped (credit allowed), delete removes
just its row. Session: edit sets Paid within the session cap;
DELETE removes the whole linked session with its payment
(clinical rows + charge + payment + linked split-excess
credit), so no debt/credit from that session remains -- this
supersedes r87's zero-Paid rule. Orphan session rows are
removed whole. Audit fields untouched on edit; balances are
derived (patient_totals)."""
from datetime import datetime

from src.config.strings_r87 import r87_t
from src.models.database import get_connection, init_db


def _fetch(conn, fid, payment_id):
    row = conn.execute(
        "SELECT * FROM financials WHERE id=? AND patient_file=?",
        (payment_id, fid)).fetchone()
    return dict(row) if row else None


def _authorize(conn, payment_id, role, username, lang):
    """finance.edit_amounts + 24h rule, or raise PermissionError
    with a bilingual message. LookupError: row missing."""
    from src.models.permissions import has_perm
    if not has_perm(username or "", "finance.edit_amounts", role):
        raise PermissionError(r87_t("pay.err_no_permission", lang))
    from src.models.edit_rules import authorize_edit
    authorize_edit(conn, "financials", payment_id, role, username,
                   lang=lang)


def can_edit_payment(row, role, username):
    """UI enablement twin of _authorize for a review row dict
    (no DB): perm + 24h rule on doctor/visit_date fallback."""
    if not row:
        return False
    from src.models.permissions import has_perm
    if not has_perm(username or "", "finance.edit_amounts", role):
        return False
    from src.models.edit_rules import check_record
    ok, _reason = check_record(role, username, row.get("doctor"),
                               row.get("created_at"),
                               fallback_date=row.get("visit_date"))
    return ok


def _factor(row, lang):
    """Base-currency multiplier for the row's own currency.
    Foreign row with no stored rate: refuse (converted_amounts
    counts it as 0, so any edit would silently corrupt sums)."""
    from src.models.currency import default_currency
    cur = (row.get("currency") or "").strip() or default_currency()
    if cur == default_currency():
        return 1.0
    rate = row.get("exchange_rate")
    if not rate:
        raise ValueError(r87_t("pay.err_no_rate", lang))
    return float(rate)


def _set_paid(conn, row, new_paid, factor):
    total = float(row.get("total_cost") or 0)
    total_syp = row.get("total_syp")
    total_syp = float(total_syp) if total_syp is not None \
        else total * factor
    paid_syp = new_paid * factor
    conn.execute(
        "UPDATE financials SET paid_amount=?, remaining=?,"
        " paid_syp=?, remaining_syp=?, updated_at=?"
        " WHERE id=? AND patient_file=?",
        (new_paid, total - new_paid, paid_syp,
         total_syp - paid_syp, datetime.now().isoformat(),
         row["id"], row["patient_file"]))
    from src.models.finance_sync import queue_synced_row
    queue_synced_row(conn, "financials", row["id"])


def edit_payment_amount(fid, payment_id, new_amount, role,
                        username, lang="en"):
    """Set one payment's amount (its own currency). Returns the
    row kind. ValueError: bad amount / over the session cap /
    foreign row without a rate. PermissionError: no
    finance.edit_amounts or the 24h rule refuses. LookupError:
    no such row for this patient. Nothing written on refusal."""
    try:
        amount = float(new_amount)
    except (TypeError, ValueError):
        raise ValueError(r87_t("pay.err_amount_positive", lang))
    if amount != amount or amount in (float("inf"), float("-inf")):
        raise ValueError(r87_t("pay.err_amount_positive", lang))
    init_db()
    conn = get_connection()
    try:
        row = _fetch(conn, fid, payment_id)
        if row is None:
            raise LookupError(r87_t("pay.err_not_found", lang))
        _authorize(conn, payment_id, role, username, lang)
        kind = row.get("row_kind") or "session"
        factor = _factor(row, lang)
        if kind == "payment":
            if amount <= 0:
                raise ValueError(
                    r87_t("pay.err_amount_positive", lang))
        else:
            if amount < 0:
                raise ValueError(
                    r87_t("pay.err_amount_negative", lang))
            from src.models.finance_totals import converted_amounts
            from src.models.session_money import validate
            total_base = converted_amounts(row)[0]
            ok, cap = validate(fid, total_base, amount * factor,
                               exclude_financial_ids=(payment_id,))
            if not ok:
                raise ValueError(r87_t("pay.err_over_cap", lang)
                                 .format(cap=f"{max(cap, 0.0):,.2f}"))
        _set_paid(conn, row, amount, factor)
        conn.commit()
        return kind
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _linked_session(fid, payment_id):
    """The History session owning financial row `payment_id`
    (history_money.session_rows financial_ids), or None."""
    from src.models.history_money import session_rows
    for s in session_rows(fid):
        if payment_id in (s.get("financial_ids") or ()):
            return s
    return None


def _authorize_session(session, role, username, lang):
    """Clinical 24h rule for every kind in the linked session
    (deleting the payment now deletes the session too, r88):
    admin always, author doctor within 24h, nurse never."""
    from src.models.edit_rules import check_record
    meta = session.get("meta") or {}
    kinds = (("complaint", session.get("complaints_id") is not None),
             ("diagnosis", bool(session.get("diagnosis_ids"))),
             ("procedure", bool(session.get("procedure_ids"))))
    for kind, present in kinds:
        if not present:
            continue
        author, created = meta.get(kind) or (None, None)
        ok, reason = check_record(role, username, author, created,
                                  fallback_date=session.get("date"),
                                  lang=lang)
        if not ok:
            raise PermissionError(reason or
                                  r87_t("pay.err_no_permission", lang))


def _delete_rows(fid, ids, linked):
    conn = get_connection()
    try:
        from src.models.session_money import _delete_financials
        _delete_financials(conn, fid, ids, include_linked=linked)
        conn.commit()
    finally:
        conn.close()


def delete_payment(fid, payment_id, role, username, lang="en"):
    """Delete one payment. Standalone: just its row. Session
    (round 88): the whole linked session is deleted with it --
    clinical rows + charge + payment + linked split-excess
    credit (session_money.delete_session_rows) -- so no debt
    or credit from that session remains. Orphan session row
    (no clinical session): removed whole with its linked rows.
    Returns the row kind. Same refusals as edit_payment_amount,
    plus the clinical 24h rule for the linked session."""
    init_db()
    conn = get_connection()
    try:
        row = _fetch(conn, fid, payment_id)
        if row is None:
            raise LookupError(r87_t("pay.err_not_found", lang))
        _authorize(conn, payment_id, role, username, lang)
        kind = row.get("row_kind") or "session"
    finally:
        conn.close()
    if kind == "payment":
        _delete_rows(fid, (payment_id,), linked=False)
        return kind
    session = _linked_session(fid, payment_id)
    if session is None:  # orphan charge+payment: remove whole
        _delete_rows(fid, (payment_id,), linked=True)
        return kind
    _authorize_session(session, role, username, lang)
    from src.models.session_money import delete_session_rows
    delete_session_rows(fid, session)
    return kind
