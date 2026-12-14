"""Patient balances: debtors AND prepaid/credit.

Root cause of the user's bug: every balance view filtered
``remaining > 0``, so a patient in CREDIT (negative remaining --
advance payment left after deleting treatments/payments) was
invisible, and soft-deleting such a patient hid the money for
good. Balance definition (the one source of truth, unchanged):
remaining = SUM(session totals) - SUM(payments) over ALL the
patient's financial rows, base currency via conv_sql (foreign
rows count only with a stored rate, as patient_totals does).
Positive = patient owes the clinic; negative = prepaid/credit,
the clinic owes the patient. <200 lines.
"""
from src.models.currency import default_currency
from src.models.database import get_connection, init_db
from src.models.finance import patient_totals
from src.models.finance_totals import conv_sql

# Half a cent: float residue under this is a zero balance, so a
# patient settled to the cent is never blocked from deletion by
# 0.0000001 of arithmetic dust. Anything real (>= 0.01) blocks.
EPS = 0.005


class PatientBalanceError(ValueError):
    """Patient delete refused: non-zero balance (debt or credit).

    Carries the signed `balance` so the UI can show the amount
    and the right instruction for its direction."""

    def __init__(self, file_number, balance):
        super().__init__(
            f"patient {file_number} balance {balance} is not zero")
        self.file_number = file_number
        self.balance = balance


def patient_balance(file_number):
    """Signed remaining for one patient: total - paid (base)."""
    totals = patient_totals(file_number)
    return totals["total"] - totals["paid"]


def is_nonzero(balance):
    return abs(float(balance or 0.0)) > EPS


def assert_zero_balance(file_number):
    """Raise PatientBalanceError unless the balance is zero.
    The gate every patient-delete path must pass."""
    balance = patient_balance(file_number)
    if is_nonzero(balance):
        raise PatientBalanceError(file_number, balance)
    return balance


def balance_rows():
    """ALL non-deleted patients with a non-zero balance, file
    number ASC, in ONE grouped query: debtors (remaining > 0)
    and prepaid/credit (remaining < 0) alike -- credit is never
    hidden. Each row: {file_number, full_name, mobile1,
    remaining, is_credit}. Zero-balance patients are absent."""
    init_db()
    base = default_currency()
    expr = (f"COALESCE(SUM({conv_sql('total_syp', 'total_cost', 'f.')}),0)"
            f" - COALESCE(SUM({conv_sql('paid_syp', 'paid_amount', 'f.')}),0)")
    conn = get_connection(); cur = conn.cursor()
    cur.execute(
        "SELECT p.file_number, p.full_name, p.mobile1, "
        f"{expr} AS bal FROM patients p "  # not 'remaining': that
        "JOIN financials f ON f.patient_file = p.file_number "
        "WHERE COALESCE(p.deleted, 0) = 0 "  # name is a column
        "GROUP BY p.file_number, p.full_name, p.mobile1 "
        "HAVING ABS(bal) > ? "
        "ORDER BY p.file_number ASC",
        (base, base, base, base, EPS))
    out = [{"file_number": r[0], "full_name": r[1],
            "mobile1": r[2] or "", "remaining": float(r[3]),
            "is_credit": float(r[3]) < 0}
           for r in cur.fetchall()]
    conn.close()
    return out
