"""Telemetry watcher: send as soon as a connection is available.

Started by telemetry.maybe_send_async() in a daemon thread; the
shell call site is unchanged. Behaviour (owner's orders, 2026-11-28
and 2026-11-29): try at once, then retry every 60 seconds while a
configured destination is due and failing, so the stats go out
within a minute of the connection coming back. Once a destination
has sent, the PERIODIC send waits out its hour ("at most once per
hour per destination" stays, with separate server/Firebase
last-sent clocks). While no destination URL is configured at all,
poll every 5 minutes, so a URL the owner sets mid-run is picked up
without a restart. A 401/403 denial backs off for an hour instead
of retrying — it is a config error, not a lost connection.
RECONNECTION (2026-11-29): the loop probes each configured
destination every 5 seconds with a bare TCP connect (cheap: no
HTTP, no TLS, no data — any successful connect counts as online,
only a connection error counts as offline). On an offline→online
transition it sends IMMEDIATELY, bypassing the hourly cap, even if
the connection lasts only seconds — but never while a denial
backoff is running for that destination. Silent, no UI, never
raises, never blocks startup."""
import socket
import threading
import time
from urllib.parse import urlparse

from src.models.telemetry import (
    TELEMETRY_INTERVAL_SECONDS, _last_sent_ts, get_firebase_url, get_url,
    maybe_send)

RETRY_SECONDS = 60  # retry a due-but-failing send this often
NO_URL_POLL_SECONDS = 300  # re-check for a URL this often
PROBE_SECONDS = 5  # probe connectivity this often


def _pending(now, sent_key, denied_key, configured):
    """A destination still needs an attempt: configured, due, and
    not denied within the last hour."""
    return (configured
            and (now - _last_sent_ts(sent_key)) >= TELEMETRY_INTERVAL_SECONDS
            and (now - _last_sent_ts(denied_key)) >= TELEMETRY_INTERVAL_SECONDS)


def _any_pending(now=None):
    """True while any configured destination is due and failing."""
    now = time.time() if now is None else now
    return (_pending(now, "telemetry_last_sent", "telemetry_last_denied",
                     bool(get_url()))
            or _pending(now, "telemetry_last_sent_firebase",
                        "telemetry_last_denied_firebase",
                        bool(get_firebase_url())))


def _seconds_until_next_attempt(now=None):
    """Seconds until the next configured destination becomes
    attemptable (due, and past any denial backoff)."""
    now = time.time() if now is None else now
    pairs = (("telemetry_last_sent", "telemetry_last_denied", get_url()),
             ("telemetry_last_sent_firebase",
              "telemetry_last_denied_firebase", get_firebase_url()))
    waits = [max(0.0, TELEMETRY_INTERVAL_SECONDS - (now - _last_sent_ts(s)),
                 TELEMETRY_INTERVAL_SECONDS - (now - _last_sent_ts(d)))
             for s, d, configured in pairs if configured]
    return min(waits) if waits else TELEMETRY_INTERVAL_SECONDS


def _probe_destination(url):
    """True if a bare TCP connect to the URL's host succeeds.
    Cheap: no HTTP, no TLS, no data sent. Only a connection error
    (DNS failure, refused, timeout) counts as offline."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        if not host:
            return False
        with socket.create_connection((host, port), timeout=2):
            return True
    except Exception:
        return False


def _watcher_loop(sleep=time.sleep, _iterations=None, _probe=None):
    """The loop itself. `_iterations` is test-only: run that many
    passes, then return (production runs forever, as a daemon).
    `_probe` is test-only: a fake probe callable taking a URL."""
    probe = _probe or _probe_destination
    prev = {}
    since_attempt = RETRY_SECONDS  # first pass tries at once
    n = 0
    while _iterations is None or n < _iterations:
        n += 1
        try:
            if _any_pending() and since_attempt >= RETRY_SECONDS:
                maybe_send()
                since_attempt = 0
        except Exception:
            pass
        reconnected = False
        for key, url in (("server", get_url()),
                         ("firebase", get_firebase_url())):
            if not url:
                prev.pop(key, None)
                continue
            try:
                online = probe(url)
            except Exception:
                online = False
            if online and prev.get(key) is False:
                reconnected = True
            prev[key] = online
        if reconnected:
            try:
                maybe_send(force=True)
            except Exception:
                pass
            since_attempt = 0
        if _any_pending():
            d = PROBE_SECONDS
        elif get_url() or get_firebase_url():
            d = min(PROBE_SECONDS, max(1.0, _seconds_until_next_attempt()))
        else:
            d = NO_URL_POLL_SECONDS
        sleep(d)
        since_attempt += d


def start_watcher():
    """Start the watcher in a daemon thread; returns the thread."""
    thread = threading.Thread(target=_watcher_loop, daemon=True,
                              name="telemetry-watcher")
    thread.start()
    return thread
