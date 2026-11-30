"""Round 59 finance password (per-user, separate from login password).

Local: set/change with the old password required (old FINANCE
password when one is set, else the LOGIN password); the gate unlocks
with the finance password and REFUSES the login password once one is
set; fallback to the login password when none is set; wrong finance
password refused; role scopes preserved; the 15-minute auto-lock
still re-locks; admin reset. Server: the same policy over
POST /auth/change-finance-password + the SyncClient helper
end-to-end. Sync definition: the local gate + the server-side copy
are changed via the API exactly like the login password today;
offline standalone works fully from the local store.
"""
import json, os, sys, tempfile, threading, time, uuid, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import src.utils.finance_auth as fa
import src.utils.finance_gate as fg_mod
from src.models.database import get_setting, set_setting
from src.models.permissions import finance_scope
from src.utils import auth
from src.utils.finance_gate import FinanceGate

_RUN = uuid.uuid4().hex[:8]  # unique per run: fixed names already exist in the fixture
def _u(name):
    return f"{name}_{_RUN}"


def _user(name, pw, role="doctor"):
    ok, msg = auth.create_user("admin", name, pw, role)
    assert ok, msg


def test_fallback_login_password_when_none_set():
    _user(_u("fpw_f1"), "login1")
    assert not fa.has_finance_password(_u("fpw_f1"))
    assert fa.verify_finance(_u("fpw_f1"), "login1") is True
    assert fa.verify_finance(_u("fpw_f1"), "other") is False
    assert FinanceGate().try_unlock(_u("fpw_f1"), "login1") is True


def test_set_then_only_finance_unlocks():
    _user(_u("fpw_f2"), "login2")
    assert fa.change_finance_password(_u("fpw_f2"), "login2", "fin2") == (True, None)
    assert fa.has_finance_password(_u("fpw_f2"))
    assert fa.verify_finance(_u("fpw_f2"), "login2") is False
    assert fa.verify_finance(_u("fpw_f2"), "fin2") is True
    g = FinanceGate()
    assert g.try_unlock(_u("fpw_f2"), "login2") is False
    assert g.try_unlock(_u("fpw_f2"), "fin2") is True


def test_change_requires_old_and_wrong_old_refused():
    _user(_u("fpw_f3"), "login3")
    assert fa.change_finance_password(_u("fpw_f3"), "wrong", "fin3") == (False, "wrong_old")
    assert fa.change_finance_password(_u("fpw_f3"), "login3", "fin3") == (True, None)
    assert fa.change_finance_password(_u("fpw_f3"), "login3", "finX") == (False, "wrong_old")
    assert fa.change_finance_password(_u("fpw_f3"), "fin3", "fin4") == (True, None)
    assert fa.change_finance_password(_u("fpw_f3"), "fin4", "abc") == (False, "too_short")
    assert fa.change_finance_password("nobody", "x", "fin9") == (False, "no_user")
    assert fa.verify_finance("nobody", "x") is False


def test_role_scopes_preserved_after_unlock():
    _user(_u("fpw_doc"), "docpw", "doctor")
    _user(_u("fpw_nurse"), "nursepw", "nurse")
    assert fa.change_finance_password(_u("fpw_doc"), "docpw", "findoc") == (True, None)
    assert FinanceGate().try_unlock(_u("fpw_doc"), "findoc") is True
    assert finance_scope("admin") == "full"
    assert finance_scope("doctor") == "own"
    assert finance_scope("nurse") == "none"
    assert finance_scope(auth.get_user_role(_u("fpw_doc"))) == "own"
    assert finance_scope(auth.get_user_role(_u("fpw_nurse"))) == "none"


def test_auto_lock_still_relocks():
    _user(_u("fpw_f5"), "login5")
    assert fa.change_finance_password(_u("fpw_f5"), "login5", "fin5") == (True, None)
    g = FinanceGate()
    assert g.try_unlock(_u("fpw_f5"), "fin5") is True
    fg_mod.TIMEOUT_SECONDS = 1
    try:
        time.sleep(1.2)
        assert g.is_unlocked is False
        assert g.try_unlock(_u("fpw_f5"), "fin5") is True
    finally:
        fg_mod.TIMEOUT_SECONDS = 900


def test_admin_reset():
    _user(_u("fpw_adm"), "admpw", "admin")
    _user(_u("fpw_tgt"), "tgtpw", "doctor")
    assert fa.reset_finance_password(_u("fpw_tgt"), _u("fpw_tgt"), "newfin") == (False, "not_admin")
    assert fa.reset_finance_password(_u("fpw_adm"), _u("fpw_tgt"), "abc") == (False, "too_short")
    assert fa.reset_finance_password(_u("fpw_adm"), "nobody", "newfin") == (False, "no_user")
    assert fa.reset_finance_password(_u("fpw_adm"), _u("fpw_tgt"), "newfin") == (True, None)
    assert fa.verify_finance(_u("fpw_tgt"), "tgtpw") is False
    assert fa.verify_finance(_u("fpw_tgt"), "newfin") is True


def _start():
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "server"))
    import sync_server
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False); tmp.close()
    sync_server.DB_PATH = Path(tmp.name); sync_server.init_db(Path(tmp.name))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), sync_server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv, tmp.name


def _req(url, method, path, body=None, token=None):
    h = {"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})}
    req = urllib.request.Request(url + path, data=json.dumps(body or {}).encode(), method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read().decode() or "{}")


def _login(url, u, p):
    st, r = _req(url, "POST", "/auth/login", {"username": u, "password": p})
    assert st == 200, r
    return r["token"]


def test_server_finance_password_round_trip():
    url, srv, db = _start()
    try:
        admin = _login(url, "fady", "1234")
        st, r = _req(url, "POST", "/users", {"username": "fpwdoc", "password": "docpass", "role": "doctor"}, admin); assert st == 201, r
        doc = _login(url, "fpwdoc", "docpass")
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "docpass", "new_password": "findoc"}, doc); assert st == 200, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "docpass", "new_password": "x1234"}, doc); assert st == 401, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "nope", "new_password": "x1234"}, doc); assert st == 401, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "findoc", "new_password": "abc"}, doc); assert st == 400, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"username": "fady", "new_password": "hack"}, doc); assert st == 403, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"username": "fpwdoc", "new_password": "reset1"}, admin); assert st == 200, r
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "reset1", "new_password": "findoc2"}, doc); assert st == 200, r
        from src.models.sync import SyncClient
        from src.models.sync_finance import change_finance_password as client_change
        cl = SyncClient(url, "main")
        ok, _info = cl.login("fpwdoc", "docpass"); assert ok
        ok, err = client_change(cl, "findoc2", "findoc3"); assert ok, err
        st, r = _req(url, "POST", "/auth/change-finance-password", {"old_password": "findoc3", "new_password": "findoc4"}, doc); assert st == 200, r
        assert _login(url, "fpwdoc", "docpass")
    finally:
        srv.shutdown(); srv.server_close(); os.unlink(db)


class _E:
    def __init__(self, v): self._v = v
    def get(self): return self._v


def test_settings_handler_local_only():
    import src.ui.settings_account as sa
    _user(_u("fpw_h"), "login9")
    old_url = get_setting("sync_server_url", "")
    set_setting("sync_server_url", "")
    auth.set_current_user(_u("fpw_h"))
    calls = []
    stub = SimpleNamespace(showinfo=lambda t, m: calls.append(("info", t, m)),
                           showerror=lambda t, m: calls.append(("error", t, m)))
    old_box = sa.messagebox; sa.messagebox = stub
    try:
        tab = SimpleNamespace(lang="en", fpw_login=_E(""), fpw_old=_E("login9"),
                              fpw_new=_E("fin9"), fpw_conf=_E("fin9"))
        sa.change_finance_password(tab)
        assert fa.verify_finance(_u("fpw_h"), "fin9") is True
        assert calls[-1] == ("info", "Finance password", "Finance password changed on this device")
        tab2 = SimpleNamespace(lang="en", fpw_login=_E(""), fpw_old=_E("nope"),
                               fpw_new=_E("finX"), fpw_conf=_E("finX"))
        sa.change_finance_password(tab2)
        assert calls[-1][0] == "error"
        assert fa.verify_finance(_u("fpw_h"), "fin9") is True
    finally:
        sa.messagebox = old_box; set_setting("sync_server_url", old_url)
        auth.set_current_user(None)


def test_users_tab_reset_handler():
    import src.ui.users_finance as uf
    _user(_u("fpw_ra"), "rapw", "admin")
    _user(_u("fpw_rt"), "rtpw", "doctor")
    auth.set_current_user(_u("fpw_ra"))
    says = []
    tab = SimpleNamespace(lang="en", _perm_selected_user=lambda: _u("fpw_rt"),
                          _server_client=lambda: (None, "no-url"),
                          _say=lambda title, text, error=False: says.append((title, text, error)))
    answers = iter(["newfin", "newfin"])
    old_dlg = uf.simpledialog
    uf.simpledialog = SimpleNamespace(askstring=lambda *a, **k: next(answers))
    try:
        uf.reset_finance_password(tab)
    finally:
        uf.simpledialog = old_dlg; auth.set_current_user(None)
    assert fa.verify_finance(_u("fpw_rt"), "newfin") is True
    assert says and "reset on this device" in says[-1][1]
