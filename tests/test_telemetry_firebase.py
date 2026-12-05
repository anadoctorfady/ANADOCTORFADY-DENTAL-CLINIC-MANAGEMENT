"""Firebase telemetry: same 7 fields (R38 country, R60 sent_at, R63 city + first_seen), PUT
to /installs/<id>.json every hour, silent on offline/denied, server POST untouched.
R61: the owner's URL is the seeded DEFAULT (telemetry.py only). All network calls mocked."""
import json, time, urllib.error
from pathlib import Path
from unittest.mock import patch
from src.models import telemetry as T
from src.models.database import get_connection, set_setting
ROOT = Path(__file__).resolve().parent.parent
FAKE_FB = "https://example.firebaseio.com"  # dummy root, shape only — never a real write
# Fragments of the owner's real Firebase URL: must not appear in src/.
FORBIDDEN = ("firebaseio.com", "anadoctorfady-default-rtdb")
class _Resp:
    def __init__(self, status=200): self.status = status
    def __enter__(self): return self
    def __exit__(self, *a): return False
def _clear(key):
    c = get_connection(); c.execute("DELETE FROM settings WHERE key=?", (key,))
    c.commit(); c.close()
def _reset():
    for k in ("telemetry_url", "firebase_url", "telemetry_last_sent", "telemetry_last_sent_firebase",
              "telemetry_last_denied", "telemetry_last_denied_firebase", "telemetry_first_seen", "telemetry_stats_counted"): _clear(k)
    # R64: raw DELETEs bypass set_setting(), so the module-level settings
    # cache can stay stale (WAL mode: a live watcher connection keeps the
    # main-file fingerprint frozen). Drop it so cleared keys read as cleared.
    from src.models import database
    database._SETTINGS_CACHE = None
    set_setting("telemetry_last_sent", "0")
    set_setting("telemetry_last_sent_firebase", "0")
def _capture(calls):
    def fake(req, timeout=None): calls.append(req); return _Resp(200)
    return fake
def _owner_rules():
    # The exact rules JSON the owner pastes in the console Rules tab, read from the shipped file.
    return json.loads((ROOT / "firebase_rules_r63.json").read_text(encoding="utf-8"))
def test_firebase_payload_exactly_seven_keys():
    # R38 country (4th), R60 sent_at (5th), R63 city + first_seen (6th, 7th).
    with patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        p = T.build_payload()
    assert set(p) == {"install_id", "app_version", "platform", "country", "city", "first_seen", "sent_at"}
    assert p["platform"] == "windows" and "country" in p
    assert p["sent_at"].endswith("Z") and len(p["sent_at"]) == 20
def test_firebase_put_shape():
    _reset(); T.set_firebase_url(FAKE_FB + "/")  # trailing slash: no double-up
    calls = []
    with patch("urllib.request.urlopen", _capture(calls)), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        assert T.maybe_send_firebase() is True
        body = json.loads(calls[0].data.decode())
        assert body["country"] == T.build_payload()["country"]
    # R63: main PUT + 5 stats PUTs (shape pinned in test_r63_firebase_stats).
    assert len(calls) == 6; req = calls[0]
    iid = T.get_or_create_install_id()
    assert req.get_method() == "PUT"
    assert req.full_url == FAKE_FB + "/installs/" + iid + ".json"
    assert "//installs/" not in req.full_url
    assert set(body) == {"install_id", "app_version", "platform", "country", "city", "first_seen", "sent_at"}
    assert body["install_id"] == iid and body["app_version"] == T.APP_VERSION and body["sent_at"].endswith("Z")
    assert float(T._last_sent_ts("telemetry_last_sent_firebase")) > 0
    _reset()
def test_no_firebase_url_no_send():
    _reset(); T.set_firebase_url("")
    def boom(req, timeout=None):
        raise AssertionError("urlopen must not be called with no URL")
    with patch("urllib.request.urlopen", boom):
        assert T.maybe_send_firebase() is False
        assert T.maybe_send() is False
    _reset()
def test_firebase_not_due_no_send():
    _reset(); T.set_firebase_url(FAKE_FB)
    set_setting("telemetry_last_sent_firebase", str(time.time()))
    assert T.is_due_firebase() is False
    with patch("urllib.request.urlopen",
               side_effect=AssertionError("must not send when not due")):
        assert T.maybe_send_firebase() is False
    _reset()
def test_firebase_urlerror_silent_false():
    _reset(); T.set_firebase_url(FAKE_FB)
    err = urllib.error.URLError("offline")
    with patch("urllib.request.urlopen", side_effect=err):
        assert T.maybe_send_firebase() is False
        assert T._send_firebase() == "failed"
        assert T.maybe_send() is False  # never raises
    assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    _reset()
def test_firebase_denied_distinguishable():
    _reset(); T.set_firebase_url(FAKE_FB)
    for code in (401, 403):
        err = urllib.error.HTTPError(FAKE_FB, code, "Denied", {}, None)
        with patch("urllib.request.urlopen", side_effect=err):
            assert T._send_firebase() == "denied"  # distinct from "failed"
            assert T.maybe_send_firebase() is False
            assert T.maybe_send() is False  # still silent False, no raise
        assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    _reset()
def test_firebase_denied_silent_stays_due():
    """Denied (401/403): never raises, shows no UI, never updates the last-sent
    timestamp — stays due, but the watcher backs off for an hour instead of retrying."""
    _reset(); T.set_firebase_url(FAKE_FB)
    src = (ROOT / "src" / "models" / "telemetry.py").read_text(encoding="utf-8")
    assert "tkinter" not in src and "messagebox" not in src  # no UI ever
    for code in (401, 403):
        err = urllib.error.HTTPError(FAKE_FB, code, "Denied", {}, None)
        with patch("urllib.request.urlopen", side_effect=err):
            assert T._send_firebase() == "denied"
            assert T.maybe_send_firebase() is False
            assert T.maybe_send() is False  # silent False, no raise
        assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
        assert T.is_due_firebase() is True  # stays due: next launch only
    _reset()
def test_firebase_denied_backs_off_for_an_hour():
    """Denied: not retried every 60s — backs off an hour, then pending."""
    from src.models import telemetry_watcher as W
    _reset(); T.set_firebase_url(FAKE_FB)
    err = urllib.error.HTTPError(FAKE_FB, 403, "Denied", {}, None)
    with patch("urllib.request.urlopen", side_effect=err):
        assert T.maybe_send_firebase() is False
    assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    assert T.is_due_firebase() is True and W._any_pending() is False
    set_setting("telemetry_last_denied_firebase", str(time.time() - 3601))
    assert W._any_pending() is True
    _reset()
def test_firebase_rules_snippet_in_docs():
    """The rules the owner pastes must match the implemented PUTs:
    write allowed under installs/$install_id and under the stats
    leaves only, denied everywhere else. R63: stats counters are
    numbers, first_send write-only-if-absent, last_send a string."""
    rules = _owner_rules()["rules"]  # the pasted rules, checked below
    assert rules[".read"] is False and rules[".write"] is False
    assert set(rules) == {"installs", "stats", ".read", ".write"}
    node = rules["installs"]["$install_id"]
    assert node[".write"] is True and node[".read"] is False
    stats = rules["stats"]
    assert stats[".read"] is False
    assert stats["meta"]["first_send"][".write"] == "!data.exists()"
    def walk(d):  # every .read/.write in the tree; only the leaves above may be True
        for k, v in d.items():
            if k in (".read", ".write"): yield v
            elif isinstance(v, dict): yield from walk(v)
    assert [v for v in walk(rules) if v is True] == [True] * 5
def test_server_post_unchanged_when_firebase_empty():
    _reset(); T.set_url("https://stats.example.com/ping"); T.set_firebase_url("")
    calls = []
    with patch("urllib.request.urlopen", _capture(calls)), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        assert T.maybe_send() is True
    assert len(calls) == 1
    assert calls[0].get_method() == "POST"
    assert calls[0].full_url == "https://stats.example.com/ping"
    assert json.loads(calls[0].data.decode())["install_id"] == T.get_or_create_install_id()
    assert T._last_sent_ts() > 0  # server clock marked
    assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    _reset()
def test_server_failure_does_not_block_firebase():
    _reset(); T.set_url("https://stats.example.com/ping"); T.set_firebase_url(FAKE_FB)
    def fake(req, timeout=None):
        if req.get_method() == "POST": raise urllib.error.URLError("server down")
        return _Resp(200)
    with patch("urllib.request.urlopen", fake):
        assert T.maybe_send() is True  # firebase saved it
    assert T._last_sent_ts() == 0.0  # server still due: retries next time
    assert T._last_sent_ts("telemetry_last_sent_firebase") > 0
    _reset()
def test_firebase_failure_does_not_block_server():
    _reset(); T.set_url("https://stats.example.com/ping"); T.set_firebase_url(FAKE_FB)
    def fake(req, timeout=None):
        if req.get_method() == "PUT": raise urllib.error.URLError("firebase down")
        return _Resp(200)
    with patch("urllib.request.urlopen", fake):
        assert T.maybe_send() is True  # server saved it
    assert T._last_sent_ts() > 0
    assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    _reset()
def test_payload_build_failure_never_raises():
    """R40 hardening: build_payload() used to be called OUTSIDE the try in
    _send_firebase, so a build error killed the Firebase leg on every launch."""
    _reset(); T.set_firebase_url(FAKE_FB)
    def boom():
        raise RuntimeError("payload build exploded")
    with patch.object(T, "build_payload", boom):
        assert T._send_firebase() == "failed"
        assert T.maybe_send_firebase() is False
        assert T.maybe_send() is False  # still silent, no raise
    assert T._last_sent_ts("telemetry_last_sent_firebase") == 0.0
    _reset()
def test_no_hardcoded_firebase_url_in_source():
    # R61: the seeded DEFAULT_FB_URL line in telemetry.py is the ONE
    # allowed occurrence (owner order 2026-11-30); the fragments stay
    # forbidden everywhere else in src/.
    hits = []
    for p in (ROOT / "src").rglob("*.py"):
        for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if any(f in ln for f in FORBIDDEN) and "DEFAULT_FB_URL" not in ln:
                hits.append(f"{p}:{i}")
    assert hits == [], hits
def test_no_secrets_in_telemetry_source():
    text = (ROOT / "src" / "models" / "telemetry.py").read_text(encoding="utf-8")
    for frag in ("api_key", "apikey", "service_account", "serviceAccount",
                 "auth_token", "private_key"):
        assert frag not in text.lower(), frag
