"""Per-user FINANCE password (round 59): a password for Finance alone,
separate from the login password.

The finance gate verifies THIS password instead of the login password.
Fallback / migration: a user with NO finance password set still
unlocks Finance with their LOGIN password, exactly as before; the
moment a finance password is set, only it unlocks Finance for that
user. Same unsalted SHA256 as the local login password. Role scoping
is untouched (the gate caller still decides the scope from the role);
the 15-minute auto-lock is untouched.
"""
import sqlite3

from src.models.database import get_connection
from src.utils.auth import get_user_role, hash_pw, verify


def _row(username):
    """(password_hash, finance_password_hash) for `username`, or None.
    Never raises: a missing column (pre-round-59 DB) reads as no
    finance password, so the login-password fallback still works."""
    try:
        conn = get_connection(); cur = conn.cursor()
        cur.execute("SELECT password_hash, finance_password_hash FROM users WHERE username=?", (username or "",))
        row = cur.fetchone(); conn.close()
        return row
    except sqlite3.OperationalError:
        return None


def has_finance_password(username):
    """True once the user has set a finance password."""
    row = _row(username)
    return bool(row and row[1])


def verify_finance(username, password):
    """The finance gate's check: the finance password when one is set,
    else the login password (fallback). False for unknown users."""
    row = _row(username)
    if not row:
        return False
    if row[1]:
        return hash_pw(password or "") == row[1]
    return verify(username, password or "")


def change_finance_password(username, old_password, new_password):
    """Change the user's OWN finance password. The old password is the
    old FINANCE password when one is set, else the LOGIN password.
    New password min 4 chars. Returns (ok, error-code-or-None)."""
    row = _row(username)
    if not row:
        return False, "no_user"
    if len(new_password or "") < 4:
        return False, "too_short"
    if row[1]:
        if hash_pw(old_password or "") != row[1]:
            return False, "wrong_old"
    elif not verify(username, old_password or ""):
        return False, "wrong_old"
    conn = get_connection(); cur = conn.cursor()
    cur.execute("UPDATE users SET finance_password_hash=? WHERE username=?", (hash_pw(new_password), username))
    conn.commit(); conn.close()
    return True, None


def reset_finance_password(admin_username, target_username, new_password):
    """ADMIN ONLY: reset ANY user's finance password without the old
    one (mirrors the settled password policy). Min 4 chars.
    Returns (ok, error-code-or-None)."""
    if (get_user_role(admin_username) or "doctor") != "admin":
        return False, "not_admin"
    if _row(target_username) is None:
        return False, "no_user"
    if len(new_password or "") < 4:
        return False, "too_short"
    conn = get_connection(); cur = conn.cursor()
    cur.execute("UPDATE users SET finance_password_hash=? WHERE username=?", (hash_pw(new_password), target_username))
    conn.commit(); conn.close()
    return True, None
