"""Patient soft-delete action for the Patient info panel.

Split out of patient_info.py in. Admin-only SOFT
delete: the role is re-checked here (not only via the button
state), the model only sets patients.deleted=1, and the open
patient is then cleared everywhere.

a patient whose balance is not exactly zero -- debt
OR prepaid/credit -- cannot be deleted at all. The attempt is
refused BEFORE the confirm dialog with a bilingual message
naming the amount and what to do; the model re-checks
(patient_balances.assert_zero_balance) as the backstop, so no
delete path can hide money. <200 lines."""
import tkinter as tk
from tkinter import messagebox

from src.config.strings_r18_patients import tr
from src.config.strings_r78a import tr as _tr78
from src.models.patient_balances import (
    PatientBalanceError, is_nonzero, patient_balance)
from src.models.patients import soft_delete_patient
from src.ui.debtors_view import format_remaining


def can_delete(app):
    """The delete role gate: ADMIN only (doctor / nurse refused)."""
    return getattr(app, "current_role", "") == "admin"


def _blocked(panel, name, balance):
    """Show the bilingual balance-block message for `balance`."""
    key = ("patient.delete_blocked_credit" if balance < 0
           else "patient.delete_blocked_debt")
    messagebox.showwarning(
        tr("patient.delete_title", panel.lang),
        _tr78(key, panel.lang).format(
            name=name,
            amount=format_remaining(abs(balance))))


def confirm_and_delete(panel):
    """Ask (naming the patient), soft-delete, clear the UI.
    Refused with an explanation while the balance is non-zero."""
    if panel._fid is None:
        return
    if not can_delete(panel.app):
        messagebox.showwarning(
            tr("patient.delete_title", panel.lang),
            tr("patient.delete_admin_only", panel.lang))
        return
    patient = getattr(panel.app, "current_patient", None) or {}
    name = patient.get("full_name") or f"#{panel._fid}"
    balance = patient_balance(panel._fid)
    if is_nonzero(balance):
        _blocked(panel, name, balance)
        return
    if not messagebox.askyesno(
            tr("patient.delete_title", panel.lang),
            tr("patient.delete_confirm", panel.lang).format(name=name)):
        return
    fid = panel._fid
    try:
        if not soft_delete_patient(fid):
            return
    except PatientBalanceError as exc:  # balance moved meanwhile
        _blocked(panel, name, exc.balance)
        return
    # Clear the open patient everywhere (clinical.clear pattern).
    panel.app.current_patient = None
    try:
        panel.app.clinical.clear()
    except Exception:
        pass
    try:
        panel.app.appt.load()
    except Exception:
        pass
    panel.refresh(None)
    panel.app.load_patients()
    messagebox.showinfo(
        tr("patient.delete_title", panel.lang),
        tr("patient.deleted_msg", panel.lang).format(name=name))
