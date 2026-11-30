"""Settings account actions (Item 12 wave): Rename User + Change Password.

Lives here, not settings_ui.py, because that file is at the 200-line
limit. Functions take the SettingsTab instance (`tab`) and use its
entry widgets (tab.rn_old / rn_new / rn_pw / pw_old / pw_new / pw_conf).
Policy (owner): every user changes ONLY their own password; only the
admin may change another user's password, and only via the server API;
a username can be changed only by the admin.
"""
from tkinter import messagebox
import tkinter as tk

from src.config.strings import t
from src.models.database import get_setting
from src.ui.rounded import rounded_button
from src.ui.rounded_frame import RoundedFrame
from src.ui.rounded_widgets import RoundedEntry
from src.utils.auth import change, get_current_role, get_current_user, rename_user, verify
from src.utils.finance_auth import change_finance_password as change_finance_password_local


def _L(tab):
    """Active language of the Settings tab (set at build time)."""
    return getattr(tab, "lang", None) or getattr(getattr(tab, "app", None), "lang", "en") or "en"


def rename_user_ui(tab):
    user, role = get_current_user(), get_current_role()
    old, new, pw = tab.rn_old.get().strip(), tab.rn_new.get().strip(), tab.rn_pw.get()
    if not user or role != "admin":
        return messagebox.showerror(t("settings.rename_title", _L(tab)), t("settings.rename_admin_only_msg", _L(tab)))
    if not verify(user, pw):
        return messagebox.showerror(t("settings.rename_title", _L(tab)), t("settings.rename_wrong_pw", _L(tab)))
    ok, msg = rename_user(user, role, old, new)
    if not ok:
        return messagebox.showerror(t("settings.rename_title", _L(tab)), msg)
    url = (get_setting("sync_server_url", "") or "").strip()
    if not url:
        return messagebox.showinfo(t("settings.rename_title", _L(tab)), t("settings.rename_local", _L(tab)))
    from src.models.sync import SyncClient
    cl = SyncClient(url)
    ok_login, _ = cl.login(user, pw)
    if not ok_login:
        return messagebox.showinfo(t("settings.rename_title", _L(tab)), t("settings.rename_local_server_fail_login", _L(tab)))
    ok_srv, err = cl.rename_user(old, new)
    if ok_srv:
        messagebox.showinfo(t("settings.rename_title", _L(tab)), t("settings.rename_both", _L(tab)))
    else:
        messagebox.showinfo(t("settings.rename_title", _L(tab)), t("settings.rename_server_failed", _L(tab)).format(err=err))


def change_password(tab):
    user = get_current_user()
    old, new, conf = tab.pw_old.get(), tab.pw_new.get(), tab.pw_conf.get()
    if not user:
        return messagebox.showerror(t("settings.pw_title", _L(tab)), t("settings.pw_not_logged", _L(tab)))
    if len(new) < 4:
        return messagebox.showerror(t("settings.pw_title", _L(tab)), t("settings.pw_too_short", _L(tab)))
    if new != conf:
        return messagebox.showerror(t("settings.pw_title", _L(tab)), t("settings.pw_mismatch", _L(tab)))
    ok, msg = change(user, old, user, new)
    if not ok:
        return messagebox.showerror(t("settings.pw_title", _L(tab)), msg)
    url = (get_setting("sync_server_url", "") or "").strip()
    if not url:
        return messagebox.showinfo(t("settings.pw_title", _L(tab)), t("settings.pw_local", _L(tab)))
    from src.models.sync import SyncClient
    cl = SyncClient(url)
    ok_login, _ = cl.login(user, old)
    if not ok_login:
        return messagebox.showinfo(t("settings.pw_title", _L(tab)), t("settings.pw_local_server_fail", _L(tab)))
    ok_srv, err = cl.change_password(old, new)
    if ok_srv:
        messagebox.showinfo(t("settings.pw_title", _L(tab)), t("settings.pw_both", _L(tab)))
    else:
        messagebox.showinfo(t("settings.pw_title", _L(tab)), t("settings.pw_server_failed", _L(tab)).format(err=err))


def change_finance_password(tab):
    """Change the CURRENT user's OWN finance password (round 59).
    The old password is the old FINANCE password when one is set,
    else the LOGIN password. Local change first, then the sync server
    when a sync URL is set (server login with the LOGIN password,
    exactly like the login-password change)."""
    lang = _L(tab)
    user = get_current_user()
    if not user:
        return messagebox.showerror(t("settings.fpw_title", lang), t("settings.fpw_not_logged", lang))
    old = tab.fpw_old.get(); new = tab.fpw_new.get(); conf = tab.fpw_conf.get()
    if len(new) < 4:
        return messagebox.showerror(t("settings.fpw_title", lang), t("settings.fpw_too_short", lang))
    if new != conf:
        return messagebox.showerror(t("settings.fpw_title", lang), t("settings.fpw_mismatch", lang))
    ok, err = change_finance_password_local(user, old, new)
    if not ok:
        return messagebox.showerror(t("settings.fpw_title", lang),
                                    t("settings.fpw_wrong_old", lang) if err == "wrong_old" else err)
    url = (get_setting("sync_server_url", "") or "").strip()
    if not url:
        return messagebox.showinfo(t("settings.fpw_title", lang), t("settings.fpw_local", lang))
    from src.models.sync import SyncClient
    from src.models.sync_finance import change_finance_password as server_change
    try:
        cl = SyncClient(url)
        ok_login, _ = cl.login(user, tab.fpw_login.get())
        if not ok_login:
            return messagebox.showinfo(t("settings.fpw_title", lang), t("settings.fpw_local_server_fail", lang))
        sok, serr = server_change(cl, old, new)
        if sok:
            return messagebox.showinfo(t("settings.fpw_title", lang), t("settings.fpw_both", lang))
        return messagebox.showinfo(t("settings.fpw_title", lang), t("settings.fpw_server_failed", lang).format(err=serr or ""))
    except Exception as e:
        return messagebox.showinfo(t("settings.fpw_title", lang), t("settings.fpw_server_failed", lang).format(err=e))


def build_password_frames(tab, body, th):
    """Both password frames in the account tab: the login-password
    frame (unchanged from settings_ui.py) and the new Change Finance
    Password frame (round 59) for the user's OWN finance password.
    The login-password field is only the sync-server token; when
    standalone it is ignored."""
    pf = RoundedFrame(body, bg=th["panel"], border=th["border"], title=t("settings.pw_frame", tab.lang), title_fg=th["text"]); pf.pack(fill="x", padx=10, pady=8); pf = pf.inner
    tab.pw_old = RoundedEntry(pf, width=14, show="•"); tab.pw_old.grid(row=0, column=1, padx=4)
    tab.pw_new = RoundedEntry(pf, width=14, show="•"); tab.pw_new.grid(row=0, column=3, padx=4)
    tab.pw_conf = RoundedEntry(pf, width=14, show="•"); tab.pw_conf.grid(row=1, column=1, padx=4)
    for (r, c, txt) in [(0, 0, t("settings.pw_old", tab.lang)), (0, 2, t("settings.pw_new", tab.lang)), (1, 0, t("settings.pw_confirm", tab.lang))]:
        tk.Label(pf, text=txt, bg=th["panel"], fg=th["text"]).grid(row=r, column=c, padx=6, pady=4)
    tk.Label(pf, text=t("settings.pw_note", tab.lang),
             bg=th["panel"], fg=th["muted"]).grid(row=2, column=0, columnspan=5, sticky="w", padx=6, pady=(2, 0))
    rounded_button(pf, text=t("settings.pw_change", tab.lang), bg=th["accent"], fg="white", relief="flat",
              command=lambda: change_password(tab)).grid(row=0, column=4, rowspan=2, padx=8, sticky="ns")
    ff = RoundedFrame(body, bg=th["panel"], border=th["border"], title=t("settings.fpw_frame", tab.lang), title_fg=th["text"]); ff.pack(fill="x", padx=10, pady=8); ff = ff.inner
    tab.fpw_login = RoundedEntry(ff, width=14, show="•"); tab.fpw_login.grid(row=0, column=1, padx=4)
    tab.fpw_old = RoundedEntry(ff, width=14, show="•"); tab.fpw_old.grid(row=0, column=3, padx=4)
    tab.fpw_new = RoundedEntry(ff, width=14, show="•"); tab.fpw_new.grid(row=1, column=1, padx=4)
    tab.fpw_conf = RoundedEntry(ff, width=14, show="•"); tab.fpw_conf.grid(row=1, column=3, padx=4)
    for (r, c, txt) in [(0, 0, t("settings.fpw_login", tab.lang)), (0, 2, t("settings.fpw_old", tab.lang)), (1, 0, t("settings.fpw_new", tab.lang)), (1, 2, t("settings.fpw_confirm", tab.lang))]:
        tk.Label(ff, text=txt, bg=th["panel"], fg=th["text"]).grid(row=r, column=c, padx=6, pady=4)
    tk.Label(ff, text=t("settings.fpw_note", tab.lang),
             bg=th["panel"], fg=th["muted"]).grid(row=2, column=0, columnspan=5, sticky="w", padx=6, pady=(2, 0))
    rounded_button(ff, text=t("settings.fpw_change", tab.lang), bg=th["accent"], fg="white", relief="flat",
              command=lambda: change_finance_password(tab)).grid(row=0, column=4, rowspan=2, padx=8, sticky="ns")
