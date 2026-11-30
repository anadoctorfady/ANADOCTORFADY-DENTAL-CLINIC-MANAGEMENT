"""SyncClient helper for the finance password (round 59).

Kept out of src/models/sync.py (at its 200-line cap): the client call
for POST /auth/change-finance-password, mirroring
SyncClient.change_password. The server verifies the old finance
password (or the login-password fallback) itself, exactly like the
login password; offline standalone works fully from the local store.
"""


def change_finance_password(client, old_password, new_password, username=None):
    """POST the finance-password change; returns (ok, error-or-None).
    old_password None = admin reset of another user (username given)."""
    body = {"new_password": new_password}
    if old_password is not None:
        body["old_password"] = old_password
    if username is not None:
        body["username"] = username
    st, data = client._req("POST", "/auth/change-finance-password", body)
    if st == 200 and isinstance(data, dict) and data.get("ok"):
        return True, None
    if isinstance(data, dict):
        return False, data.get("error") or f"http {st}"
    return False, str(data) or f"http {st}"
