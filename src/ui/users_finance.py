"""Admin reset of another user's finance password (round 59).

Mirrors the settled password policy: only an admin may change
another user's password, and only via the server API when synced
(local + server, offline = local only). A reset needs no old
password; the target user then unlocks Finance with the new one.
"""
from tkinter import messagebox, simpledialog

from src.config.strings import t
from src.utils.auth import get_current_user
from src.utils.finance_auth import reset_finance_password as reset_finance_password_model


def reset_finance_password(tab):
    """Admin reset for the user selected in the Users tab list."""
    lang = tab.lang
    name = tab._perm_selected_user()
    if not name:
        return tab._say(t("users.fpw_reset_title", lang), t("users.select_first", lang), error=True)
    new = simpledialog.askstring(t("users.fpw_reset_title", lang), t("users.fpw_new", lang), show="•", parent=tab)
    if new is None:
        return
    conf = simpledialog.askstring(t("users.fpw_reset_title", lang), t("users.fpw_confirm", lang), show="•", parent=tab)
    if conf is None or conf != new:
        return tab._say(t("users.fpw_reset_title", lang), t("users.fpw_mismatch", lang), error=True)
    if len(new) < 4:
        return tab._say(t("users.fpw_reset_title", lang), t("users.fpw_too_short", lang), error=True)
    ok, err = reset_finance_password_model(get_current_user(), name, new)
    if not ok:
        if err == "not_admin":
            return tab._say(t("users.fpw_reset_title", lang), t("users.admin_only", lang), error=True)
        return tab._say(t("users.fpw_reset_title", lang), err, error=True)
    cl, why = tab._server_client()
    if cl is None:
        return tab._say(t("users.fpw_reset_title", lang), t("users.fpw_reset_done", lang).format(name=name))
    from src.models.sync_finance import change_finance_password as server_change
    ok_srv, serr = server_change(cl, None, new, username=name)
    if ok_srv:
        return tab._say(t("users.fpw_reset_title", lang), t("users.fpw_reset_both", lang).format(name=name))
    return tab._say(t("users.fpw_reset_title", lang), t("users.fpw_reset_server_failed", lang).format(err=serr), error=True)
