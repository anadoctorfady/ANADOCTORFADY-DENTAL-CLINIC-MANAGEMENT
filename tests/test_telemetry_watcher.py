"""Watcher reconnection sends (round-60 fix, owner order 2026-11-29):
on offline→online the watcher sends at once, bypassing the hourly
cap, even for a seconds-long connection — but never while a 401/403
denial backoff is running. The periodic hourly cap still holds
when continuously online. All network/probe/clock behaviour is
faked here; no test ever touches the real network or waits."""
import time
from unittest.mock import patch
from src.models import telemetry as T
from src.models import telemetry_watcher as W
from src.models.database import get_connection, set_setting


def _clear(key):
    c = get_connection(); c.execute("DELETE FROM settings WHERE key=?", (key,)); c.commit(); c.close()


def _reset_watcher():
    for k in ("telemetry_url", "firebase_url", "telemetry_last_sent",
              "telemetry_last_sent_firebase", "telemetry_last_denied",
              "telemetry_last_denied_firebase"):
        _clear(k)


def test_watcher_sends_immediately_on_reconnection():
    """Offline→online sends at once, even 10 minutes after a send
    (hourly cap bypassed for reconnection only)."""
    _reset_watcher()
    T.set_url("https://stats.example.com/ping")
    T.set_firebase_url("")  # R61: Firebase has a seeded default now; clear it to test the server leg alone
    set_setting("telemetry_last_sent", str(time.time() - 600))
    probes = iter([False, False, True])
    calls = []

    def fake_send(force=False):
        calls.append(force)
        if force:
            set_setting("telemetry_last_sent", str(time.time()))
        return True

    with patch.object(W, "maybe_send", fake_send):
        W._watcher_loop(sleep=lambda d: None, _iterations=3,
                        _probe=lambda url: next(probes))
    # No periodic attempt at all (nothing pending — the last send
    # was 10 minutes ago, inside the hour); only the transition
    # forces a send.
    assert calls == [True]
    assert T._last_sent_ts() > time.time() - 60
    _reset_watcher()


def test_watcher_no_force_send_while_denied():
    """A 401/403 denial backoff (1h) is never bypassed, even on
    reconnection — a denied destination is a config error."""
    _reset_watcher()
    T.set_firebase_url("https://example.firebaseio.com")
    # Not due (so the periodic path never attempts) AND denied
    # within the hour (so a forced send must be refused).
    set_setting("telemetry_last_sent_firebase", str(time.time()))
    set_setting("telemetry_last_denied_firebase", str(time.time()))
    calls = []
    probes = iter([False, True])

    def counting(*a, **k):
        calls.append(1)
        return None

    with patch("urllib.request.urlopen", counting):
        W._watcher_loop(sleep=lambda d: None, _iterations=2,
                        _probe=lambda url: next(probes))
    # No HTTP attempt at all: the periodic send is not due and the
    # forced send is refused by the denial backoff.
    assert calls == []
    _reset_watcher()


def test_watcher_hourly_cap_holds_when_continuously_online():
    """Continuously online: the periodic hourly cap still holds —
    the probe alone never triggers a send."""
    _reset_watcher()
    T.set_url("https://stats.example.com/ping")
    T.set_firebase_url("")  # R61: Firebase has a seeded default now; clear it to test the server leg alone
    set_setting("telemetry_last_sent", str(time.time()))
    calls = []
    sleeps = []

    def counting(*a, **k):
        calls.append(1)
        return None

    with patch("urllib.request.urlopen", counting):
        W._watcher_loop(sleep=sleeps.append, _iterations=3,
                        _probe=lambda url: True)
    assert calls == []
    assert sleeps == [5, 5, 5]
    _reset_watcher()
