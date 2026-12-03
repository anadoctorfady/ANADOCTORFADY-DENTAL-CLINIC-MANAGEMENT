"""Telemetry: silent automatic, always ON (no off switch), every
hour (round 40, owner decision 2026-11-21 — was every 4h),
only 7 fields, offline silent. ROUND-38 RE-PIN (owner-directed):
the payload was exactly 3 fields until the owner confirmed Firebase
receives installs but never the country — `country` is now a field,
derived from the IP first (geo_ip), on-device fallback. Round-60
fix: `sent_at` (UTC send time) is the 5th field, and the watcher
sends at once on offline→online reconnection, bypassing the hourly
cap — never while a denial backoff runs. Round 63: `city` (from the
IP, "unknown" on fallback) is the 6th field and `first_seen` (first
successful send, stored once) the 7th. Nothing else about the
payload may ever appear (no ip / name / patient data)."""
import importlib.util
import time
import uuid
from datetime import datetime
from pathlib import Path
from src.models import telemetry as T
from src.models.database import get_connection, set_setting
ROOT = Path(__file__).resolve().parent.parent
def _clear(key):
    c = get_connection(); c.execute("DELETE FROM settings WHERE key=?", (key,)); c.commit(); c.close()
def _server():
    spec = importlib.util.spec_from_file_location("tserver", ROOT / "server" / "telemetry_server.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def test_install_id_stable_uuid():
    a, b = T.get_or_create_install_id(), T.get_or_create_install_id()
    assert a == b and str(uuid.UUID(a)) == a
def test_payload_exactly_seven_keys():
    # Round 38: was test_payload_exactly_three_keys; country added.
    # Round-60 fix: sent_at (UTC send time) is the 5th field.
    # Round 63: city (6th, from the IP) + first_seen (7th, first
    # successful send, stored once) added for Firebase-visible stats.
    from src.models import geo_ip
    geo_ip._reset_cache()
    _clear("telemetry_first_seen")
    with patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        p = T.build_payload()
    assert set(p) == {"install_id", "app_version", "platform", "country",
                      "city", "first_seen", "sent_at"}
    assert p["app_version"] == "2.2.1"  # round 62 version bump (was 2.2.0)
    assert p["platform"] == "windows" and "ip" not in p and "name" not in p and "patient" not in str(p)
    assert p["country"] == "unknown" or (len(p["country"]) == 2 and p["country"].isalpha())
    assert p["city"] == "unknown"  # IP lookup stubbed to ("", "")
    assert p["first_seen"] == p["sent_at"]  # nothing stored yet: first send is now
    sent = datetime.strptime(p["sent_at"], "%Y-%m-%dT%H:%M:%SZ")
    assert abs((datetime.utcnow() - sent).total_seconds()) < 120
    geo_ip._reset_cache()
def test_always_on_no_off_switch():
    # R40 re-pin: interval is 1h by owner decision 2026-11-21 (was 4).
    assert T.TELEMETRY_INTERVAL_HOURS == 1
    assert T.is_enabled() is True
    assert not hasattr(T, "set_enabled")
def test_interval_one_hour():
    # R40 re-pin (was test_interval_four_hours): the due threshold
    # is 1h by owner decision 2026-11-21 (was 4h).
    now = time.time()
    set_setting("telemetry_last_sent", str(now))
    assert T.is_due(now) is False
    set_setting("telemetry_last_sent", str(now - 1800))  # 30 min ago: not due
    assert T.is_due(now) is False
    set_setting("telemetry_last_sent", str(now - 3600 - 1))  # 1h+: due
    assert T.is_due(now) is True
    set_setting("telemetry_last_sent", "2000-01-01")  # legacy date: due
    assert T.is_due(now) is True
    _clear("telemetry_last_sent")
def test_no_url_no_send():
    _clear("telemetry_last_sent"); T.set_url(""); T.set_firebase_url("")  # R61: Firebase now has a seeded default; clear it to test "no URL"
    assert T.maybe_send() is False; T.set_url("")
def test_unreachable_url_silent():
    set_setting("telemetry_last_sent", "0")  # due, so it attempts
    T.set_url("http://127.0.0.1:9/ping")
    T.set_firebase_url("")  # R61: seeded default would otherwise PUT to the real Firebase
    assert T.maybe_send() is False  # no exception, no crash
    assert T._last_sent_ts() == 0.0  # failed send must not mark sent
    T.set_url(""); _clear("telemetry_last_sent")
def test_no_toggle_in_settings_ui():
    text = (ROOT / "src" / "ui" / "settings_ui.py").read_text(encoding="utf-8")
    assert "tel_var" not in text and "set_enabled" not in text
    assert "is_enabled" not in text and "Checkbutton" not in text
def test_server_rejects_extra_fields():
    s, good = _server(), {"install_id": str(uuid.uuid4()), "app_version": "2.2.0", "platform": "windows"}
    assert s.validate_payload(good) is True  # legacy 3-field client still ok
    # Round 38: a valid client country is now ACCEPTED (was rejected).
    assert s.validate_payload({**good, "country": "SY"}) is True
    assert s.validate_payload({**good, "country": "unknown"}) is True
    assert s.validate_payload({**good, "country": "Syria"}) is False
    assert s.validate_payload({**good, "name": "Fady"}) is False
    assert s.validate_payload({**good, "ip": "1.2.3.4"}) is False
    # Round-60 fix: sent_at is now ACCEPTED (was rejected).
    assert s.validate_payload({**good, "country": "SY",
                               "sent_at": "2026-11-29T13:14:00Z"}) is True


def test_ip_country_used_when_lookup_succeeds():
    """Round-60 fix: the IP lookup wins over the on-device country.
    R63: the endpoint is /json now (city + country in one call), so
    the stub returns the JSON body, not the old plain-text code."""
    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"city": "Damascus", "country": "SY"}'
    _clear("telemetry_last_sent")
    with patch("urllib.request.urlopen", lambda *a, **k: Resp()):
        assert T.build_payload()["country"] == "SY"
        assert T.build_payload()["city"] == "Damascus"
    from src.models import geo_ip
    geo_ip._reset_cache()


def test_ip_country_falls_back_when_lookup_fails():
    """Round-60 fix: offline/timeout/bad body -> on-device country."""
    from src.models import geo_country, geo_ip
    geo_ip._reset_cache()

    def down(*a, **k):
        raise OSError("down")

    class Bad:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"not-a-country\n"

    with patch.object(geo_country, "country_code", lambda: "SY"):
        with patch("urllib.request.urlopen", down):
            assert T.build_payload()["country"] == "SY"
        with patch("urllib.request.urlopen", lambda *a, **k: Bad()):
            assert T.build_payload()["country"] == "SY"
    geo_ip._reset_cache()


# --- Watcher (owner order 2026-11-28): send as soon as a connection
# is available, not only once at startup. The loop runs in a daemon
# thread; here it is driven a fixed number of passes with a fake
# sleep, so no test ever waits 60 real seconds. ---
from unittest.mock import patch
from src.models import telemetry_watcher as W
def _reset_watcher():
    for k in ("telemetry_url", "firebase_url", "telemetry_last_sent",
              "telemetry_last_sent_firebase", "telemetry_last_denied",
              "telemetry_last_denied_firebase"):
        _clear(k)
def test_watcher_retries_offline_then_sends_when_online():
    """While offline, due-but-failing, the watcher attempts every
    60s (a slow real retry + a 5s probe between attempts)."""
    _reset_watcher()
    T.set_url("http://127.0.0.1:9/ping")
    calls = []
    times = []
    elapsed = [0.0]

    def fake_sleep(d):
        times.append(elapsed[0])
        elapsed[0] += d

    def fake_send():
        calls.append(elapsed[0])
        return False

    with patch.object(W, "maybe_send", fake_send):
        W._watcher_loop(sleep=fake_sleep, _iterations=25,
                        _probe=lambda url: False)
    # attempts at 0s, 60s, 120s (25 x 5s probe sleeps = 125s window)
    assert calls == [0.0, 60.0, 120.0]
    assert times == [5.0 * i for i in range(25)]
    _reset_watcher()
def test_watcher_no_duplicate_send_within_hour():
    _reset_watcher(); T.set_url("https://stats.example.com/ping")
    T.set_firebase_url("")  # R61: Firebase has a seeded default now; clear it to test the server leg alone
    set_setting("telemetry_last_sent", str(time.time()))  # just sent
    sleeps = []
    def boom(req, timeout=None):
        raise AssertionError("must not send again within the hour")
    with patch("urllib.request.urlopen", boom), patch.object(
            W, "_probe_destination", lambda url: True):
        W._watcher_loop(sleep=sleeps.append, _iterations=2)
    # Not due, so no send is attempted; the probe sleeps 5s (the
    # hourly cap is about SENDS, not sleeps — the watcher probes
    # every 5s and only attempts a send when a destination is due).
    assert sleeps == [5, 5]
    _reset_watcher()
def test_watcher_no_url_polls_slowly():
    _reset_watcher()  # R61: "no URL" now needs explicit clears — the Firebase default is seeded
    T.set_url(""); T.set_firebase_url("")
    calls, sleeps = [], []
    with patch.object(W, "maybe_send", lambda: calls.append(1) or False):
        W._watcher_loop(sleep=sleeps.append, _iterations=3)
    # Round-60 fix: with nothing pending the loop makes no send
    # attempt at all — it just polls for a URL every 5 minutes.
    assert calls == [] and sleeps == [300, 300, 300]  # no busy loop
    _reset_watcher()
def test_watcher_thread_is_daemon():
    _reset_watcher(); T.set_firebase_url("")  # R61: seeded default cleared, so the thread just sleeps 5 min, harmless
    thread = T.maybe_send_async()
    assert thread.daemon is True and thread.name == "telemetry-watcher"
    assert thread.is_alive() is True
    _reset_watcher()
