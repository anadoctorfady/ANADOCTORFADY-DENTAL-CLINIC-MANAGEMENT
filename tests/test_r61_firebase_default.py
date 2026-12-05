"""Round 61: Firebase URL seeded as the DEFAULT (owner order 2026-11-30,
"add the default URL") — fresh installs send stats from first launch.
Supersedes test_firebase_url_empty_by_default (deleted with cause from
test_telemetry_firebase.py). The three behaviours: fresh (key absent)
-> default URL and sends; explicitly cleared (stored "") -> empty and
sends nothing; custom URL respected. All network calls are mocked."""
import json
from unittest.mock import patch
from src.models import telemetry as T
from src.models.database import get_connection, set_setting


def _clear(key):
    c = get_connection(); c.execute("DELETE FROM settings WHERE key=?", (key,)); c.commit(); c.close()


def _reset():
    for k in ("telemetry_url", "firebase_url", "telemetry_last_sent",
              "telemetry_last_sent_firebase", "telemetry_last_denied",
              "telemetry_last_denied_firebase", "telemetry_first_seen",
              "telemetry_stats_counted"):
        _clear(k)
    # R64: raw DELETEs bypass set_setting(), so the module-level settings
    # cache can stay stale (WAL mode: a live watcher connection keeps the
    # main-file fingerprint frozen). Drop it so cleared keys read as cleared.
    from src.models import database
    database._SETTINGS_CACHE = None
    set_setting("telemetry_last_sent", "0")
    set_setting("telemetry_last_sent_firebase", "0")


class _Resp:
    def __init__(self, status=200): self.status = status
    def __enter__(self): return self
    def __exit__(self, *a): return False


def _capture(calls):
    def fake(req, timeout=None): calls.append(req); return _Resp(200)
    return fake


def test_firebase_url_default_seeded():
    _reset()  # deletes the key: fresh-install state
    assert T.get_firebase_url() == T.DEFAULT_FB_URL == "https://anadoctorfady-default-rtdb.firebaseio.com/"
    T.set_firebase_url("")
    assert T.get_firebase_url() == ""
    T.set_firebase_url("  https://example.firebaseio.com  ")
    assert T.get_firebase_url() == "https://example.firebaseio.com"
    T.set_firebase_url("")
    assert T.get_firebase_url() == ""
    _reset()


def test_fresh_install_sends_to_default_firebase():
    _reset(); calls = []
    with patch("urllib.request.urlopen", _capture(calls)), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        assert T.maybe_send_firebase() is True
    # R63: the main PUT is followed by the 5 stats PUTs.
    assert len(calls) == 6 and calls[0].get_method() == "PUT"
    assert calls[0].full_url == T.DEFAULT_FB_URL + "installs/" + T.get_or_create_install_id() + ".json"
    body = json.loads(calls[0].data.decode())
    assert set(body) == {"install_id", "app_version", "platform", "country",
                         "city", "first_seen", "sent_at"}
    _reset()
